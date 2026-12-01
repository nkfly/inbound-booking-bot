#!/usr/bin/env python3
"""Call allowlisted Telegram Bot API methods using TELEGRAM_BOT_TOKEN.

A live poll needs --workspace and --lease. A customer send also needs --send
and --outbox. An optional --owner-notice sends to the verified owner only.
Parameters are one JSON object on stdin or as the final argument.
Exit 0: success. Exit 1: structured Telegram rejection. Exit 2: ambiguous
transport result. Exit 3: local refusal before the requested API call.
"""

from __future__ import annotations

import argparse
import http.client
import json
import os
import re
import sys
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import validate
from telegram_state import (
    AUDIT, JOURNAL, SYNC, StateError, WorkspaceState, event, is_live, json_text, now, stamp,
    workspace_business, yaml_text,
)
from yaml_subset import YamlError, load_yaml

TOKEN_ENV = "TELEGRAM_BOT_TOKEN"
API = "https://api.telegram.org"
READ_METHODS = {"getMe", "getUpdates", "getWebhookInfo"}
SETUP_METHODS = {"deleteWebhook", "setMyCommands", "setMyDescription", "setMyShortDescription"}
CHAT_ID = re.compile(r"[1-9][0-9]*")


def redact(text: str, token: str) -> str:
    return text.replace(token, "<redacted>") if token else text


def clean_text(text: str, token: str) -> str:
    if (token in text or validate.find_secret_text(text, "message")
            or validate.find_forbidden(text, "message")):
        return "[payment or secret data removed]"
    return text


def api_call(method: str, params: dict, token: str) -> tuple[int, dict]:
    request = urllib.request.Request(
        f"{API}/bot{token}/{method}",
        data=json.dumps(params, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        try:
            with urllib.request.urlopen(request, timeout=15 + params.get("timeout", 0)) as response:
                raw = response.read()
                http_success = True
        except urllib.error.HTTPError as exc:
            with exc:
                raw = exc.read()
                http_success = False
        body = json.loads(raw)
    except (OSError, ValueError, http.client.HTTPException) as exc:
        return 2, {"diagnostic": redact(f"Telegram result unknown: {exc}", token)}
    if isinstance(body, dict):
        if body.get("ok") is True and http_success and "result" in body:
            return 0, body
        if (body.get("ok") is False and type(body.get("error_code")) is int
                and isinstance(body.get("description"), str)):
            return 1, body
    return 2, {"diagnostic": "Telegram returned no recognizable result"}


def private_sender(message: object) -> str:
    if isinstance(message, dict):
        sender, chat = message.get("from"), message.get("chat")
        if isinstance(sender, dict) and isinstance(chat, dict):
            sender_id = sender.get("id")
            if (sender.get("is_bot") is False and chat.get("type") == "private"
                    and type(sender_id) is int and type(chat.get("id")) is int
                    and sender_id > 0 and sender_id == chat["id"]):
                return str(sender_id)
    return ""


def update_page(body: dict) -> list[dict]:
    page = body.get("result")
    if not isinstance(page, list) or any(
        not isinstance(item, dict) or type(item.get("update_id")) is not int or item["update_id"] < 1
        for item in page
    ):
        raise StateError("getUpdates returned an invalid page")
    return sorted(page, key=lambda item: item["update_id"])


def setup_drain(params: dict, token: str) -> tuple[int, dict]:
    code, issued = params.get("code"), params.get("issued_at")
    pairing = bool(params)
    if pairing and (
        set(params) != {"code", "issued_at"} or not isinstance(code, str)
        or not re.fullmatch(r"[A-Za-z0-9]{8}", code) or type(issued) is not int
        or not issued <= int(now().timestamp()) < issued + 1800
    ):
        raise StateError("pairing needs an eight-character code and a current Unix issued_at")
    count, last = 0, 0
    matches = set()
    query = {"limit": 100, "timeout": 0, "allowed_updates": ["message"]}
    while True:
        status, body = api_call("getUpdates", query, token)
        if status:
            return status, body
        try:
            page = update_page(body)
        except StateError as exc:
            return 2, {"diagnostic": str(exc)}
        if any(item["update_id"] <= last for item in page) or len(page) > query["limit"]:
            return 2, {"diagnostic": "getUpdates drain did not move forward"}
        for item in page:
            message = item.get("message")
            sender = private_sender(message)
            if (pairing and sender and type(message.get("date")) is int
                    and issued <= message["date"] < issued + 1800
                    and message.get("text") in (code, f"/start owner-{code}")):
                matches.add(sender)
        count += len(page)
        if page:
            last = page[-1]["update_id"]
        if len(page) < query["limit"]:
            return 0, {"ok": True, "result": {
                "count": count, "last_update_id": last, "owner_candidates": sorted(matches),
                "activation_cutoff_at": stamp(),
            }}
        query["offset"] = last + 1


def normalized_phrase(text: str) -> str:
    return unicodedata.normalize("NFKC", text).strip().casefold().strip(".,!?。！？、").strip()


def stop_phrases() -> set[str]:
    return {
        normalized_phrase(phrase)
        for path in (validate.ROOT / "templates" / "messages").glob("*.yaml")
        if path.name != "index.yaml"
        for phrase in load_yaml(str(path))["stop_phrases"]
    }


def pending_update(update: dict, sync: dict, business: dict, token: str, stops: set[str]) -> dict:
    record = {"update_id": update["update_id"], "kind": "ignored", "reason": "unsupported"}
    message = update.get("message")
    chat_id = private_sender(message)
    if not chat_id:
        if isinstance(message, dict):
            chat, sender = message.get("chat"), message.get("from")
            if isinstance(chat, dict) and chat.get("type") in ("group", "supergroup", "channel"):
                record["reason"] = "non_private"
            elif isinstance(sender, dict) and sender.get("is_bot") is True:
                record["reason"] = "bot"
        return record
    message_id, date = message.get("message_id"), message.get("date")
    if type(message_id) is not int or message_id <= 0 or type(date) is not int:
        return record
    try:
        sent = datetime.fromtimestamp(date, timezone.utc)
    except (OverflowError, OSError, ValueError):
        return record
    if sent <= datetime.fromisoformat(sync["activation_cutoff_at"]):
        record["reason"] = "before_activation"
        return record
    text = message.get("text", "")
    record = {
        "update_id": update["update_id"],
        "kind": "owner" if chat_id == business["telegram"]["owner_user_id"] else "customer",
        "chat_id": chat_id, "telegram_message_id": message_id, "message_at": sent.isoformat(),
        "text": clean_text(text, token) if isinstance(text, str) else "",
    }
    if record["kind"] == "customer":
        phrase = normalized_phrase(record["text"])
        record["stop"] = phrase in stops or phrase == f"/stop@{business['telegram']['bot_username'].lower()}"
        sender = message["from"]
        name, username, language = (sender.get(key) for key in ("first_name", "username", "language_code"))
        if isinstance(name, str) and name:
            record["first_name"] = clean_text(name, token)
        if isinstance(username, str) and re.fullmatch(r"[A-Za-z0-9_]{4,32}", username):
            record["username"] = "@" + username
        if isinstance(language, str) and re.fullmatch(r"[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*", language):
            record["language_code"] = language
    return record


def health_after_error(sync: dict, code, body: dict, *, polling=False) -> list[dict]:
    if code == 429:
        parameters = body.get("parameters")
        wait = parameters.get("retry_after") if isinstance(parameters, dict) else None
        if type(wait) is not int or wait < 1 or wait > 2**31 - 1:
            wait = 60
        sync["status"] = "rate_limited"
        sync["backoff_until"] = (now() + timedelta(seconds=wait)).isoformat()
        sync["backoff_step"] = min(sync["backoff_step"] + 1, 10)
        return [event("telegram.rate_limited")]
    if code == 401:
        sync["status"] = "unauthorized"
        return [event("telegram.unauthorized")]
    if polling and code in {403, 409}:
        sync["status"] = "forbidden" if code == 403 else "conflict"
        return [event(f"telegram.{sync['status']}")]
    if polling:
        if sync["status"] != "rate_limited":
            sync["status"] = "degraded"
        return [event("telegram.degraded")]
    return []


def store_changes(state: WorkspaceState, sync: dict, files: dict, actions: list[dict]) -> None:
    sync["updated_at"] = stamp()
    files[SYNC] = yaml_text(sync) + "\n"
    if actions:
        files[AUDIT] = state.audit(actions)
    state.store(files)


def poll(state: WorkspaceState, sync: dict, token: str) -> tuple[int, dict]:
    if sync["status"] in {"unauthorized", "conflict", "forbidden"}:
        raise StateError("poll requires owner recovery")
    if sync["backoff_until"] and datetime.fromisoformat(sync["backoff_until"]) > now():
        raise StateError("Telegram backoff is still active")
    journal = state.journal()
    if journal["pending"]:
        raise StateError("finish the pending journal before polling again")
    settings = state.business["telegram"]["poll"]
    params = {"limit": settings["updates_limit"], "timeout": settings["long_poll_seconds"],
              "allowed_updates": ["message"]}
    last = sync["last_update_received_at"] or sync["activation_cutoff_at"]
    if sync["last_update_id"] and now() - datetime.fromisoformat(last) < timedelta(days=6):
        params["offset"] = sync["last_update_id"] + 1
    sync["last_poll_started_at"] = stamp()
    status, body = api_call("getUpdates", params, token)
    sync["last_poll_finished_at"] = stamp()
    if status == 0:
        try:
            page = update_page(body)
        except StateError as exc:
            status, body = 2, {"diagnostic": str(exc)}
    if status:
        sync["poll_caught_up"] = False
        code = body.get("error_code") if status == 1 else None
        store_changes(state, sync, {}, health_after_error(sync, code, body, polling=True))
        return status, body
    actions = []
    if sync["backoff_until"]:
        actions.append(event("telegram.backoff.cleared"))
    if sync["status"] == "degraded":
        actions.append(event("telegram.recovered"))
    sync.update(
        status="paused_by_owner" if sync["owner_paused"] else "ok",
        backoff_until="", backoff_step=0, poll_caught_up=len(page) < params["limit"],
    )
    if page:
        sync["last_update_received_at"] = stamp()
    known = {item["update_id"] for item in journal["handled"]}
    stops = stop_phrases() if page else set()
    for update in page:
        if update["update_id"] not in known:
            journal["pending"].append(pending_update(update, sync, state.business, token, stops))
            known.add(update["update_id"])
    store_changes(state, sync, {JOURNAL: json_text(journal)}, actions)
    return 0, {"ok": True, "result": {"updates": len(page), "pending": len(journal["pending"]),
                                     "caught_up": sync["poll_caught_up"]}}


def send(state: WorkspaceState, sync: dict, params: dict, token: str, outbox: str, owner_notice: bool):
    if (set(params) != {"chat_id", "text"} or type(params["chat_id"]) not in {str, int}
            or CHAT_ID.fullmatch(str(params["chat_id"])) is None
            or not isinstance(params["text"], str) or not 1 <= len(params["text"]) <= 4096):
        raise StateError("sendMessage requires a private chat id and 1 to 4096 characters of plain text")
    chat_id = str(params["chat_id"])
    telegram = state.business["telegram"]
    if state.journal()["pending"]:
        raise StateError("finish the pending journal before sending")
    if sync["status"] not in {"ok", "paused_by_owner"} or sync["backoff_until"]:
        raise StateError("Telegram sync is unavailable for sends")
    conv = item = None
    files = {}
    if owner_notice:
        if chat_id != telegram["owner_user_id"] or outbox:
            raise StateError("owner notices may only target the verified owner")
        handoff = load_yaml(str(state.workspace / "handoff.yaml"))
        if not any(channel["type"] == "telegram_owner" for channel in handoff["channels"]):
            raise StateError("Telegram owner notices need a configured telegram_owner channel")
    else:
        if not outbox or chat_id == telegram["owner_user_id"] or not sync["poll_caught_up"]:
            raise StateError("customer sends need an outbox item and a caught-up poll")
        filename = f"conversations/tg_{chat_id}.yaml"
        conv = load_yaml(str(state.target(filename)))
        item = next((entry for entry in conv.get("outbox", []) if entry["id"] == outbox), None)
        if item is None or item["status"] != "queued" or item.get("text") != params["text"]:
            raise StateError("message must match a queued outbox item exactly")
        manual = item["kind"] == "owner_message"
        if sync["owner_paused"] and not manual:
            raise StateError("only explicit SAY customer sends are allowed during global pause")
        if (manual or telegram["send_mode"] == "owner_approves_each") and not item.get("approved_at"):
            raise StateError("an explicit owner approval is required for this item")
        if conv.get("delivery", {}).get("status", "ok") != "ok":
            raise StateError("this chat is unavailable for delivery")
        opt_out = conv.get("opt_out", {})
        if opt_out.get("opted_out") and (
            item["kind"] != "opt_out_ack" or item.get("opt_out_at") != opt_out["at"]
            or item.get("attempted_at") and item.get("error") != "429.rate_limited"
            or any(other["id"] != item["id"] and other["kind"] == "opt_out_ack"
                   and other.get("opt_out_at") == opt_out["at"] and other.get("attempted_at")
                   for other in conv["outbox"])
        ):
            raise StateError("customer opted out")
        if not opt_out.get("opted_out") and item["kind"] == "opt_out_ack":
            raise StateError("opt-out acknowledgement is stale")
        if any(other["turn"] == item["turn"] and other["part"] < item["part"] and other["status"] != "sent"
               for other in conv["outbox"]):
            raise StateError("send earlier parts before dispatching this item")
        item.update(status="sending", attempted_at=stamp(), updated_at=stamp())
        item.pop("error", None)
        files[filename] = yaml_text(conv) + "\n"
    day = now().astimezone(ZoneInfo(state.business["timezone"])).date().isoformat()
    counters, lock, limits = sync["sends"], sync["lock"], telegram["limits"]
    if counters["day"] != day:
        counters.update(day=day, count_day=0)
    if counters["count_day"] >= limits["max_sends_per_day"] or lock["send_count"] >= limits["max_sends_per_run"]:
        raise StateError("Telegram send budget exhausted")
    counters["count_day"] += 1
    lock["send_count"] += 1
    store_changes(state, sync, files, [])
    status, body = api_call("sendMessage", params, token)
    result = body.get("result")
    if status == 0 and (
        not isinstance(result, dict) or type(result.get("message_id")) is not int or result["message_id"] < 1
    ):
        status, body = 2, {"diagnostic": "Telegram returned no usable sent message id"}
    code = body.get("error_code") if status == 1 else None
    actions = health_after_error(sync, code, body)
    files = {}
    if conv is not None:
        complete_send(conv, item, sync, status, body, actions)
        files[filename] = yaml_text(conv) + "\n"
    elif status == 0:
        counters["last_sent_at"] = stamp()
    elif code == 403:
        actions.append(event("telegram.forbidden"))
    try:
        store_changes(state, sync, files, actions)
    except OSError as exc:
        raise AmbiguousSend("send result could not be committed; inspect the outbox after recovery") from exc
    if status == 0:
        body = {"ok": True, "result": {"message_id": result["message_id"]}}
    return status, body


def complete_send(conv: dict, item: dict, sync: dict, status: int, body: dict, actions: list[dict]) -> None:
    when = stamp()
    conv["updated_at"] = item["updated_at"] = when
    if status == 0:
        message_id = body["result"]["message_id"]
        item.update(status="sent", sent_at=when, telegram_message_id=message_id)
        role = "owner" if item["kind"] == "owner_message" else "assistant"
        conv["history"].append({
            "id": f"m-{item['id']}", "at": when, "role": role, "text": item["text"],
            "channel": "telegram", "telegram_message_id": message_id, "outbound_id": item["id"],
        })
        if role == "assistant":
            conv["disclosure_sent"] = True
        sync["sends"]["last_sent_at"] = when
        actions.append(event("telegram.reply.sent", conv, item))
        if role == "owner":
            actions.append(event("telegram.owner_message.sent", conv, item))
        return
    code = body.get("error_code") if status == 1 else None
    desc = body.get("description", "").lower()
    if code == 429:
        item.update(status="queued", error="429.rate_limited")
    elif code == 401:
        item.update(status="queued", error="401.unauthorized")
    elif status == 2 or code >= 500:
        item.update(status="unknown", error="send.ambiguous", owner_alert="owner_send_unknown")
        actions.append(event("telegram.reply.unknown", conv, item, item["error"]))
    else:
        blocked = code == 403 and "bot was blocked by the user" in desc
        unreachable = (code == 403 and "user is deactivated" in desc) or (
            code == 400 and "chat not found" in desc
        )
        if blocked or unreachable:
            delivery = "blocked" if blocked else "undeliverable"
            conv["delivery"] = {"status": delivery, "reason": f"{code}.{delivery}", "at": when}
            for other in conv["outbox"]:
                if other["status"] in validate.OPEN_OUTBOX:
                    other.update(status="failed", error=f"{code}.{delivery}", updated_at=when)
                    actions.append(event("telegram.reply.failed", conv, other, other["error"]))
            item["owner_alert"] = "owner_undeliverable"
            if blocked:
                actions.append(event("telegram.blocked", conv, item))
        else:
            slug = "forbidden" if code == 403 else "rejected"
            if code == 400 and "message is too long" in desc:
                slug = "too_long"
            item.update(status="failed", error=f"{code}.{slug}",
                        owner_alert="owner_send_forbidden" if code == 403 else "owner_telegram_degraded")
            actions.append(event("telegram.reply.failed", conv, item, item["error"]))


def run(args, params: dict, token: str) -> tuple[int, dict]:
    method = args.method
    business = workspace_business(args.workspace) if args.workspace else {}
    bot_id = business.get("telegram", {}).get("bot_id")
    if bot_id and str(bot_id) != token.split(":", 1)[0]:
        raise StateError("token bot id does not match the verified workspace bot")
    if args.setup_drain:
        if (method != "getUpdates" or business.get("mode") != "dry_run" or business.get("fixture") != "owner"
                or not bot_id or business["telegram"].get("connected") is not True):
            raise StateError("setup drain needs a verified owner workspace in dry_run")
        return setup_drain(params, token)
    if method == "sendMessage" or (method == "getUpdates" and is_live(business)):
        if not is_live(business) or not args.lease or not bot_id:
            raise StateError("this operation requires a live owner workspace, verified bot and lease")
        if method == "sendMessage" and not args.send:
            raise StateError("sendMessage requires --send")
        state = WorkspaceState(args.workspace, business)
        with state.locked():
            if workspace_business(args.workspace) != business:
                raise StateError("business.yaml changed while waiting for the workspace")
            sync = state.sync()
            state.require_lease(sync, args.lease)
            if method == "getUpdates":
                if params:
                    raise StateError("live poll parameters are taken from the workspace")
                return poll(state, sync, token)
            if validate.validate_workspace(args.workspace, live_only=True):
                raise StateError("workspace validation failed; run tools/validate.py on the workspace")
            return send(state, sync, params, token, args.outbox, args.owner_notice)
    if method in SETUP_METHODS:
        if not args.setup:
            raise StateError("Telegram setup calls require --setup and owner authorization")
        if method == "deleteWebhook" and params.get("drop_pending_updates", False) is not False:
            raise StateError("deleteWebhook must preserve pending updates")
    if method == "getUpdates":
        if (set(params) - {"limit", "timeout", "allowed_updates"}
                or type(params.get("limit", 100)) is not int or not 1 <= params.get("limit", 100) <= 100
                or type(params.get("timeout", 0)) is not int or not 0 <= params.get("timeout", 0) <= 10
                or params.get("allowed_updates", ["message"]) != ["message"]):
            raise StateError("read-only getUpdates allows private-message discovery without an offset")
        params["allowed_updates"] = ["message"]
    elif method not in SETUP_METHODS and params:
        raise StateError(f"{method} expects no parameters")
    if "timeout" in params and method != "getUpdates":
        raise StateError("timeout is only accepted for getUpdates")
    return api_call(method, params, token)


class AmbiguousSend(Exception):
    pass


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path)
    parser.add_argument("--lease")
    parser.add_argument("--send", action="store_true")
    parser.add_argument("--outbox")
    parser.add_argument("--owner-notice", action="store_true")
    parser.add_argument("--setup", action="store_true")
    parser.add_argument("--setup-drain", action="store_true")
    parser.add_argument("method", choices=sorted(READ_METHODS | SETUP_METHODS | {"sendMessage"}))
    parser.add_argument("params", nargs="?")
    try:
        args = parser.parse_args(argv[1:])
    except SystemExit as exc:
        return 0 if exc.code == 0 else 3
    token = os.environ.get(TOKEN_ENV, "").strip()
    if not token:
        print(f"{TOKEN_ENV} is not set; save it in the secret form", file=sys.stderr)
        return 3
    try:
        raw = args.params if args.params is not None else ("" if sys.stdin.isatty() else sys.stdin.read())
        params = json.loads(raw) if raw.strip() else {}
        if not isinstance(params, dict):
            raise StateError("parameters must be one JSON object")
        status, body = run(args, params, token)
    except StateError as exc:
        print(redact(str(exc), token), file=sys.stderr)
        return 3
    except AmbiguousSend as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except (OSError, ValueError, TypeError, KeyError, YamlError) as exc:
        print(redact(f"Telegram operation could not be completed: {exc}", token), file=sys.stderr)
        return 3
    print(redact(json.dumps(body, ensure_ascii=False), token))
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv))
