#!/usr/bin/env python3
"""Serialize Telegram routine work and recover committed workspace file changes."""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import sys
import tempfile
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from yaml_subset import YamlError, load_yaml, parse_yaml

LEASE_TIME = timedelta(minutes=10)
JOURNAL = "telegram-journal.json"
SYNC = "telegram-sync.yaml"
AUDIT = "audit.jsonl"
WAL = ".telegram-transaction"
EFFECT_FILE = re.compile(r"(?:conversations/tg_[0-9]+|bookings/BK-[0-9-]+|checks/CHK-[0-9-]+)\.yaml")


class StateError(Exception):
    pass


def now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def stamp() -> str:
    return now().isoformat()


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def json_text(value) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def yaml_text(value, indent=0) -> str:
    # Emit the same YAML subset accepted by the workspace reader.
    if isinstance(value, dict) and value:
        entries = [(f"{key}:", item) for key, item in value.items()]
    elif isinstance(value, list) and value:
        entries = [("-", item) for item in value]
    else:
        return json.dumps(value, ensure_ascii=False)
    lines = []
    for prefix, item in entries:
        line = " " * indent + prefix
        if isinstance(item, (dict, list)) and item:
            lines.append(line + "\n" + yaml_text(item, indent + 2))
        else:
            lines.append(line + " " + yaml_text(item))
    return "\n".join(lines)


def fsync_directory(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def atomic_write(path: Path, body: str) -> None:
    if not path.parent.exists():
        path.parent.mkdir()
        fsync_directory(path.parent.parent)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as output:
        temporary = Path(output.name)
        try:
            output.write(body)
            output.flush()
            os.fsync(output.fileno())
            os.replace(temporary, path)
            fsync_directory(path.parent)
        finally:
            temporary.unlink(missing_ok=True)


def workspace_business(workspace: Path) -> dict:
    business = load_yaml(str(workspace / "business.yaml"))
    if not isinstance(business, dict):
        raise StateError("business.yaml must be a mapping")
    return business


def is_live(business: dict) -> bool:
    return business.get("mode") == "live" and business.get("fixture") == "owner"


class WorkspaceState:
    def __init__(self, workspace: Path, business: dict):
        self.workspace = workspace.resolve()
        self.data = (self.workspace / business["data_dir"]).resolve()
        if self.workspace not in self.data.parents or not self.data.is_dir():
            raise StateError("data_dir must be a directory inside the workspace")
        self.business = business

    @contextmanager
    def locked(self):
        # Keep this inode for the life of the workspace. flock is released on process exit.
        with self.target(".telegram-lock").open("a", encoding="utf-8") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.recover_transaction()
            yield

    def target(self, name: str) -> Path:
        path = self.data / name
        if path.resolve() != path:
            raise StateError("transaction files must not be symlinks")
        return path

    def recover_transaction(self) -> None:
        path = self.target(WAL)
        if path.exists():
            for name, body in read_json(path).items():
                self.check_filename(name, internal=True)
                atomic_write(self.target(name), body)
            path.unlink()
            fsync_directory(self.data)

    def store(self, files: dict[str, str]) -> None:
        # The durable redo plan is the commit point. Replay only replaces complete files.
        atomic_write(self.target(WAL), json_text(files))
        self.recover_transaction()

    @staticmethod
    def check_filename(name: str, internal=False) -> None:
        allowed = {AUDIT, "routines.yaml"}
        if internal:
            allowed.update({JOURNAL, SYNC})
        if name not in allowed and not EFFECT_FILE.fullmatch(name):
            raise StateError("unsupported transaction file")

    def sync(self) -> dict:
        return load_yaml(str(self.target(SYNC)))

    def journal(self) -> dict:
        return read_json(self.target(JOURNAL))

    def store_sync(self, sync: dict) -> None:
        sync["updated_at"] = stamp()
        self.store({SYNC: yaml_text(sync) + "\n"})

    def require_lease(self, sync: dict, holder: str) -> None:
        lease = sync["lock"]
        if (not holder or lease["holder"] != holder
                or datetime.fromisoformat(lease["expires_at"]) <= now()):
            raise StateError("lease is missing, expired, or held by another run")

    def acquire(self) -> str:
        sync = self.sync()
        lease = sync["lock"]
        if lease["holder"] and datetime.fromisoformat(lease["expires_at"]) > now():
            raise StateError("another run holds the lease")
        holder = uuid.uuid4().hex
        sync["poll_caught_up"] = False
        sync["lock"] = {
            "holder": holder, "acquired_at": stamp(), "expires_at": (now() + LEASE_TIME).isoformat(),
            "send_count": 0,
        }
        changes = {}
        actions = []
        for path in sorted((self.data / "conversations").glob("tg_*.yaml")):
            conv = load_yaml(str(self.target(f"conversations/{path.name}")))
            for item in conv.get("outbox", []):
                if item["status"] != "sending":
                    continue
                item.update(status="unknown", error="send.interrupted", updated_at=stamp(),
                            owner_alert="owner_send_unknown")
                changes[f"conversations/{path.name}"] = yaml_text(conv) + "\n"
                actions.append(event("telegram.reply.unknown", conv, item, "send.interrupted"))
        if actions:
            changes[AUDIT] = self.audit(actions)
        sync["updated_at"] = stamp()
        changes[SYNC] = yaml_text(sync) + "\n"
        self.store(changes)
        return holder

    def audit(self, actions: list[dict]) -> str:
        path = self.target(AUDIT)
        previous = path.read_text(encoding="utf-8") if path.exists() else ""
        if previous and not previous.endswith("\n"):
            previous += "\n"
        return previous + "".join(json.dumps(action, ensure_ascii=False) + "\n" for action in actions)

    def commit(self, sync: dict, payload: dict, *, checkpoint=False) -> None:
        files = payload.get("files", {})
        updates = payload.get("updates", [])
        commands = payload.get("owner_commands", {})
        if not isinstance(files, dict) or not isinstance(updates, list) or not isinstance(commands, dict):
            raise StateError("expected files, updates, and owner_commands")
        for name, body in files.items():
            self.check_filename(name)
            self.target(name)
            if not isinstance(body, str):
                raise StateError("file replacement must be text")
            if name.endswith(".yaml") and not isinstance(parse_yaml(body, name), dict):
                raise StateError("YAML replacement must be a mapping")
            if name == AUDIT and not body.startswith(self.audit([])):
                raise StateError("audit.jsonl must retain its existing lines")
        if checkpoint:
            if set(payload) != {"files"} or any(
                name != AUDIT and not name.startswith(("bookings/", "checks/")) for name in files
            ):
                raise StateError("checkpoint only accepts booking, check and audit file replacements")
            self.store(files)
            return
        if not updates and not files and "owner_paused" not in payload:
            raise StateError("commit has no effects")
        journal = self.journal()
        front = journal["pending"][:len(updates)]
        if updates != [item["update_id"] for item in front] or any(type(item) is not int for item in updates):
            raise StateError("commit must handle a prefix of pending updates in order")
        owner_keys = {str(item["update_id"]) for item in front if item["kind"] == "owner"}
        if set(commands) != owner_keys:
            raise StateError("record a normalized verb or IGNORED for every owner update")
        self.check_customer_effects(front, files)
        for item in front:
            marker = {"update_id": item["update_id"], "kind": item["kind"]}
            if item["kind"] == "owner":
                verb = commands[str(item["update_id"])]
                if not isinstance(verb, str) or not re.fullmatch(r"[A-Z][A-Z_-]{0,31}", verb):
                    raise StateError("owner command marker must be a normalized verb")
                marker["command"] = verb
            journal["handled"].append(marker)
        if updates:
            journal["pending"] = journal["pending"][len(updates):]
            sync["last_update_id"] = updates[-1]
            sync["recent_update_ids"] = [item["update_id"] for item in journal["handled"][-500:]]
            files[JOURNAL] = json_text(journal)
        if "owner_paused" in payload:
            if type(payload["owner_paused"]) is not bool:
                raise StateError("owner_paused must be boolean")
            sync["owner_paused"] = payload["owner_paused"]
            if sync["status"] in {"ok", "paused_by_owner"}:
                sync["status"] = "paused_by_owner" if sync["owner_paused"] else "ok"
        sync["updated_at"] = stamp()
        files[SYNC] = yaml_text(sync) + "\n"
        self.store(files)


    def staged_yaml(self, files: dict[str, str], name: str) -> dict:
        if name in files:
            return parse_yaml(files[name], name)
        return load_yaml(str(self.target(name)))

    def check_customer_effects(self, front: list[dict], files: dict[str, str]) -> None:
        for update in front:
            if update["kind"] != "customer":
                continue
            name = f"conversations/tg_{update['chat_id']}.yaml"
            conv = self.staged_yaml(files, name)
            inbound = next((item for item in conv["history"] if item.get("role") == "customer"
                            and item.get("telegram_message_id") == update["telegram_message_id"]), None)
            if inbound is None:
                raise StateError("customer effects must include the inbound Telegram message")
            if inbound.get("update_id") != update["update_id"]:
                # A repeated message id with a different envelope can be discarded only
                # if its original update was already handled.
                known = self.journal()["handled"]
                if not any(item["update_id"] == inbound.get("update_id") for item in known):
                    raise StateError("original customer message has no handled marker")
                continue
            if update.get("stop") and inbound.get("command") != "stop":
                raise StateError("a STOP must be handled before the ordinary customer flow")
            if inbound.get("command") == "stop":
                if len(front) != 1:
                    raise StateError("commit STOP on its own")
                self.supersede_for_stop(name, conv, files)
            if not inbound.get("no_reply_reason") and not any(
                inbound["id"] in item.get("in_reply_to", []) for item in conv.get("outbox", [])
            ):
                raise StateError("customer effects must include a reply or no_reply_reason")

    def supersede_for_stop(self, name: str, conv: dict, files: dict[str, str]) -> None:
        opt_out = conv.get("opt_out", {})
        if opt_out.get("opted_out") is not True or not opt_out.get("at"):
            raise StateError("commit the opt-out before handling STOP")
        conv["reminder_consent"] = False
        actions = []
        for item in conv.get("outbox", []):
            if (item["kind"] == "opt_out_ack" and item.get("opt_out_at") == opt_out["at"]
                    and item["status"] != "unknown"):
                continue
            if item["status"] in {"queued", "drafted", "unknown", "sending"}:
                item.update(status="superseded", updated_at=stamp())
                actions.append(event("telegram.reply.superseded", conv, item, "opt_out"))
        files[name] = yaml_text(conv) + "\n"
        cancelled = set()
        booking_names = {f"bookings/{path.name}" for path in (self.data / "bookings").glob("BK-*.yaml")}
        booking_names.update(path for path in files if path.startswith("bookings/"))
        for path in sorted(booking_names):
            booking = self.staged_yaml(files, path)
            if booking.get("conversation_id") != conv["conversation_id"]:
                continue
            changed = False
            for reminder in booking.get("reminders", []):
                if reminder["status"] == "scheduled":
                    reminder["status"] = "skipped"
                    cancelled.add(reminder.get("routine_id"))
                    changed = True
            if changed:
                files[path] = yaml_text(booking) + "\n"
        if any(cancelled):
            routines = self.staged_yaml(files, "routines.yaml")
            for routine in routines["items"]:
                if routine["id"] in cancelled:
                    routine["status"] = "cancelled"
            files["routines.yaml"] = yaml_text(routines) + "\n"
        if actions:
            audit = files.get(AUDIT, self.audit([]))
            if audit and not audit.endswith("\n"):
                audit += "\n"
            files[AUDIT] = audit + "".join(json.dumps(action) + "\n" for action in actions)


def event(action: str, conv=None, item=None, result=None) -> dict:
    record = {"ts": stamp(), "actor": "system", "action": action}
    if conv is not None:
        record["conversation_id"] = conv["conversation_id"]
    if item is not None:
        record["outbound_id"] = item["id"]
    if result is not None:
        record["result"] = result
    return record


def activate(workspace: Path, workspace_state: WorkspaceState) -> int:
    from validate import validate_workspace

    errors = validate_workspace(workspace, ready=True)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 2
    business_path = workspace / "business.yaml"
    source = business_path.read_text(encoding="utf-8")
    replacement = re.sub(r"(?m)^mode:[^\r\n]*", "mode: live", source, count=1)
    if parse_yaml(replacement).get("mode") != "live":
        raise StateError("cannot set live mode in business.yaml")
    sync = workspace_state.sync()
    sync["activation_cutoff_at"] = stamp()
    workspace_state.store_sync(sync)
    # The activation write comes after live readiness validation and the cutoff.
    atomic_write(business_path, replacement)
    print("OK")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--lease")
    parser.add_argument("command", choices=("activate", "acquire", "renew", "release", "pending", "commit", "checkpoint", "recover-health"))
    args = parser.parse_args()
    try:
        business = workspace_business(args.workspace)
        if args.command != "activate" and not is_live(business):
            raise StateError("Telegram routine state requires a live owner workspace")
        state = WorkspaceState(args.workspace, business)
        with state.locked():
            if workspace_business(args.workspace) != business:
                raise StateError("business.yaml changed while waiting for the workspace")
            if args.command == "activate":
                return activate(args.workspace, state)
            if args.command == "acquire":
                print(state.acquire())
                return 0
            sync = state.sync()
            state.require_lease(sync, args.lease)
            if args.command == "renew":
                sync["lock"]["expires_at"] = (now() + LEASE_TIME).isoformat()
                state.store_sync(sync)
            elif args.command == "release":
                sync["poll_caught_up"] = False
                sync["lock"] = {"holder": "", "acquired_at": "", "expires_at": "", "send_count": 0}
                state.store_sync(sync)
            elif args.command == "recover-health":
                if sync["status"] not in {"unauthorized", "conflict", "forbidden"}:
                    raise StateError("no permanent Telegram fault to reset")
                sync.update(status="degraded", poll_caught_up=False)
                state.store_sync(sync)
            elif args.command == "pending":
                print(json_text(state.journal()["pending"]), end="")
            else:
                payload = json.load(sys.stdin)
                if not isinstance(payload, dict) or set(payload) - {"updates", "files", "owner_commands", "owner_paused"}:
                    raise StateError("expected a JSON transaction object")
                state.commit(sync, payload, checkpoint=args.command == "checkpoint")
    except (OSError, ValueError, KeyError, TypeError, StateError, YamlError) as exc:
        print(f"Telegram state error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
