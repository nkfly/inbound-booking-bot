#!/usr/bin/env python3
"""Validate inbound-booking-bot workspaces, catalogs, and the framework tree.

Uses only the Python standard library. Run from anywhere:

    python3 tools/validate.py
    python3 tools/validate.py examples/kyoto-kimono
    python3 tools/validate.py --self-test
    python3 tools/validate.py --ready WORKSPACE

No arguments check the framework tree, message and setup catalogs, references
in the docs, the blank template workspace, every example under examples/, and
the negative self-tests.
"""

from __future__ import annotations

import copy
import json
import re
import shutil
import sys
import tempfile
import unicodedata
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import available_timezones

from yaml_subset import YamlError, load_yaml, parse_yaml

ROOT = Path(__file__).resolve().parents[1]

SCHEMA_KEYS = {
    "$schema",
    "$id",
    "title",
    "description",
    "type",
    "properties",
    "required",
    "additionalProperties",
    "items",
    "enum",
    "const",
    "minLength",
    "maxLength",
    "minimum",
    "maximum",
    "pattern",
    "minItems",
    "maxItems",
    "minProperties",
    "maxProperties",
}

TYPES = {"object", "array", "string", "integer", "number", "boolean", "null"}

REQUIRED_FILES = [
    "AGENT.md",
    "README.md",
    "README.ja.md",
    "README.zh-TW.md",
    "LICENSE",
    "framework.yaml",
    ".gitignore",
    "docs/setup.md",
    "docs/runtime.md",
    "docs/inventory.md",
    "docs/data-model.md",
    "docs/safety.md",
    "docs/telegram-channel.md",
    "docs/roadmap.md",
    "docs/playbooks/index.md",
    "docs/playbooks/airreserve.md",
    "docs/playbooks/stores-reservation.md",
    "docs/playbooks/salon-board.md",
    "docs/playbooks/reserva.md",
    "docs/playbooks/google-calendar.md",
    "docs/playbooks/unknown-website.md",
    "docs/walkthroughs/README.md",
    "docs/walkthroughs/kyoto-kimono.md",
    "docs/walkthroughs/tokyo-salon.md",
    "templates/setup/index.yaml",
    "templates/messages/index.yaml",
    "config/templates/business.yaml",
    "config/templates/inventory.yaml",
    "config/templates/faq.yaml",
    "config/templates/handoff.yaml",
    "examples/kyoto-kimono/README.md",
    "examples/tokyo-salon/README.md",
    "tools/validate.py",
    "tools/yaml_subset.py",
    "tools/telegram_api.py",
    "tools/telegram_state.py",
]

# Setup entry path: everything an agent reads before the first owner question.
READ_SETUP = [
    "AGENT.md",
    "framework.yaml",
    "templates/setup/index.yaml",
]

# Files loaded lazily when setup reaches each step of docs/setup.md, in order.
READ_SETUP_STEPS = {
    "workspace": ["docs/setup.md"],
    "language": ["templates/messages/index.yaml"],
    "business_profile": ["config/templates/business.yaml"],
    "telegram_bot": ["docs/telegram-channel.md"],
    "inventory": ["docs/inventory.md", "docs/playbooks/index.md"],
    "faq": ["config/templates/faq.yaml"],
    "handoff": ["config/templates/handoff.yaml"],
    "reminders": [],
    "safety_ack": ["docs/safety.md"],
    "validator": ["docs/data-model.md"],
    "go_live": ["docs/runtime.md"],
}

# Setup used to read all of these before the first question. A lazy step must still load each one.
SETUP_MUST_LOAD = (
    "docs/setup.md",
    "docs/telegram-channel.md",
    "docs/inventory.md",
    "docs/playbooks/index.md",
    "docs/data-model.md",
    "docs/safety.md",
    "templates/messages/index.yaml",
    "config/templates/business.yaml",
)

SETUP_ENTRY_MAX_LINES = 210

READ_RUNTIME = [
    "AGENT.md",
    "docs/runtime.md",
    "docs/inventory.md",
    "docs/playbooks/index.md",
    "docs/data-model.md",
    "docs/safety.md",
    "docs/telegram-channel.md",
    "templates/messages/index.yaml",
]

WORKSPACE_FILES = ("business.yaml", "inventory.yaml", "faq.yaml", "handoff.yaml")

WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")

REQUIRED_FAQ_IDS = ("access", "prices", "payment", "cancellation", "languages", "hours")

REQUIRED_BOOKING_FIELDS = ("date", "time", "party_size", "name", "contact")

FORBIDDEN_KEY_PARTS = (
    "password",
    "passwd",
    "secret",
    "api_key",
    "apikey",
    "access_token",
    "refresh_token",
    "card_number",
    "gift_card",
    "cvv",
    "cvc",
)

ASCII_PHRASES = {
    "human_request_phrases": "HUMAN",
    "confirm_phrases": "YES",
    "cancel_phrases": "CANCEL",
    "change_phrases": "CHANGE",
    "none_phrases": "NONE",
    "stop_phrases": "STOP",
}

OWNER_COMMAND_TOKENS = {
    "approve": "APPROVE",
    "reject": "REJECT",
    "release": "RELEASE",
    "arrived": "ARRIVED",
    "no_show": "NO-SHOW",
    "pause": "PAUSE",
    "send": "SEND",
    "discard": "DISCARD",
    "say": "SAY",
}

LOCALE_RE = re.compile(r"^[a-z]{2}(-[A-Z]{2})?$")
PLACEHOLDER_RE = re.compile(r"\{([a-z_]+)\}")
OFFSET_RE = re.compile(r"^([1-9][0-9]*)([mhd])$")
TIMESTAMP_RE = re.compile(
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(Z|[+-][0-9]{2}:[0-9]{2})$"
)
CIVIL_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$")
DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
TIME_RE = re.compile(r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
CARD_RE = re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)")
URL_SECRET_RE = re.compile(r"(api_key|access_token|token|password)=", re.I)
USERNAME_RE = re.compile(r"^@[A-Za-z0-9_]{4,32}$")
BOT_USERNAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{1,29}[Bb][Oo][Tt]$")
TOKEN_ENV = "TELEGRAM_BOT_TOKEN"
# Something shaped like a Telegram bot token: the bot id, a colon, and the secret part.
TOKEN_RE = re.compile(r"\d{6,}:[A-Za-z0-9_-]{30,}")
# The old customer channel. Only docs/roadmap.md may still name it, to record why it was dropped.
_OLD = chr(88)
OLD_CHANNEL_RES = (
    re.compile(rf"(?<![A-Za-z0-9_\-]){_OLD}(?![A-Za-z0-9_\-]|\.)"),
    re.compile(rf"\b{_OLD.lower()}\.com\b", re.I),
    re.compile(r"\btwe" + r"et", re.I),
    re.compile(rf"\b{_OLD.lower()}[-_](sync|dm|poll|public|handle|user_id|event_id|connector|profile|plugin)", re.I),
    re.compile(rf"(?<![A-Za-z0-9_./-]){_OLD.lower()}\.(handle|user_id|connected|poll|limits|quiet_hours|send_mode|read_test|automated_label)\b"),
    re.compile(rf"(?<![A-Za-z0-9_\-]){_OLD.lower()}:[0-9]"),
    re.compile(rf"{_OLD} (plugin|account|connector|app|API|Chat)\b"),
)
OLD_CHANNEL_ALLOWED = {"docs/roadmap.md"}

SECRET_RES = (
    re.compile(r"sk_live_[A-Za-z0-9]"),
    re.compile(r"sk_test_[A-Za-z0-9]"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
)

AUDIT_KEYS = {
    "ts",
    "actor",
    "action",
    "booking_id",
    "conversation_id",
    "result",
    "source_id",
    "routine_id",
    "update_id",
    "outbound_id",
    "sample",
}

TELEGRAM_AUDIT_ACTIONS = {
    "telegram.verified",
    "telegram.webhook_deleted",
    "telegram.profile_set",
    "telegram.owner_linked",
    "telegram.polled",
    "telegram.lock.skipped",
    "telegram.message.received",
    "telegram.message.duplicate_ignored",
    "telegram.update.ignored",
    "telegram.reply.queued",
    "telegram.reply.drafted",
    "telegram.reply.sent",
    "telegram.reply.discarded",
    "telegram.reply.expired",
    "telegram.reply.failed",
    "telegram.reply.unknown",
    "telegram.reply.superseded",
    "telegram.owner_message.sent",
    "telegram.opt_out",
    "telegram.opt_in_resumed",
    "telegram.blocked",
    "telegram.rate_limited",
    "telegram.backoff.cleared",
    "telegram.degraded",
    "telegram.unauthorized",
    "telegram.conflict",
    "telegram.forbidden",
    "telegram.recovered",
    "telegram.paused_all",
    "telegram.released_all",
}

OPEN_OUTBOX = {"queued", "sending", "drafted", "unknown"}

# Telegram limits for the bot profile and commands (setMyDescription, setMyShortDescription, setMyCommands).
BOT_DESCRIPTION_LIMIT = 512
BOT_ABOUT_LIMIT = 120
COMMAND_DESCRIPTION_RANGE = (3, 256)
COMMAND_KEYS = ("command_start", "command_help", "command_human", "command_stop")
PROFILE_KEYS = ("telegram_bot_description", "telegram_bot_about") + COMMAND_KEYS
CUSTOMER_TEMPLATE_LIMIT = 1000
URL_RE = re.compile(r"https?://\S+")
ID_DIGITS_RE = re.compile(r"^[0-9-]+$")
PLACEHOLDER_VALUES = (
    (re.compile(r"^replace-me$"), "a replace-me id"),
    (re.compile(r"^@replace_me$", re.I), "the @replace_me handle"),
    (re.compile(r"^https?://(www\.)?example\.(com|org|net)(/|$)", re.I), "an example.com URL"),
    (re.compile(r"^000-0000$"), "postal code 000-0000"),
)

DOC_PATH_PREFIXES = ("docs/", "config/", "templates/", "examples/", "tools/")
DOC_ROOT_FILES = {"AGENT.md", "README.md", "README.ja.md", "README.zh-TW.md", "LICENSE", "framework.yaml"}
SNAKE_RE = re.compile(r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)+$")
BACKTICK_RE = re.compile(r"`([^`\n]+)`")
DOC_KEY_ALLOWLIST = {"api_key", "access_token", "card_number", "user_id", "issued_at"}
# Telegram Bot API names the docs may quote in backticks.
TELEGRAM_API_TERMS = {
    "allowed_updates",
    "retry_after",
    "parse_mode",
    "message_id",
    "chat_id",
    "is_bot",
    "error_code",
    "drop_pending_updates",
    "language_code",
}

# Conversation states the bot never names to a customer. Every other booking status and
# conversation state needs a localized status_<value> string in the message catalog.
SILENT_STATES = {"new", "active_ai", "closed"}
SUMMARY_LABEL_PREFIX = "summary_"
STATUS_KEY_PREFIX = "status_"

REMINDER_STATUS_FOR_ROUTINE = {
    "scheduled": {"scheduled"},
    "sent": {"sent", "replied_confirm", "replied_cancel", "no_reply"},
    "skipped": {"skipped"},
    "cancelled": {"skipped"},
    "failed": {"failed"},
}


def main(argv: list[str]) -> int:
    args = argv[1:]
    if not args:
        errors = full_check()
    else:
        errors = []
        if "--self-test" in args:
            errors.extend(prefix("self-test", self_test()))
            args = [arg for arg in args if arg != "--self-test"]
        if args[:1] == ["--ready"]:
            if len(args) != 2:
                errors.append("usage: validate.py --ready WORKSPACE")
            else:
                errors.extend(validate_workspace(Path(args[1]), ready=True))
        else:
            for arg in args:
                if arg.startswith("-"):
                    errors.append(f"unknown argument {arg}")
                    continue
                errors.extend(validate_workspace(Path(arg)))
    if errors:
        for error in errors:
            print(error)
        print(f"{len(errors)} error(s)")
        return 1
    print("OK")
    return 0


def full_check() -> list[str]:
    errors: list[str] = []
    errors.extend(prefix("framework", check_framework()))
    errors.extend(prefix("catalogs", check_catalogs()))
    errors.extend(prefix("docs", check_doc_references()))
    errors.extend(validate_workspace(ROOT / "config" / "templates"))
    for example in example_workspaces():
        errors.extend(validate_workspace(example))
    errors.extend(prefix("self-test", self_test()))
    return errors


def example_workspaces() -> list[Path]:
    return sorted(path.parent for path in (ROOT / "examples").glob("*/business.yaml"))


def prefix(scope: str, errors: list[str]) -> list[str]:
    return [f"{scope}: {error}" for error in errors]


def load_json(path: Path) -> object:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def check_framework() -> list[str]:
    errors: list[str] = []
    for relative in REQUIRED_FILES:
        if not (ROOT / relative).is_file():
            errors.append(f"missing {relative}")
    schema_dir = ROOT / "config" / "schemas"
    if not schema_dir.is_dir():
        errors.append("missing config/schemas")
    else:
        for path in sorted(schema_dir.glob("*.json")):
            relative = str(path.relative_to(ROOT))
            try:
                schema = load_json(path)
                resolved = resolve_refs(schema, schema, set())
            except (json.JSONDecodeError, ValueError) as exc:
                errors.append(f"{relative}: {exc}")
                continue
            errors.extend(lint_schema(resolved, relative))
            for name, sub in (schema.get("$defs") or {}).items():
                try:
                    errors.extend(lint_schema(resolve_refs(sub, schema, set()), f"{relative}#$defs/{name}"))
                except ValueError as exc:
                    errors.append(f"{relative}#$defs/{name}: {exc}")
    try:
        manifest = load_yaml(str(ROOT / "framework.yaml"))
    except (OSError, YamlError) as exc:
        return errors + [str(exc)]
    if not isinstance(manifest, dict):
        return errors + ["framework.yaml must be a mapping"]
    if manifest.get("schema_version") != 1:
        errors.append("framework.yaml schema_version must be 1")
    if manifest.get("phase") != 1:
        errors.append("framework.yaml phase must be 1")
    if manifest.get("repository") != "https://github.com/nkfly/inbound-booking-bot":
        errors.append("framework.yaml repository URL mismatch")
    if manifest.get("entry") != "AGENT.md":
        errors.append("framework.yaml entry must be AGENT.md")
    read_order = manifest.get("read_order")
    if not isinstance(read_order, dict):
        errors.append("framework.yaml read_order missing")
    else:
        if read_order.get("setup") != READ_SETUP:
            errors.append("framework.yaml read_order.setup does not match the validator")
        if read_order.get("runtime") != READ_RUNTIME:
            errors.append("framework.yaml read_order.runtime does not match the validator")
        for group in ("setup", "runtime"):
            for relative in read_order.get(group) or []:
                if not (ROOT / relative).is_file():
                    errors.append(f"read_order {group} missing {relative}")
        errors.extend(check_setup_steps(read_order))
    sentences = manifest.get("owner_setup_sentence")
    if not isinstance(sentences, dict):
        errors.append("framework.yaml owner_setup_sentence missing")
        sentences = {}
    readme_for = {"en": "README.md", "ja": "README.ja.md", "zh-TW": "README.zh-TW.md"}
    for locale, filename in readme_for.items():
        sentence = sentences.get(locale)
        path = ROOT / filename
        if not isinstance(sentence, str) or "https://github.com/nkfly/inbound-booking-bot" not in sentence:
            errors.append(f"owner_setup_sentence.{locale} must include the repository URL")
            continue
        if path.is_file() and sentence not in path.read_text(encoding="utf-8"):
            errors.append(f"{filename} must contain the {locale} setup sentence exactly")
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            if "```mermaid" not in text:
                errors.append(f"{filename} must include a mermaid diagram")
            if "AGENT.md" not in text:
                errors.append(f"{filename} must point agents at AGENT.md")
    minimum = manifest.get("minimum_locales")
    if minimum != ["en", "ja", "zh-TW"]:
        errors.append("minimum_locales must be en, ja, zh-TW")
    agent = ROOT / "AGENT.md"
    if agent.is_file():
        text = agent.read_text(encoding="utf-8")
        if sentences.get("en") and sentences["en"] not in text:
            errors.append("AGENT.md must contain the English setup sentence")
        for needle in ("dry_run", "ai_disclosure", "YES GO LIVE", "docs/safety.md"):
            if needle not in text:
                errors.append(f"AGENT.md must mention {needle}")
    license_text = (ROOT / "LICENSE").read_text(encoding="utf-8") if (ROOT / "LICENSE").is_file() else ""
    if "Permission is hereby granted" not in license_text or "MIT" not in license_text:
        errors.append("LICENSE must be the MIT license")
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in {".git", "__pycache__"} for part in path.parts):
            continue
        if path.suffix.lower() not in {".md", ".yaml", ".yml", ".json", ".py", ".jsonl", ".txt"}:
            continue
        try:
            body = path.read_text(encoding="utf-8")
        except UnicodeError as exc:
            errors.append(f"{path.relative_to(ROOT)}: {exc}")
            continue
        relative = str(path.relative_to(ROOT))
        errors.extend(find_secret_text(body, relative))
        if relative not in OLD_CHANNEL_ALLOWED:
            errors.extend(find_old_channel(body, relative))
    return errors


def find_secret_text(body: str, label: str) -> list[str]:
    errors = []
    for pattern in SECRET_RES:
        if pattern.search(body):
            errors.append(f"{label} matches secret pattern {pattern.pattern}")
    if TOKEN_RE.search(body):
        errors.append(f"{label} contains something shaped like a Telegram bot token; revoke it in BotFather and keep it only in {TOKEN_ENV}")
    return errors


def find_old_channel(body: str, label: str) -> list[str]:
    """The customer channel is Telegram; the dropped channel may be named only in docs/roadmap.md."""
    errors = []
    for number, line in enumerate(body.splitlines(), start=1):
        for pattern in OLD_CHANNEL_RES:
            match = pattern.search(line)
            if match:
                errors.append(f"{label}:{number}: leftover reference to the dropped channel ({match.group(0)!r}); the channel is Telegram")
                break
    return errors


def check_setup_steps(read_order: dict) -> list[str]:
    """The setup entry path stays short; every file it dropped is loaded by a later step."""
    errors: list[str] = []
    steps = read_order.get("setup_steps")
    if not isinstance(steps, dict):
        return ["framework.yaml read_order.setup_steps missing"]
    if list(steps) != list(READ_SETUP_STEPS) or any(
        (steps.get(name) or []) != files for name, files in READ_SETUP_STEPS.items()
    ):
        errors.append("framework.yaml read_order.setup_steps does not match the validator")
    try:
        gates = list(load_schema("setup-status.schema.json")["properties"]["gates"]["required"])
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        return errors + [f"setup-status schema: {exc}"]
    if list(steps)[1:] != gates:
        errors.append("read_order.setup_steps must list workspace, then every setup gate in order")
    loaded: set[str] = set(read_order.get("setup") or [])
    for name, files in steps.items():
        if not isinstance(files, list):
            errors.append(f"read_order.setup_steps.{name} must be a list")
            continue
        for relative in files:
            if not isinstance(relative, str) or not (ROOT / relative).is_file():
                errors.append(f"read_order setup_steps.{name} missing {relative}")
            loaded.add(relative)
    for relative in SETUP_MUST_LOAD:
        if relative not in loaded:
            errors.append(f"setup never loads {relative}; add it to the step that needs it")
    total = 0
    for relative in read_order.get("setup") or []:
        path = ROOT / relative
        if path.is_file():
            total += len(path.read_text(encoding="utf-8").splitlines())
    if total > SETUP_ENTRY_MAX_LINES:
        errors.append(f"read_order.setup is {total} lines; keep the entry path under {SETUP_ENTRY_MAX_LINES}")
    setup_doc = ROOT / "docs" / "setup.md"
    if setup_doc.is_file():
        text = setup_doc.read_text(encoding="utf-8")
        for relative in sorted({item for files in steps.values() if isinstance(files, list) for item in files}):
            if relative != "docs/setup.md" and f"`{relative}`" not in text:
                errors.append(f"docs/setup.md must name `{relative}` at the step that loads it")
    return errors


def lint_schema(schema: object, path: str) -> list[str]:
    errors: list[str] = []
    if not isinstance(schema, dict):
        return [f"{path}: schema must be an object"]
    unknown = sorted(set(schema) - SCHEMA_KEYS)
    if unknown:
        errors.append(f"{path}: unknown schema keywords {unknown}")
    if "type" in schema and schema["type"] not in TYPES:
        errors.append(f"{path}: unsupported type {schema['type']!r}")
    if "pattern" in schema:
        try:
            re.compile(schema["pattern"])
        except re.error as exc:
            errors.append(f"{path}: bad pattern {exc}")
    if "additionalProperties" in schema and not isinstance(schema["additionalProperties"], (bool, dict)):
        errors.append(f"{path}: additionalProperties must be a boolean or a schema")
    properties = schema.get("properties")
    if "properties" in schema and not isinstance(properties, dict):
        errors.append(f"{path}: properties must be an object")
        properties = {}
    if isinstance(properties, dict):
        for key, sub in properties.items():
            errors.extend(lint_schema(sub, f"{path}.properties.{key}"))
    if isinstance(schema.get("additionalProperties"), dict):
        errors.extend(lint_schema(schema["additionalProperties"], f"{path}.additionalProperties"))
    if "items" in schema:
        errors.extend(lint_schema(schema["items"], f"{path}.items"))
    required = schema.get("required")
    if "required" in schema:
        if not isinstance(required, list) or not all(isinstance(item, str) for item in required):
            errors.append(f"{path}: required must be a list of strings")
        elif isinstance(properties, dict):
            for key in required:
                if key not in properties:
                    errors.append(f"{path}: required {key} is not in properties")
    if "enum" in schema and not isinstance(schema["enum"], list):
        errors.append(f"{path}: enum must be a list")
    return errors


def validate_instance(instance: object, schema: dict, path: str = "$") -> list[str]:
    errors: list[str] = []
    if "const" in schema and instance != schema["const"]:
        return [f"{path}: expected {schema['const']!r}"]
    expected = schema.get("type")
    if expected is not None and not type_ok(instance, expected):
        return [f"{path}: expected type {expected}, got {json_type(instance)}"]
    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: {instance!r} is not one of {schema['enum']}")
    if expected == "string" and isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append(f"{path}: shorter than {schema['minLength']}")
        if "maxLength" in schema and len(instance) > schema["maxLength"]:
            errors.append(f"{path}: longer than {schema['maxLength']}")
        if "pattern" in schema and re.search(schema["pattern"], instance) is None:
            errors.append(f"{path}: does not match {schema['pattern']}")
    if expected in {"integer", "number"} and isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(f"{path}: below minimum {schema['minimum']}")
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append(f"{path}: above maximum {schema['maximum']}")
    if expected == "array" and isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(f"{path}: fewer than {schema['minItems']} items")
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            errors.append(f"{path}: more than {schema['maxItems']} items")
        if "items" in schema:
            for index, item in enumerate(instance):
                errors.extend(validate_instance(item, schema["items"], f"{path}[{index}]"))
    if expected == "object" and isinstance(instance, dict):
        if "minProperties" in schema and len(instance) < schema["minProperties"]:
            errors.append(f"{path}: fewer than {schema['minProperties']} properties")
        if "maxProperties" in schema and len(instance) > schema["maxProperties"]:
            errors.append(f"{path}: more than {schema['maxProperties']} properties")
        properties = schema.get("properties", {})
        additional = schema.get("additionalProperties", True)
        for key in schema.get("required", []):
            if key not in instance:
                errors.append(f"{path}.{key}: missing required property")
        for key, value in instance.items():
            child = f"{path}.{key}"
            if key in properties:
                errors.extend(validate_instance(value, properties[key], child))
            elif additional is False:
                errors.append(f"{child}: additional property is not allowed")
            elif isinstance(additional, dict):
                errors.extend(validate_instance(value, additional, child))
    return errors


def type_ok(value: object, expected: str) -> bool:
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "null":
        return value is None
    return False


def json_type(value: object) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


def load_schema(name: str) -> dict:
    path = ROOT / "config" / "schemas" / name
    schema = load_json(path)
    if not isinstance(schema, dict):
        raise TypeError(f"{name} is not an object")
    resolved = resolve_refs(schema, schema, set())
    if not isinstance(resolved, dict):
        raise TypeError(f"{name} did not resolve to an object")
    return resolved


def resolve_refs(node: object, root: dict, seen: set[str]) -> object:
    if isinstance(node, dict):
        if "$ref" in node:
            if set(node) != {"$ref"}:
                raise ValueError(f"$ref cannot sit next to other keywords: {sorted(node)}")
            ref = node["$ref"]
            if not isinstance(ref, str) or not ref.startswith("#/$defs/"):
                raise ValueError(f"unsupported ref {ref!r}")
            name = ref.removeprefix("#/$defs/")
            if name in seen:
                raise ValueError(f"cyclic ref {ref}")
            target = root.get("$defs", {}).get(name) if isinstance(root.get("$defs"), dict) else None
            if not isinstance(target, dict):
                raise ValueError(f"missing {ref}")
            return resolve_refs(copy.deepcopy(target), root, seen | {name})
        return {key: resolve_refs(value, root, seen) for key, value in node.items() if key != "$defs"}
    if isinstance(node, list):
        return [resolve_refs(item, root, seen) for item in node]
    return node


def check_catalogs() -> list[str]:
    errors: list[str] = []
    try:
        messages = load_catalog(ROOT / "templates" / "messages")
        prompts = load_catalog(ROOT / "templates" / "setup")
    except (OSError, YamlError, ValueError) as exc:
        return [str(exc)]
    errors.extend(messages["errors"])
    errors.extend(prompts["errors"])
    message_locales = [(item["id"], item["label"]) for item in messages["locales"]]
    prompt_locales = [(item["id"], item["label"]) for item in prompts["locales"]]
    if message_locales != prompt_locales:
        errors.append("setup locales must match message locales (id and label, same order)")
    ids = [item[0] for item in message_locales]
    for required in ("en", "ja", "zh-TW"):
        if required not in ids:
            errors.append(f"catalog is missing required locale {required}")
    errors.extend(check_status_keys(messages["placeholders"]))
    for locale, bucket in messages["bodies"].items():
        for key, value in sorted(bucket.items()):
            if key.startswith("owner_") or not isinstance(value, str):
                continue
            for token in internal_tokens_in(value):
                errors.append(f"messages/{locale}: keys.{key} shows the internal value {token} to a customer")
    return errors


def customer_statuses() -> list[str]:
    """Booking statuses and conversation states a customer may be told about."""
    booking = load_schema("booking.schema.json")
    conversation = load_schema("conversation.schema.json")
    values = list(booking["properties"]["status"]["enum"])
    values += [item for item in conversation["properties"]["state"]["enum"] if item not in SILENT_STATES]
    return list(dict.fromkeys(values))


def check_status_keys(placeholders: dict) -> list[str]:
    errors = []
    expected = {STATUS_KEY_PREFIX + value for value in customer_statuses()}
    found = {key for key in placeholders if key.startswith(STATUS_KEY_PREFIX)}
    for key in sorted(expected - found):
        errors.append(f"messages: missing customer status text {key}")
    for key in sorted(found - expected):
        errors.append(f"messages: {key} does not match a booking status or conversation state")
    for key in sorted(found):
        if placeholders[key]:
            errors.append(f"messages: {key} must not take placeholders")
    return errors


_INTERNAL_RE: re.Pattern | None = None


def internal_tokens_in(text: str) -> list[str]:
    """Snake_case enum values from the booking and conversation schemas found in text."""
    global _INTERNAL_RE
    if _INTERNAL_RE is None:
        tokens: set[str] = set()

        def walk(node: object) -> None:
            if isinstance(node, dict):
                for key, value in node.items():
                    if key == "enum" and isinstance(value, list):
                        tokens.update(item for item in value if isinstance(item, str) and "_" in item)
                    walk(value)
            elif isinstance(node, list):
                for item in node:
                    walk(item)

        for name in ("booking.schema.json", "conversation.schema.json", "availability-check.schema.json"):
            walk(load_schema(name))
        pattern = "|".join(re.escape(item) for item in sorted(tokens, key=len, reverse=True))
        _INTERNAL_RE = re.compile(rf"(?<![A-Za-z0-9_])({pattern})(?![A-Za-z0-9_])")
    return sorted(set(_INTERNAL_RE.findall(text)))


def summary_labels(bucket: object) -> set[str]:
    """The fixed text before the first placeholder of each summary_ line, such as 'When:'."""
    labels = set()
    if isinstance(bucket, dict):
        for key, value in bucket.items():
            if key.startswith(SUMMARY_LABEL_PREFIX) and isinstance(value, str):
                label = value.split("{", 1)[0].strip()
                if label:
                    labels.add(label)
    return labels


def doc_files() -> list[Path]:
    files = [ROOT / name for name in ("AGENT.md", "README.md", "README.ja.md", "README.zh-TW.md")]
    files.extend(sorted((ROOT / "docs").rglob("*.md")))
    files.extend(sorted((ROOT / "examples").glob("*/README.md")))
    return [path for path in files if path.is_file()]


def known_identifiers() -> set[str]:
    names: set[str] = set(DOC_KEY_ALLOWLIST) | TELEGRAM_API_TERMS

    def walk_schema(node: object) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "properties" and isinstance(value, dict):
                    names.update(value)
                if key in ("enum", "const"):
                    for item in value if isinstance(value, list) else [value]:
                        if isinstance(item, str):
                            names.add(item)
                walk_schema(value)
        elif isinstance(node, list):
            for item in node:
                walk_schema(item)

    def walk_yaml(node: object) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                names.add(key)
                if key == "id" and isinstance(value, str):
                    names.add(value)
                walk_yaml(value)
        elif isinstance(node, list):
            for item in node:
                walk_yaml(item)

    for path in (ROOT / "config" / "schemas").glob("*.json"):
        try:
            walk_schema(load_json(path))
        except (OSError, json.JSONDecodeError):
            continue
    yaml_paths = [ROOT / "framework.yaml"]
    yaml_paths.extend((ROOT / "templates").rglob("*.yaml"))
    yaml_paths.extend((ROOT / "config" / "templates").rglob("*.yaml"))
    for path in yaml_paths:
        try:
            walk_yaml(load_yaml(str(path)))
        except (OSError, YamlError):
            continue
    return names


def check_doc_references() -> list[str]:
    """Backticked paths must exist, backticked snake_case names must be real keys,
    and every message and setup key must be named somewhere in the docs."""
    errors: list[str] = []
    try:
        messages = load_catalog(ROOT / "templates" / "messages")
        prompts = load_catalog(ROOT / "templates" / "setup")
    except (OSError, YamlError, ValueError) as exc:
        return [str(exc)]
    known = known_identifiers()
    known.update(messages["placeholders"])
    known.update(prompts["placeholders"])
    for names in list(messages["placeholders"].values()) + list(prompts["placeholders"].values()):
        known.update(names)
    mentioned: dict[Path, set[str]] = {}
    for path in doc_files():
        rel = str(path.relative_to(ROOT))
        text = path.read_text(encoding="utf-8")
        spans = set(BACKTICK_RE.findall(text))
        mentioned[path] = spans
        for span in sorted(spans):
            token = span.strip()
            if any(char in token for char in "<>*…") or " " in token:
                continue
            if token.startswith(DOC_PATH_PREFIXES) or token in DOC_ROOT_FILES:
                if "{" in token:
                    continue
                target = token.split("#", 1)[0].rstrip("/")
                if not (ROOT / target).exists():
                    errors.append(f"{rel}: `{token}` does not exist")
                continue
            bare = token[1:-1] if token.startswith("{") and token.endswith("}") else token
            if SNAKE_RE.fullmatch(bare) and bare not in known:
                errors.append(f"{rel}: `{token}` is not a known key, field, or value")
    procedure_docs = [ROOT / "AGENT.md"] + sorted((ROOT / "docs").glob("*.md"))
    procedure_spans: set[str] = set()
    for path in procedure_docs:
        procedure_spans |= mentioned.get(path, set())
    for key in sorted(messages["placeholders"]):
        if key not in procedure_spans:
            errors.append(f"message key {key} is not referenced by AGENT.md or docs/*.md")
    setup_spans = mentioned.get(ROOT / "docs" / "setup.md", set())
    for key in sorted(prompts["placeholders"]):
        if key not in setup_spans:
            errors.append(f"setup prompt {key} is not referenced by docs/setup.md")
    return errors


def load_catalog(directory: Path) -> dict:
    errors: list[str] = []
    index_path = directory / "index.yaml"
    index = load_yaml(str(index_path))
    if not isinstance(index, dict):
        raise ValueError(f"{index_path}: must be a mapping")
    if index.get("schema_version") != 1:
        errors.append(f"{index_path}: schema_version must be 1")
    locales = index.get("locales")
    required = index.get("required_keys")
    if not isinstance(locales, list) or not locales:
        raise ValueError(f"{index_path}: locales must be a non-empty list")
    if not isinstance(required, list) or not required:
        raise ValueError(f"{index_path}: required_keys must be a non-empty list")
    seen_ids: set[str] = set()
    seen_files: set[str] = set()
    locale_rows = []
    for row in locales:
        if not isinstance(row, dict):
            errors.append(f"{index_path}: locale entry must be a mapping")
            continue
        locale_id = row.get("id")
        label = row.get("label")
        filename = row.get("file")
        if not isinstance(locale_id, str) or LOCALE_RE.fullmatch(locale_id) is None:
            errors.append(f"{index_path}: bad locale id {locale_id!r}")
            continue
        if locale_id in seen_ids:
            errors.append(f"{index_path}: duplicate locale {locale_id}")
        seen_ids.add(locale_id)
        if not isinstance(label, str) or not label.strip():
            errors.append(f"{index_path}: locale {locale_id} needs a label")
        if not isinstance(filename, str) or "/" in filename or filename.startswith("."):
            errors.append(f"{index_path}: bad file for {locale_id}")
            continue
        if filename in seen_files:
            errors.append(f"{index_path}: duplicate file {filename}")
        seen_files.add(filename)
        locale_rows.append({"id": locale_id, "label": label, "file": filename})
    placeholder_map: dict[str, list[str]] = {}
    for row in required:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str):
            errors.append(f"{index_path}: required key entries need an id")
            continue
        key_id = row["id"]
        placeholders = row.get("placeholders", [])
        if key_id in placeholder_map:
            errors.append(f"{index_path}: duplicate required key {key_id}")
        if not isinstance(placeholders, list) or not all(isinstance(item, str) for item in placeholders):
            errors.append(f"{index_path}: placeholders for {key_id} must be a list of strings")
            placeholders = []
        placeholder_map[key_id] = placeholders
    bodies: dict[str, dict] = {}
    kind = "keys" if directory.name == "messages" else "prompts"
    schema_name = "message.schema.json" if kind == "keys" else "setup-prompt.schema.json"
    schema = load_schema(schema_name)
    for row in locale_rows:
        path = directory / row["file"]
        try:
            document = load_yaml(str(path))
        except (OSError, YamlError) as exc:
            errors.append(str(exc))
            continue
        rel = str(path.relative_to(ROOT))
        errors.extend(validate_instance(document, schema, rel))
        if not isinstance(document, dict):
            continue
        if document.get("locale") != row["id"]:
            errors.append(f"{rel}: locale must be {row['id']}")
        if document.get("label") != row["label"]:
            errors.append(f"{rel}: label must be {row['label']!r}")
        bucket = document.get(kind)
        if not isinstance(bucket, dict):
            continue
        bodies[row["id"]] = bucket
        expected = set(placeholder_map)
        found = set(bucket)
        if found != expected:
            missing = sorted(expected - found)
            extra = sorted(found - expected)
            if missing:
                errors.append(f"{rel}: missing {kind} {missing}")
            if extra:
                errors.append(f"{rel}: unknown {kind} {extra}")
        for key_id, placeholders in placeholder_map.items():
            value = bucket.get(key_id)
            if not isinstance(value, str):
                continue
            if value.strip() == "":
                errors.append(f"{rel}: {kind}.{key_id} is empty")
            errors.extend(check_placeholders(value, placeholders, f"{rel}:{kind}.{key_id}"))
        if kind == "keys":
            errors.extend(check_phrase_lists(document, rel))
            errors.extend(check_text_limits(bucket, rel))
        errors.extend(find_forbidden(document, rel))
    if kind == "keys":
        for locale, bucket in bodies.items():
            disclosure = bucket.get("ai_disclosure")
            if isinstance(disclosure, str) and not (20 <= len(disclosure.strip()) <= 500):
                errors.append(f"{directory.name}/{locale}: ai_disclosure must be 20 to 500 characters")
    return {"errors": errors, "locales": locale_rows, "placeholders": placeholder_map, "bodies": bodies}


def check_placeholders(text: str, allowed: list[str], path: str) -> list[str]:
    found = PLACEHOLDER_RE.findall(text)
    errors = []
    allowed_set = set(allowed)
    for name in sorted(set(found) - allowed_set):
        errors.append(f"{path}: unexpected placeholder {{{name}}}")
    for name in allowed:
        if f"{{{name}}}" not in text:
            errors.append(f"{path}: missing placeholder {{{name}}}")
    if text.count("{") != len(found) or text.count("}") != len(found):
        errors.append(f"{path}: unbalanced or non-placeholder braces")
    return errors


def check_phrase_lists(document: dict, path: str) -> list[str]:
    errors = []
    for field, token in ASCII_PHRASES.items():
        values = document.get(field)
        if not isinstance(values, list):
            continue
        if len(values) != len(set(values)):
            errors.append(f"{path}: duplicate entries in {field}")
        if token not in values:
            errors.append(f"{path}: {field} must include the shared token {token}")
    return errors


def check_text_limits(bucket: dict, path: str) -> list[str]:
    errors = []
    for key, limit in (("telegram_bot_description", BOT_DESCRIPTION_LIMIT), ("telegram_bot_about", BOT_ABOUT_LIMIT)):
        value = bucket.get(key)
        if isinstance(value, str) and len(value.strip()) > limit:
            errors.append(f"{path}: keys.{key} is longer than Telegram's {limit} characters")
    low, high = COMMAND_DESCRIPTION_RANGE
    for key in COMMAND_KEYS:
        value = bucket.get(key)
        if isinstance(value, str) and not (low <= len(value.strip()) <= high) or isinstance(value, str) and "\n" in value.strip():
            errors.append(f"{path}: keys.{key} must be one line of {low} to {high} characters")
    for key, value in bucket.items():
        if key.startswith("owner_") or key in PROFILE_KEYS or not isinstance(value, str):
            continue
        if len(value) > CUSTOMER_TEMPLATE_LIMIT:
            errors.append(f"{path}: keys.{key} is longer than {CUSTOMER_TEMPLATE_LIMIT} characters")
    return errors


def find_forbidden(value: object, path: str, id_field: bool = False) -> list[str]:
    errors = []
    if isinstance(value, dict):
        for key, item in value.items():
            if bad_key(key):
                errors.append(f"{path}.{key}: forbidden field name")
            errors.extend(find_forbidden(item, f"{path}.{key}", is_id_key(key)))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            errors.extend(find_forbidden(item, f"{path}[{index}]", id_field))
    elif isinstance(value, str):
        if URL_SECRET_RE.search(value):
            errors.append(f"{path}: URL or text contains an embedded credential query")
        if CARD_RE.search(value) and not (id_field and ID_DIGITS_RE.fullmatch(value)):
            errors.append(f"{path}: looks like a payment card number")
    return errors


def is_id_key(key: str) -> bool:
    # Telegram user, chat, and bot ids are long digit strings that can look like card numbers.
    return key == "id" or key.endswith("_id") or key.endswith("_ids")


def bad_key(key: str) -> bool:
    norm = key.lower().replace("-", "")
    return any(part.replace("_", "") in norm for part in FORBIDDEN_KEY_PARTS)


def validate_workspace(path: Path, *, ready=False, live_only=False) -> list[str]:
    workspace = path if path.is_absolute() else (Path.cwd() / path).resolve()
    display = str(path)
    errors: list[str] = []
    if not workspace.is_dir():
        return [f"{display}: workspace directory not found"]
    documents: dict[str, object] = {}
    for filename in WORKSPACE_FILES:
        file_path = workspace / filename
        if not file_path.is_file():
            errors.append(f"{display}: missing {filename}")
            continue
        try:
            documents[filename] = load_yaml(str(file_path))
        except YamlError as exc:
            errors.append(f"{display}: {exc}")
    if len(documents) != len(WORKSPACE_FILES):
        return errors
    schemas = {
        "business.yaml": load_schema("business.schema.json"),
        "inventory.yaml": load_schema("inventory.schema.json"),
        "faq.yaml": load_schema("faq.schema.json"),
        "handoff.yaml": load_schema("handoff.schema.json"),
    }
    for filename, schema in schemas.items():
        errors.extend(validate_instance(documents[filename], schema, f"{display}/{filename}"))
        errors.extend(find_forbidden(documents[filename], f"{display}/{filename}"))
    business = documents["business.yaml"]
    if live_only and (
        not isinstance(business, dict) or business.get("mode") != "live" or business.get("fixture") != "owner"
    ):
        return errors + [f"{display}: send requires mode live and fixture owner"]
    if ready:
        if not isinstance(business, dict) or business.get("mode") != "dry_run":
            return errors + [f"{display}: --ready expects an owner workspace still in dry_run"]
        business = dict(business, mode="live")
    inventory = documents["inventory.yaml"]
    faq = documents["faq.yaml"]
    handoff = documents["handoff.yaml"]
    if not all(isinstance(item, dict) for item in (business, inventory, faq, handoff)):
        return errors
    try:
        catalog = load_catalog(ROOT / "templates" / "messages")
    except (OSError, YamlError, ValueError) as exc:
        return errors + [str(exc)]
    errors.extend(prefix(f"{display} catalogs", catalog["errors"]))
    errors.extend(apply_message_overrides(display, workspace, catalog))
    errors.extend(cross_check_config(display, business, inventory, faq, handoff, catalog))
    for file_path in sorted(workspace.rglob("*")):
        if file_path.is_file() and file_path.suffix.lower() in {".md", ".yaml", ".yml", ".json", ".jsonl", ".txt"}:
            try:
                body = file_path.read_text(encoding="utf-8")
            except (OSError, UnicodeError):
                continue
            errors.extend(find_secret_text(body, f"{display}/{file_path.relative_to(workspace)}"))
    data_dir = workspace / str(business.get("data_dir", "data"))
    errors.extend(validate_data(display, workspace, data_dir, business, inventory, catalog))
    return errors


def apply_message_overrides(display: str, workspace: Path, catalog: dict) -> list[str]:
    directory = workspace / "messages"
    if not directory.is_dir():
        return []
    errors: list[str] = []
    schema = load_schema("message.schema.json")
    placeholders = catalog.get("placeholders") or {}
    known = catalog_ids(catalog)
    for path in sorted(directory.glob("*.yaml")):
        rel = f"{display}/messages/{path.name}"
        try:
            document = load_yaml(str(path))
        except YamlError as exc:
            errors.append(str(exc))
            continue
        errors.extend(validate_instance(document, schema, rel))
        errors.extend(find_forbidden(document, rel))
        if not isinstance(document, dict):
            continue
        errors.extend(check_phrase_lists(document, rel))
        locale = document.get("locale")
        bucket = document.get("keys")
        if locale not in known:
            errors.append(f"{rel}: locale {locale} is not in the framework catalog")
            continue
        if not isinstance(bucket, dict):
            continue
        expected = set(placeholders)
        if set(bucket) != expected:
            errors.append(f"{rel}: override keys must match the catalog exactly")
        else:
            errors.extend(check_text_limits(bucket, rel))
            catalog.setdefault("bodies", {})[locale] = bucket
            for key_id, names in placeholders.items():
                value = bucket.get(key_id)
                if isinstance(value, str):
                    errors.extend(check_placeholders(value, names, f"{rel}:keys.{key_id}"))
    return errors


def cross_check_config(display, business, inventory, faq, handoff, catalog) -> list[str]:
    errors = []
    fixture = business.get("fixture")
    mode = business.get("mode")
    locales = catalog_ids(catalog)
    languages = business.get("languages") if isinstance(business.get("languages"), dict) else {}
    customers = languages.get("customers") if isinstance(languages.get("customers"), list) else []
    owner_language = languages.get("owner")
    default_language = languages.get("customer_default")
    if default_language not in customers:
        errors.append(f"{display}: languages.customer_default must be one of languages.customers")
    if owner_language not in locales:
        errors.append(f"{display}: owner language {owner_language} has no message catalog")
    for locale in customers:
        if locale not in locales:
            errors.append(f"{display}: customer language {locale} has no message catalog")
    zone = business.get("timezone")
    zones = available_timezones()
    if isinstance(zone, str) and zones and zone not in zones:
        errors.append(f"{display}: unknown timezone {zone}")
    if fixture == "owner":
        for name, document in (
            ("business.yaml", business),
            ("inventory.yaml", inventory),
            ("faq.yaml", faq),
            ("handoff.yaml", handoff),
        ):
            errors.extend(find_placeholder_values(document, f"{display}/{name}"))
    if fixture in {"template", "example"} and mode != "dry_run":
        errors.append(f"{display}: fixture {fixture} must stay mode dry_run")
    if mode == "live":
        if fixture != "owner":
            errors.append(f"{display}: mode live is only for fixture owner")
        if telegram_block(business).get("connected") is not True:
            errors.append(f"{display}: mode live requires telegram.connected true")
        go_live = business.get("go_live") if isinstance(business.get("go_live"), dict) else {}
        safety = business.get("safety_ack") if isinstance(business.get("safety_ack"), dict) else {}
        if go_live.get("approved") is not True:
            errors.append(f"{display}: mode live requires go_live.approved true")
        if safety.get("recorded") is not True:
            errors.append(f"{display}: mode live requires safety_ack.recorded true")
    errors.extend(check_ack(display, business.get("go_live"), "go_live", "YES GO LIVE", "approved"))
    errors.extend(check_ack(display, business.get("safety_ack"), "safety_ack", "YES I UNDERSTAND", "recorded"))
    if fixture == "example":
        notes = business.get("notes_for_agent", "")
        safety_note = (business.get("safety_ack") or {}).get("note", "")
        if not isinstance(notes, str) or "fictional" not in notes.lower():
            errors.append(f"{display}: example notes_for_agent must say the shop is fictional")
        if not isinstance(safety_note, str) or "fictional" not in safety_note.lower():
            errors.append(f"{display}: example safety acknowledgement must be marked fictional")
    todos = []
    for name, document in (
        ("business.yaml", business),
        ("inventory.yaml", inventory),
        ("faq.yaml", faq),
        ("handoff.yaml", handoff),
    ):
        find_todos(document, f"{display}/{name}", todos)
    if fixture == "template" and not todos:
        errors.append(f"{display}: template workspace must keep at least one TODO placeholder")
    if fixture != "template" and todos:
        for item in todos:
            errors.append(f"{item}: replace TODO before using this workspace")
    errors.extend(check_telegram_settings(display, business, handoff))
    errors.extend(check_hours(display, "inventory", (inventory.get("hours") or {}), business.get("timezone")))
    errors.extend(check_hours(display, "handoff", (handoff.get("hours") or {}), business.get("timezone")))
    if (inventory.get("hours") or {}).get("timezone") != business.get("timezone"):
        errors.append(f"{display}: inventory timezone must match business timezone")
    if (handoff.get("hours") or {}).get("timezone") != business.get("timezone"):
        errors.append(f"{display}: handoff timezone must match business timezone")
    if inventory.get("local_store_is_source_of_truth") is not False:
        errors.append(f"{display}: local files are not the source of truth in phase 1")
    errors.extend(check_offerings(display, inventory, customers, locales, owner_language))
    errors.extend(check_sources(display, inventory))
    errors.extend(check_faq(display, faq, customers, locales))
    errors.extend(check_handoff(display, handoff, sorted(set(customers) | ({owner_language} if isinstance(owner_language, str) else set())), locales))
    if handoff.get("pause_ai") is not True:
        errors.append(f"{display}: pause_ai must stay true in phase 1")
    return errors


def telegram_block(business: dict) -> dict:
    block = business.get("telegram")
    return block if isinstance(block, dict) else {}


def check_telegram_settings(display: str, business: dict, handoff: dict) -> list[str]:
    tg = telegram_block(business)
    errors = []
    if tg.get("token_env") != TOKEN_ENV:
        errors.append(f"{display}: telegram.token_env must be {TOKEN_ENV}; the token itself never goes in a file")
    username = tg.get("bot_username")
    if isinstance(username, str) and BOT_USERNAME_RE.fullmatch(username) is None:
        errors.append(f"{display}: telegram.bot_username must be the bot's username without @, ending in bot")
    if tg.get("connected") is True:
        for field in ("bot_username", "bot_id", "verified_at"):
            if not tg.get(field):
                errors.append(f"{display}: telegram.connected true requires telegram.{field} from getMe")
    owner_id = tg.get("owner_user_id")
    link = tg.get("owner_link") if isinstance(tg.get("owner_link"), dict) else None
    if link is not None:
        if link.get("status") in {"linked", "failed"} and not link.get("at"):
            errors.append(f"{display}: telegram.owner_link.at is required once the link has run")
        if link.get("status") == "linked" and not owner_id:
            errors.append(f"{display}: telegram.owner_link linked requires telegram.owner_user_id")
        if link.get("status") != "linked" and owner_id:
            errors.append(f"{display}: telegram.owner_user_id is set only by a linked owner link")
    if owner_id and owner_id == tg.get("bot_id"):
        errors.append(f"{display}: telegram.owner_user_id must be the owner's own account, not the bot")
    poll = tg.get("poll") if isinstance(tg.get("poll"), dict) else None
    if poll is not None:
        interval = poll.get("interval_minutes")
        quiet_interval = poll.get("quiet_interval_minutes")
        if isinstance(interval, int) and isinstance(quiet_interval, int) and quiet_interval < interval:
            errors.append(f"{display}: telegram.poll.quiet_interval_minutes must be at least interval_minutes")
    quiet = quiet_window(business)
    if quiet is not None:
        if quiet[0] == quiet[1]:
            errors.append(f"{display}: telegram.quiet_hours start and end must differ")
        sweep = (business.get("reminders") or {}).get("no_show_sweep_local_time")
        if isinstance(sweep, str) and TIME_RE.fullmatch(sweep) and in_quiet(minutes(sweep), quiet):
            errors.append(f"{display}: no_show_sweep_local_time {sweep} falls inside telegram.quiet_hours")
    domains = tg.get("allowed_link_domains")
    policy = tg.get("privacy_policy_url")
    if isinstance(domains, list) and domains and isinstance(policy, str) and policy:
        host = policy.split("://", 1)[-1].split("/", 1)[0].lower()
        if host not in domains:
            errors.append(f"{display}: telegram.privacy_policy_url host {host} is not in telegram.allowed_link_domains")
    if business.get("mode") == "live":
        for field in ("bot_username", "bot_id", "owner_user_id", "owner_link", "poll", "quiet_hours", "limits"):
            if not tg.get(field):
                errors.append(f"{display}: mode live requires telegram.{field}")
        if link is not None and link.get("status") != "linked":
            errors.append(f"{display}: mode live requires telegram.owner_link.status linked")
    channels = handoff.get("channels") if isinstance(handoff.get("channels"), list) else []
    for index, channel in enumerate(channels):
        if isinstance(channel, dict) and channel.get("type") == "telegram_owner" and not owner_id:
            errors.append(f"{display}/handoff.yaml channels[{index}]: a telegram_owner channel needs telegram.owner_user_id from the owner link")
    return errors


def quiet_window(business: dict) -> tuple[int, int] | None:
    quiet = telegram_block(business).get("quiet_hours")
    if not isinstance(quiet, dict) or quiet.get("enabled") is not True:
        return None
    start, end = quiet.get("start"), quiet.get("end")
    if not (isinstance(start, str) and TIME_RE.fullmatch(start) and isinstance(end, str) and TIME_RE.fullmatch(end)):
        return None
    return minutes(start), minutes(end)


def in_quiet(minute_of_day: int, window: tuple[int, int]) -> bool:
    start, end = window
    if start < end:
        return start <= minute_of_day < end
    return minute_of_day >= start or minute_of_day < end


def catalog_ids(catalog: dict) -> set[str]:
    return {row["id"] for row in catalog.get("locales", [])}


def check_ack(display: str, block: object, name: str, phrase: str, flag: str) -> list[str]:
    if not isinstance(block, dict):
        return []
    errors = []
    on = block.get(flag) is True
    if on:
        if block.get("phrase") != phrase:
            errors.append(f"{display}: {name}.phrase must be exactly {phrase!r} once recorded")
        when = block.get("at")
        if not isinstance(when, str) or TIMESTAMP_RE.fullmatch(when) is None or not valid_timestamp(when):
            errors.append(f"{display}: {name} needs a timestamp when it is recorded")
    else:
        if block.get("phrase") not in ("", None):
            errors.append(f"{display}: {name}.phrase must be empty until the owner uses the exact phrase")
        if block.get("at") not in ("", None):
            errors.append(f"{display}: {name} timestamp must be empty until recorded")
    return errors


def valid_timestamp(value: str) -> bool:
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


def find_placeholder_values(value: object, path: str) -> list[str]:
    errors: list[str] = []
    if isinstance(value, str):
        for pattern, label in PLACEHOLDER_VALUES:
            if pattern.search(value.strip()):
                errors.append(f"{path}: still has {label}; replace it with the shop's real value")
    elif isinstance(value, dict):
        for key, item in value.items():
            if key in ("notes_for_agent", "note", "notes"):
                continue
            errors.extend(find_placeholder_values(item, f"{path}.{key}"))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            errors.extend(find_placeholder_values(item, f"{path}[{index}]"))
    return errors


def find_todos(value: object, path: str, found: list[str]) -> None:
    if isinstance(value, str) and value.startswith("TODO:"):
        found.append(path)
    elif isinstance(value, dict):
        for key, item in value.items():
            find_todos(item, f"{path}.{key}", found)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            find_todos(item, f"{path}[{index}]", found)


def check_hours(display: str, label: str, hours: object, timezone: object) -> list[str]:
    if not isinstance(hours, dict):
        return []
    errors = []
    if hours.get("timezone") != timezone:
        errors.append(f"{display}: {label} hours timezone must match the business")
    weekly = hours.get("weekly")
    if not isinstance(weekly, dict):
        return errors
    grid = hours.get("slot_grid_minutes", 30)
    for day in WEEKDAYS:
        ranges = weekly.get(day)
        if not isinstance(ranges, list):
            continue
        parsed = []
        for raw in ranges:
            if not isinstance(raw, str) or "-" not in raw:
                continue
            start, end = raw.split("-", 1)
            if TIME_RE.fullmatch(start) is None or TIME_RE.fullmatch(end) is None:
                continue
            start_m = minutes(start)
            end_m = minutes(end)
            if end_m <= start_m:
                errors.append(f"{display}: {label} {day} range {raw} is empty or reversed")
            if isinstance(grid, int) and (start_m % grid != 0 or end_m % grid != 0):
                errors.append(f"{display}: {label} {day} range {raw} is off the {grid}-minute grid")
            parsed.append((start_m, end_m, raw))
        parsed.sort()
        for prev, nxt in zip(parsed, parsed[1:]):
            if nxt[0] < prev[1]:
                errors.append(f"{display}: {label} {day} ranges {prev[2]} and {nxt[2]} overlap")
    for raw in hours.get("closed_dates") or []:
        if isinstance(raw, str) and not valid_date(raw):
            errors.append(f"{display}: {label} closed date {raw} is not a real date")
    return errors


def minutes(value: str) -> int:
    hour, minute = value.split(":")
    return int(hour) * 60 + int(minute)


def valid_date(value: str) -> bool:
    if DATE_RE.fullmatch(value) is None:
        return False
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        return False
    return True


def units_needed(offering: object, party_size: object) -> int:
    """Units one booking occupies: one for the whole party, or party_size × units_per_guest."""
    if not isinstance(offering, dict):
        return 1
    per_guest = offering.get("units_per_guest")
    if isinstance(per_guest, int) and isinstance(party_size, int) and party_size > 0:
        return per_guest * party_size
    return 1


def option_ids(offering: object) -> set[str]:
    if not isinstance(offering, dict) or not isinstance(offering.get("resource_options"), list):
        return set()
    return {item.get("id") for item in offering["resource_options"] if isinstance(item, dict)}


def check_option_ids(rel: str, ids: object, offering: object, party_size: object, label: str) -> list[str]:
    if not isinstance(ids, list) or not ids or not isinstance(offering, dict):
        return []
    errors = []
    known = option_ids(offering)
    if not known:
        return [f"{rel}: {label} names a resource option, but offering {offering.get('id')} has no resource_options"]
    for item in ids:
        if item not in known:
            errors.append(f"{rel}: {label} {item} is not a resource option of offering {offering.get('id')}")
    if len(ids) != len(set(ids)):
        errors.append(f"{rel}: {label} repeats an option")
    need = units_needed(offering, party_size)
    if len(ids) > need:
        errors.append(f"{rel}: {label} names {len(ids)} options but the booking uses {need} unit(s)")
    return errors


def check_offerings(display: str, inventory: dict, customers: list, locales: set[str], owner_language: object = None) -> list[str]:
    errors = []
    offerings = inventory.get("offerings")
    if not isinstance(offerings, list):
        return errors
    seen = set()
    resources: dict[str, int] = {}
    option_names: dict[tuple[str, str], object] = {}
    name_locales = list(customers)
    if isinstance(owner_language, str) and owner_language not in name_locales:
        name_locales.append(owner_language)
    for index, offering in enumerate(offerings):
        if not isinstance(offering, dict):
            continue
        offering_id = offering.get("id")
        path = f"{display}/inventory.yaml offerings[{index}]"
        if offering_id in seen:
            errors.append(f"{path}: duplicate id {offering_id}")
        seen.add(offering_id)
        names = offering.get("name")
        errors.extend(check_locale_map(names, customers, locales, f"{path}.name"))
        required = offering.get("required_customer_fields") or []
        optional = offering.get("optional_customer_fields") or []
        if isinstance(required, list) and isinstance(optional, list):
            missing = [field for field in REQUIRED_BOOKING_FIELDS if field not in required]
            if missing:
                errors.append(f"{path}: required_customer_fields missing {missing}")
            if "special_requests" not in required and "special_requests" not in optional:
                errors.append(f"{path}: special_requests must be required or optional")
            overlap = sorted(set(required) & set(optional))
            if overlap:
                errors.append(f"{path}: fields in both required and optional: {overlap}")
        low = offering.get("party_size_min")
        high = offering.get("party_size_max")
        if isinstance(low, int) and isinstance(high, int) and high < low:
            errors.append(f"{path}: party_size_max is below party_size_min")
        resource = offering.get("resource_id")
        units = offering.get("units_available")
        if isinstance(resource, str) and isinstance(units, int):
            if resource in resources and resources[resource] != units:
                errors.append(f"{path}: resource {resource} must use the same units_available everywhere")
            resources[resource] = units
        per_guest = offering.get("units_per_guest")
        if isinstance(per_guest, int) and isinstance(high, int) and isinstance(units, int) and high * per_guest > units:
            errors.append(
                f"{path}: party_size_max {high} × units_per_guest {per_guest} needs more than units_available {units}; "
                "lower party_size_max so the largest party can be booked"
            )
        options = offering.get("resource_options")
        if isinstance(options, list):
            ids = [item.get("id") for item in options if isinstance(item, dict)]
            if len(ids) != len(set(ids)):
                errors.append(f"{path}: resource_options ids must be unique")
            if isinstance(units, int) and len(options) > units:
                errors.append(f"{path}: {len(options)} resource_options but only {units} units_available")
            for option_index, option in enumerate(options):
                if not isinstance(option, dict):
                    continue
                option_path = f"{path}.resource_options[{option_index}]"
                errors.extend(check_locale_map(option.get("name"), name_locales, locales, f"{option_path}.name"))
                key = (str(resource), str(option.get("id")))
                if key in option_names and option_names[key] != option.get("name"):
                    errors.append(f"{option_path}: option {option.get('id')} on resource {resource} has different names in two offerings")
                option_names.setdefault(key, option.get("name"))
    source_ids = set()
    for source in inventory.get("sources") or []:
        if isinstance(source, dict):
            source_ids.add(source.get("id"))
    enabled_ids = set()
    for source in inventory.get("sources") or []:
        if isinstance(source, dict) and source.get("enabled") is True:
            enabled_ids.add(source.get("id"))
    for offering in offerings:
        if not isinstance(offering, dict):
            continue
        if offering.get("source_id") not in source_ids:
            errors.append(f"{display}: offering {offering.get('id')} points at unknown source")
        elif offering.get("source_id") not in enabled_ids:
            errors.append(f"{display}: offering {offering.get('id')} points at a disabled source")
    return errors


def check_locale_map(value: object, required_locales: list, catalog: set[str], path: str) -> list[str]:
    errors = []
    if not isinstance(value, dict):
        return errors
    for key in value:
        if not isinstance(key, str) or LOCALE_RE.fullmatch(key) is None:
            errors.append(f"{path}: bad locale key {key!r}")
        elif key not in catalog:
            errors.append(f"{path}: locale {key} has no catalog; add it before using it")
    for locale in required_locales:
        if locale not in value or not isinstance(value.get(locale), str) or value.get(locale).strip() == "":
            errors.append(f"{path}: missing text for {locale}")
    return errors


def check_sources(display: str, inventory: dict) -> list[str]:
    errors = []
    sources = inventory.get("sources")
    if not isinstance(sources, list):
        return errors
    seen = set()
    enabled = 0
    for index, source in enumerate(sources):
        if not isinstance(source, dict):
            continue
        path = f"{display}/inventory.yaml sources[{index}]"
        source_id = source.get("id")
        if source_id in seen:
            errors.append(f"{path}: duplicate id")
        seen.add(source_id)
        if source.get("enabled") is True:
            enabled += 1
        playbook = source.get("playbook")
        if isinstance(playbook, str):
            playbook_root = (ROOT / "docs" / "playbooks").resolve()
            playbook_path = (ROOT / playbook).resolve()
            try:
                playbook_path.relative_to(playbook_root)
            except ValueError:
                errors.append(f"{path}.playbook: must stay under docs/playbooks")
            else:
                if not playbook_path.is_file():
                    errors.append(f"{path}.playbook: file does not exist: {playbook}")
        check = source.get("check") if isinstance(source.get("check"), dict) else {}
        book = source.get("book") if isinstance(source.get("book"), dict) else {}
        errors.extend(check_method_block(path, "check", check, source_side=True))
        errors.extend(check_method_block(path, "book", book, source_side=False))
    if enabled < 1:
        errors.append(f"{display}: at least one inventory source must be enabled")
    return errors


def check_method_block(path: str, label: str, block: dict, source_side: bool) -> list[str]:
    errors = []
    method = block.get("method")
    url = block.get("url")
    hints = block.get("hints")
    if method in {"computer_use", "api"}:
        if not isinstance(url, str) or not url.startswith(("https://", "http://")):
            errors.append(f"{path}.{label}: {method} requires an http(s) url")
    elif url not in (None, ""):
        if method == "handoff" and isinstance(url, str) and url.startswith(("https://", "http://")):
            pass
        elif method == "handoff":
            errors.append(f"{path}.{label}: handoff url must be http(s) when set")
        else:
            errors.append(f"{path}.{label}: url is only for computer_use, api, or handoff")
    if method == "computer_use":
        if not isinstance(hints, list) or len(hints) < 1:
            errors.append(f"{path}.{label}: computer_use requires at least one hint")
    if method == "api" and block.get("auth") not in {"connector", "none"}:
        errors.append(f"{path}.{label}: api auth must be connector or none")
    if method != "api" and "auth" in block:
        errors.append(f"{path}.{label}: auth is only valid for api")
    if method == "google_calendar":
        calendar_id = block.get("calendar_id")
        if not isinstance(calendar_id, str) or len(calendar_id) < 3:
            errors.append(f"{path}.{label}: google_calendar requires calendar_id")
    elif "calendar_id" in block:
        errors.append(f"{path}.{label}: calendar_id is only valid for google_calendar")
    if not source_side and method == "google_calendar":
        if block.get("include_contact_in_event") not in {False, None}:
            errors.append(f"{path}.book: include_contact_in_event must stay false in phase 1")
        if "event_visibility" in block and block.get("event_visibility") not in {"private", "default"}:
            errors.append(f"{path}.book: bad event_visibility")
    if not source_side and method != "google_calendar":
        for key in ("event_visibility", "include_contact_in_event"):
            if key in block:
                errors.append(f"{path}.book: {key} is only valid for google_calendar")
    if source_side and method == "owner" and not hints:
        errors.append(f"{path}.check: owner method requires a hint that says not to invent availability")
    return errors


def check_faq(display: str, faq: dict, customers: list, locales: set[str]) -> list[str]:
    errors = []
    if faq.get("unknown_policy") != "escalate":
        errors.append(f"{display}: faq.unknown_policy must be escalate")
    items = faq.get("items")
    found = set()
    if isinstance(items, list):
        for index, item in enumerate(items):
            if not isinstance(item, dict):
                continue
            item_id = item.get("id")
            if item_id in found:
                errors.append(f"{display}/faq.yaml items[{index}]: duplicate id")
            found.add(item_id)
            errors.extend(check_locale_map(item.get("answer"), customers, locales, f"{display}/faq.yaml items[{index}].answer"))
    for item_id in REQUIRED_FAQ_IDS:
        if item_id not in found:
            errors.append(f"{display}: faq is missing required id {item_id}")
    return errors


def check_handoff(display: str, handoff: dict, needed_locales: list, catalog: set[str]) -> list[str]:
    errors = []
    hours = handoff.get("hours") if isinstance(handoff.get("hours"), dict) else {}
    errors.extend(
        check_locale_map(
            hours.get("outside_hours_expectation"),
            needed_locales,
            catalog,
            f"{display}/handoff.yaml outside_hours_expectation",
        )
    )
    commands = handoff.get("owner_commands")
    if isinstance(commands, dict):
        for name, token in OWNER_COMMAND_TOKENS.items():
            values = commands.get(name)
            if isinstance(values, list) and token not in values:
                errors.append(f"{display}: owner command {name} must include {token}")
    channels = handoff.get("channels")
    if isinstance(channels, list):
        if not any(isinstance(item, dict) and item.get("type") == "grok_chat" for item in channels):
            errors.append(f"{display}: handoff.yaml needs a grok_chat channel; owner notifications always go to the owner chat")
        for index, channel in enumerate(channels):
            if not isinstance(channel, dict):
                continue
            target = channel.get("target")
            kind = channel.get("type")
            path = f"{display}/handoff.yaml channels[{index}]"
            if kind == "email" and (not isinstance(target, str) or re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", target) is None):
                errors.append(f"{path}: email target is not an email address")
            if kind == "phone" and (not isinstance(target, str) or re.fullmatch(r"\+[0-9][0-9 .()-]{6,20}", target) is None):
                errors.append(f"{path}: phone target must be an international number, quoted")
    return errors


def validate_data(display, workspace, data_dir, business, inventory, catalog) -> list[str]:
    errors = []
    data_rel = str(business.get("data_dir", ""))
    if not isinstance(data_rel, str) or not data_rel or data_rel.startswith("/") or ".." in Path(data_rel).parts:
        errors.append(f"{display}: data_dir must be a relative path inside the workspace")
        return errors
    fixture = business.get("fixture")
    bookings = load_named_yaml(data_dir / "bookings", display, errors)
    conversations = load_named_yaml(data_dir / "conversations", display, errors)
    checks = load_named_yaml(data_dir / "checks", display, errors)
    if fixture == "template" and (bookings or conversations or checks or (data_dir / "telegram-sync.yaml").is_file()):
        errors.append(f"{display}: the blank template must not contain sample bookings or conversations")
    if fixture == "example":
        if not bookings or not conversations or not checks:
            errors.append(f"{display}: example must include a sample booking, conversation, and availability check")
        for folder in ("routines.yaml", "audit.jsonl", "setup-status.yaml", "telegram-sync.yaml"):
            if not (data_dir / folder).is_file():
                errors.append(f"{display}: example missing data/{folder}")
    booking_schema = load_schema("booking.schema.json")
    conversation_schema = load_schema("conversation.schema.json")
    check_schema = load_schema("availability-check.schema.json")
    offerings = {item.get("id"): item for item in inventory.get("offerings") or [] if isinstance(item, dict)}
    sources = {item.get("id"): item for item in inventory.get("sources") or [] if isinstance(item, dict)}
    for path, booking in bookings.items():
        rel = f"{display}/{path.relative_to(workspace)}"
        errors.extend(validate_instance(booking, booking_schema, rel))
        errors.extend(find_forbidden(booking, rel))
        errors.extend(check_booking(rel, path, booking, business, inventory, offerings, sources))
    recorded_updates = set()
    for path, conversation in conversations.items():
        rel = f"{display}/{path.relative_to(workspace)}"
        errors.extend(validate_instance(conversation, conversation_schema, rel))
        errors.extend(find_forbidden(conversation, rel))
        errors.extend(check_conversation(rel, path, conversation, business, bookings, catalog))
        for item in conversation.get("history") or []:
            update_id = item.get("update_id") if isinstance(item, dict) else None
            if type(update_id) is int:
                if update_id in recorded_updates:
                    errors.append(f"{rel}: update_id {update_id} is stored twice across Telegram history")
                recorded_updates.add(update_id)
    for path, check in checks.items():
        rel = f"{display}/{path.relative_to(workspace)}"
        errors.extend(validate_instance(check, check_schema, rel))
        errors.extend(find_forbidden(check, rel))
        errors.extend(check_availability_file(rel, path, check, offerings, sources, business, fixture))
    routines_path = data_dir / "routines.yaml"
    routines = None
    if routines_path.is_file():
        try:
            routines = load_yaml(str(routines_path))
        except YamlError as exc:
            errors.append(str(exc))
        else:
            rel = f"{display}/data/routines.yaml"
            errors.extend(validate_instance(routines, load_schema("routines.schema.json"), rel))
            errors.extend(find_forbidden(routines, rel))
            errors.extend(check_routines(rel, routines, bookings, business, fixture))
    sync_path = data_dir / "telegram-sync.yaml"
    sync = None
    if sync_path.is_file():
        try:
            sync = load_yaml(str(sync_path))
        except YamlError as exc:
            errors.append(str(exc))
        else:
            rel = f"{display}/data/telegram-sync.yaml"
            schema_errors = validate_instance(sync, load_schema("telegram-sync.schema.json"), rel)
            errors.extend(schema_errors)
            errors.extend(find_forbidden(sync, rel))
            if not schema_errors:
                errors.extend(check_telegram_sync(rel, sync, business, conversations, fixture))
    if business.get("mode") == "live":
        if not sync_path.is_file():
            errors.append(f"{display}: mode live requires data/telegram-sync.yaml")
        items = routines.get("items", []) if isinstance(routines, dict) else []
        for kind in ("telegram_poll", "no_show_sweep"):
            scheduled = [item for item in items or [] if isinstance(item, dict)
                         and item.get("kind") == kind and item.get("status") == "scheduled"]
            if len(scheduled) != 1 or not str(scheduled[0].get("grok_routine_ref") or "").strip():
                errors.append(f"{display}: mode live requires exactly one scheduled {kind} routine with a grok_routine_ref")
    journal_path = data_dir / "telegram-journal.json"
    if journal_path.is_file():
        try:
            journal = load_json(journal_path)
            rel = f"{display}/data/telegram-journal.json"
            schema_errors = validate_instance(journal, load_schema("telegram-journal.schema.json"), rel)
            errors.extend(schema_errors)
            errors.extend(find_forbidden(journal, rel))
            if not schema_errors:
                errors.extend(check_telegram_journal(rel, journal, sync, business, recorded_updates))
        except (OSError, ValueError) as exc:
            errors.append(f"{display}: invalid Telegram journal ({exc})")
    elif business.get("mode") == "live" or fixture in {"template", "example"}:
        errors.append(f"{display}: missing data/telegram-journal.json")
    routine_ids = set()
    if isinstance(routines, dict) and isinstance(routines.get("items"), list):
        routine_ids = {item.get("id") for item in routines["items"] if isinstance(item, dict)}
    for path, booking in bookings.items():
        for item in booking.get("reminders") or []:
            if isinstance(item, dict) and item.get("routine_id") and item["routine_id"] not in routine_ids:
                errors.append(
                    f"{display}/{path.relative_to(workspace)}: reminder {item.get('id')} points at routine "
                    f"{item['routine_id']}, which is not in data/routines.yaml"
                )
    status_path = data_dir / "setup-status.yaml"
    if status_path.is_file():
        try:
            status = load_yaml(str(status_path))
        except YamlError as exc:
            errors.append(str(exc))
        else:
            rel = f"{display}/data/setup-status.yaml"
            errors.extend(validate_instance(status, load_schema("setup-status.schema.json"), rel))
            errors.extend(check_setup_status(rel, status, business))
    elif business.get("mode") == "live":
        errors.append(f"{display}: mode live requires data/setup-status.yaml")
    audit_path = data_dir / "audit.jsonl"
    if audit_path.is_file():
        errors.extend(check_audit(f"{display}/data/audit.jsonl", audit_path, bookings, conversations, fixture))
    errors.extend(check_overlaps(display, bookings, offerings))
    return errors


def load_named_yaml(directory: Path, display: str, errors: list[str]) -> dict[Path, dict]:
    found: dict[Path, dict] = {}
    if not directory.exists():
        return found
    for path in sorted(directory.glob("*.yaml")):
        try:
            document = load_yaml(str(path))
        except YamlError as exc:
            errors.append(f"{display}: {exc}")
            continue
        if isinstance(document, dict):
            found[path] = document
        else:
            errors.append(f"{display}: {path.name} must be a mapping")
    return found


def check_booking(rel, path, booking, business, inventory, offerings, sources) -> list[str]:
    if not isinstance(booking, dict):
        return []
    errors = []
    if path.stem != booking.get("id"):
        errors.append(f"{rel}: id must match the filename")
    if not re.fullmatch(r"BK-[0-9]{4}-[0-9]{4}", path.stem):
        errors.append(f"{rel}: filename must look like BK-YYYY-NNNN.yaml")
    offering = offerings.get(booking.get("offering_id"))
    if offering is None:
        errors.append(f"{rel}: unknown offering_id")
    if booking.get("source_id") not in sources:
        errors.append(f"{rel}: unknown source_id")
    slot = booking.get("slot") if isinstance(booking.get("slot"), dict) else {}
    if slot.get("timezone") != business.get("timezone"):
        errors.append(f"{rel}: slot timezone must match the business")
    if isinstance(offering, dict) and valid_date(str(slot.get("date"))) and TIME_RE.fullmatch(str(slot.get("start") or "")):
        expected_end = add_minutes(slot["start"], offering["duration_minutes"])
        if expected_end is None:
            errors.append(f"{rel}: slot crosses midnight; phase 1 keeps a visit inside one local day")
        elif slot.get("end") != expected_end:
            errors.append(f"{rel}: slot.end must be start plus duration_minutes ({expected_end})")
        if not slot_fits(slot, offering, inventory.get("hours") or {}):
            errors.append(f"{rel}: slot does not fit the configured open hours")
        party = booking.get("party_size")
        if isinstance(party, int) and not (offering["party_size_min"] <= party <= offering["party_size_max"]):
            errors.append(f"{rel}: party_size is outside the offering range")
    errors.extend(check_option_ids(rel, booking.get("resource_option_ids"), offering, booking.get("party_size"), "resource_option_ids"))
    approval_required = (business.get("safety") or {}).get("require_owner_approval_before_external_booking")
    approval = booking.get("owner_approval") if isinstance(booking.get("owner_approval"), dict) else {}
    if approval_required is True and approval.get("required") is not True:
        errors.append(f"{rel}: owner approval is required by business safety settings")
    source = sources.get(booking.get("source_id"))
    book_method = ((source or {}).get("book") or {}).get("method") if isinstance(source, dict) else None
    if book_method == "handoff" and approval.get("required") is not True:
        errors.append(f"{rel}: a handoff source always needs owner approval")
    status = booking.get("status")
    if status == "confirmed" and approval.get("required") is True and approval.get("status") != "approved":
        errors.append(f"{rel}: a confirmed booking needs owner_approval.status approved")
    if status == "pending_owner" and approval.get("status") != "pending":
        errors.append(f"{rel}: pending_owner bookings need owner_approval.status pending")
    if approval.get("status") == "rejected" and status != "failed":
        errors.append(f"{rel}: an owner rejection leaves the booking failed")
    if status == "no_show" and (booking.get("arrival") or {}).get("status") != "no_show":
        errors.append(f"{rel}: no_show status requires arrival.status no_show")
    if status == "completed" and (booking.get("arrival") or {}).get("status") != "arrived":
        errors.append(f"{rel}: completed status requires arrival.status arrived")
    external = booking.get("external_reservation") if isinstance(booking.get("external_reservation"), dict) else {}
    if status == "cancelled" and book_method == "handoff" and external.get("release_status") == "not_needed":
        errors.append(f"{rel}: a cancelled handoff booking needs the owner to release it (release_status pending_owner or released)")
    reminders = booking.get("reminders") or []
    if status in {"held_local", "pending_owner", "failed", "expired"} and reminders:
        errors.append(f"{rel}: reminders start only after the booking is confirmed")
    for index, item in enumerate(reminders):
        if isinstance(item, dict) and item.get("status") != "skipped" and not item.get("routine_id"):
            errors.append(f"{rel}: reminders[{index}] needs a routine_id unless it is skipped")
    if status == "confirmed":
        offsets = (business.get("reminders") or {}).get("offsets_before") or []
        found = [item.get("offset_before") for item in reminders if isinstance(item, dict)]
        if found != offsets and sorted(found) != sorted(offsets):
            errors.append(f"{rel}: confirmed booking reminders must cover {offsets}")
    if business.get("fixture") == "example" and booking.get("fictional_sample") is not True:
        errors.append(f"{rel}: example records must set fictional_sample true")
    if business.get("fixture") == "owner" and booking.get("fictional_sample") is True:
        errors.append(f"{rel}: an owner workspace cannot keep fictional_sample records")
    contact = booking.get("contact")
    if isinstance(contact, str) and CARD_RE.search(contact):
        errors.append(f"{rel}: contact looks like a card number")
    return errors


def add_minutes(start: str, duration: int) -> str | None:
    total = minutes(start) + duration
    if total >= 24 * 60:
        return None
    return f"{total // 60:02d}:{total % 60:02d}"


def slot_fits(slot: dict, offering: dict, hours: dict) -> bool:
    if not valid_date(slot.get("date", "")):
        return False
    day = WEEKDAYS[datetime.strptime(slot["date"], "%Y-%m-%d").weekday()]
    ranges = (hours.get("weekly") or {}).get(day) or []
    if slot["date"] in (hours.get("closed_dates") or []):
        return False
    start_m = minutes(slot["start"])
    end_m = minutes(slot["end"])
    grid = hours.get("slot_grid_minutes", 30)
    if isinstance(grid, int) and start_m % grid != 0:
        return False
    for raw in ranges:
        if not isinstance(raw, str) or "-" not in raw:
            continue
        open_at, close_at = raw.split("-", 1)
        if minutes(open_at) <= start_m and end_m <= minutes(close_at):
            return True
    return False


def check_conversation(rel, path, conversation, business, bookings, catalog) -> list[str]:
    if not isinstance(conversation, dict):
        return []
    errors = []
    customer = conversation.get("customer") if isinstance(conversation.get("customer"), dict) else {}
    chat_id = conversation.get("telegram_chat_id")
    user_id = customer.get("telegram_user_id")
    if path.stem != f"tg_{chat_id}":
        errors.append(f"{rel}: filename must be tg_<telegram_chat_id>.yaml")
    if conversation.get("conversation_id") != f"tg:{chat_id}":
        errors.append(f"{rel}: conversation_id must be tg:<telegram_chat_id>")
    if user_id != chat_id:
        errors.append(f"{rel}: only private chats are handled, so telegram_chat_id must equal customer.telegram_user_id")
    owner_id = telegram_block(business).get("owner_user_id")
    if owner_id and user_id == owner_id:
        errors.append(f"{rel}: the owner's Telegram account is never a customer conversation")
    if user_id and user_id == telegram_block(business).get("bot_id"):
        errors.append(f"{rel}: the bot itself is never a customer")
    languages = (business.get("languages") or {}).get("customers") or []
    preferred = conversation.get("preferred_language")
    if preferred not in languages and preferred not in ("", None):
        errors.append(f"{rel}: preferred_language {preferred} is not an enabled customer language")
    detected = conversation.get("detected_language")
    if detected not in ("", None) and (not isinstance(detected, str) or LOCALE_RE.fullmatch(detected) is None):
        errors.append(f"{rel}: detected_language must be a locale code such as en, ja, zh-TW, or ko")
    state = conversation.get("state")
    paused = conversation.get("ai_paused")
    if state == "human_paused" and paused is not True:
        errors.append(f"{rel}: human_paused requires ai_paused true")
    if state != "human_paused" and paused is True:
        errors.append(f"{rel}: ai_paused is only for human_paused")
    if paused is True and not str(conversation.get("paused_reason") or "").strip():
        errors.append(f"{rel}: paused_reason is required while AI is paused")
    history = conversation.get("history") if isinstance(conversation.get("history"), list) else []
    has_assistant = any(isinstance(item, dict) and item.get("role") == "assistant" for item in history)
    if has_assistant and conversation.get("disclosure_sent") is not True:
        errors.append(f"{rel}: disclosure_sent must be true once an assistant message exists")
    if business.get("mode") != "live" and state not in ("new", "human_paused", "closed") and not has_assistant:
        errors.append(f"{rel}: state {state} needs an assistant message in a rehearsal transcript")
    seen = set()
    event_ids = set()
    telegram_message_ids = set()
    previous = None
    assistant_seen = False
    history_outbound: dict[str, int] = {}
    assistant_without_outbound = []
    for index, item in enumerate(history):
        if not isinstance(item, dict):
            continue
        if item.get("id") in seen:
            errors.append(f"{rel}: duplicate history id {item.get('id')}")
        seen.add(item.get("id"))
        when = item.get("at")
        if isinstance(when, str) and valid_timestamp(when):
            current = datetime.fromisoformat(when)
            if previous is not None and current < previous:
                errors.append(f"{rel}: history is out of time order at {item.get('id')}")
            previous = current
        update_id = item.get("update_id")
        message_id = item.get("telegram_message_id")
        if business.get("mode") == "live" and item.get("role") == "customer":
            if type(update_id) is not int or type(message_id) is not int:
                errors.append(f"{rel}: live inbound Telegram history needs update_id and telegram_message_id ({item.get('id')})")
        if type(message_id) is int:
            if message_id in telegram_message_ids:
                errors.append(f"{rel}: duplicate telegram_message_id {message_id} in the same chat")
            telegram_message_ids.add(message_id)
        if type(update_id) is int:
            if item.get("role") != "customer":
                errors.append(f"{rel}: only customer messages carry an update_id ({item.get('id')})")
            if update_id in event_ids:
                errors.append(f"{rel}: update_id {update_id} is stored twice; a Telegram update is handled once")
            event_ids.add(update_id)
        outbound = item.get("outbound_id")
        if outbound is not None:
            history_outbound[outbound] = history_outbound.get(outbound, 0) + 1
            if item.get("role") not in ("assistant", "owner"):
                errors.append(f"{rel}: only assistant and owner messages carry an outbound_id ({item.get('id')})")
        if item.get("role") == "assistant":
            errors.extend(check_customer_text(rel, item.get("id"), item.get("text"), conversation, business, catalog))
            if outbound is None:
                assistant_without_outbound.append(item.get("id"))
            if not assistant_seen:
                assistant_seen = True
                errors.extend(check_first_disclosure(rel, item.get("text"), conversation, business, catalog))
    if conversation.get("disclosure_sent") is True and not assistant_seen:
        errors.append(f"{rel}: disclosure_sent true requires an assistant message in history")
    last_inbound = conversation.get("last_inbound_message_id")
    inbound_ids = [item.get("id") for item in history if isinstance(item, dict) and item.get("role") == "customer"]
    if last_inbound not in inbound_ids:
        errors.append(f"{rel}: last_inbound_message_id must be a customer message id")
    active = conversation.get("active_booking_id")
    if active not in ("", None):
        known = {document.get("id") for document in bookings.values() if isinstance(document, dict)}
        if active not in known:
            errors.append(f"{rel}: active_booking_id does not match a booking file")
    for item in conversation.get("outbox") or []:
        if isinstance(item, dict) and isinstance(item.get("text"), str) and item.get("kind") != "owner_message":
            errors.extend(check_customer_text(rel, item.get("id"), item["text"], conversation, business, catalog))
    errors.extend(check_outbox(rel, conversation, set(inbound_ids), history_outbound, assistant_without_outbound, business))
    errors.extend(check_conversation_flags(rel, conversation, business, bookings))
    if business.get("fixture") == "example" and conversation.get("fictional_sample") is not True:
        errors.append(f"{rel}: example conversation must set fictional_sample true")
    return errors


def check_customer_text(rel: str, item_id: object, text: object, conversation: dict, business: dict, catalog: dict) -> list[str]:
    """Customer-facing text shows localized labels and statuses, never internal enums."""
    if not isinstance(text, str):
        return []
    errors = []
    for token in internal_tokens_in(text):
        errors.append(f"{rel}: message {item_id} shows the internal value {token} to the customer; use its status_ text")
    locale = reply_language(conversation, business)
    bodies = catalog.get("bodies") or {}
    if locale != "en" and isinstance(bodies.get(locale), dict):
        foreign = summary_labels(bodies.get("en")) - summary_labels(bodies[locale])
        for line in text.splitlines():
            stripped = line.strip()
            for label in sorted(foreign):
                if stripped.startswith(label):
                    errors.append(f"{rel}: message {item_id} uses the English label {label!r} in a {locale} reply; use summary_ lines from {locale}")
    return errors


def check_outbox(rel, conversation, customer_ids, history_outbound, assistant_without_outbound, business) -> list[str]:
    outbox = conversation.get("outbox")
    if not isinstance(outbox, list):
        if history_outbound:
            return [f"{rel}: history refers to outbound ids but the conversation has no outbox"]
        return []
    errors = []
    ids: dict[str, str] = {}
    parts_seen = set()
    open_turns = set()
    answered: dict[str, set[str]] = {}
    live = business.get("mode") == "live"
    history_by_outbound = {
        entry["outbound_id"]: entry for entry in conversation.get("history") or []
        if isinstance(entry, dict) and isinstance(entry.get("outbound_id"), str)
    }
    history_by_id = {entry["id"]: entry for entry in conversation.get("history") or []
                     if isinstance(entry, dict) and isinstance(entry.get("id"), str)}
    ack_episodes = set()
    for index, item in enumerate(outbox):
        if not isinstance(item, dict):
            continue
        outbound = item.get("id")
        turn = item.get("turn")
        status = item.get("status")
        if outbound in ids:
            errors.append(f"{rel}: duplicate outbox id {outbound}")
        ids[outbound] = status
        if (turn, item.get("part")) in parts_seen:
            errors.append(f"{rel}: outbox turn {turn} has part {item.get('part')} twice")
        parts_seen.add((turn, item.get("part")))
        if isinstance(item.get("part"), int) and isinstance(item.get("parts"), int) and item["part"] > item["parts"]:
            errors.append(f"{rel}: outbox {outbound} part is larger than parts")
        replies_to = item.get("in_reply_to") if isinstance(item.get("in_reply_to"), list) else []
        if item.get("kind") == "reply" and not replies_to:
            errors.append(f"{rel}: outbox {outbound} must say which customer messages it answers")
        for message_id in replies_to:
            if message_id not in customer_ids:
                errors.append(f"{rel}: outbox {outbound} answers {message_id}, which is not a customer message")
        if status in OPEN_OUTBOX:
            open_turns.add(turn)
        if status == "sending" and not item.get("attempted_at"):
            errors.append(f"{rel}: sending outbox {outbound} needs attempted_at")
        if item.get("kind") == "opt_out_ack":
            episode = item.get("opt_out_at")
            if (not isinstance(episode, str) or episode in ack_episodes or len(replies_to) != 1
                    or history_by_id.get(replies_to[0], {}).get("command") != "stop"
                    or not item.get("templates") or "opt_out_ack" not in item["templates"]
                    or item.get("part") != 1 or item.get("parts") != 1):
                errors.append(f"{rel}: opt-out acknowledgement needs one STOP, one part and a unique opt_out_at")
            elif isinstance(episode, str):
                ack_episodes.add(episode)
        if status == "sent":
            if live and (type(item.get("telegram_message_id")) is not int
                         or item["telegram_message_id"] != history_by_outbound.get(outbound, {}).get("telegram_message_id")):
                errors.append(f"{rel}: sent outbox {outbound} needs a telegram_message_id matching history")
            if not item.get("sent_at"):
                errors.append(f"{rel}: sent outbox {outbound} needs sent_at")
            if history_outbound.get(outbound, 0) != 1:
                errors.append(f"{rel}: sent outbox {outbound} must appear exactly once in history")
            for message_id in replies_to:
                answered.setdefault(message_id, set()).add(turn)
        elif history_outbound.get(outbound):
            errors.append(f"{rel}: history shows outbox {outbound} as delivered but its status is {status}")
    if len(open_turns) > 1:
        errors.append(f"{rel}: only one outbox turn may be open at a time ({sorted(open_turns)})")
    for message_id, turns in sorted(answered.items()):
        if len(turns) > 1:
            errors.append(f"{rel}: customer message {message_id} was answered twice ({sorted(turns)})")
    for outbound in history_outbound:
        if outbound not in ids:
            errors.append(f"{rel}: history refers to unknown outbox id {outbound}")
    if outbox and assistant_without_outbound:
        errors.append(f"{rel}: assistant messages need an outbound_id once an outbox exists ({assistant_without_outbound})")
    return errors


def check_conversation_flags(rel, conversation, business, bookings) -> list[str]:
    errors = []
    opt_out = conversation.get("opt_out") if isinstance(conversation.get("opt_out"), dict) else {}
    opted_out = opt_out.get("opted_out") is True
    if opted_out and not opt_out.get("at"):
        errors.append(f"{rel}: opt_out.at is required while opted out")
    if opted_out:
        for item in conversation.get("outbox") or []:
            if (isinstance(item, dict) and item.get("status") in {"queued", "drafted", "sending"}
                    and (item.get("kind") != "opt_out_ack" or item.get("opt_out_at") != opt_out.get("at"))):
                errors.append(f"{rel}: outbox {item.get('id')} must be superseded after STOP")
    moderation = conversation.get("moderation") if isinstance(conversation.get("moderation"), dict) else {}
    if moderation.get("status") in {"abusive", "automated_sender", "spam_suspected"} and conversation.get("ai_paused") is not True:
        errors.append(f"{rel}: moderation {moderation.get('status')} requires the thread to be paused")
    delivery = conversation.get("delivery") if isinstance(conversation.get("delivery"), dict) else {}
    if delivery.get("status") in {"blocked", "undeliverable"}:
        for item in conversation.get("outbox") or []:
            if isinstance(item, dict) and item.get("status") in OPEN_OUTBOX:
                errors.append(f"{rel}: outbox {item.get('id')} is still open although the customer is {delivery.get('status')}")
    conversation_id = conversation.get("conversation_id")
    for booking in bookings.values():
        if not isinstance(booking, dict) or booking.get("conversation_id") != conversation_id:
            continue
        scheduled = [
            item for item in booking.get("reminders") or [] if isinstance(item, dict) and item.get("status") == "scheduled"
        ]
        if not scheduled:
            continue
        if opted_out:
            errors.append(f"{rel}: {booking.get('id')} still has scheduled reminders after the customer opted out")
        if conversation.get("reminder_consent") is not True:
            errors.append(f"{rel}: {booking.get('id')} has scheduled reminders but reminder_consent is not true")
    return errors


def reply_language(conversation: dict, business: dict) -> object:
    languages = business.get("languages") if isinstance(business.get("languages"), dict) else {}
    enabled = languages.get("customers") or []
    if conversation.get("preferred_language") in enabled:
        return conversation["preferred_language"]
    if conversation.get("detected_language") in enabled:
        return conversation["detected_language"]
    return languages.get("customer_default")


def check_first_disclosure(rel: str, text: object, conversation: dict, business: dict, catalog: dict) -> list[str]:
    if not isinstance(text, str):
        return []
    locale = reply_language(conversation, business)
    enabled = (business.get("languages") or {}).get("customers") or []
    candidates = [locale] + [item for item in enabled if item != locale]
    bodies = catalog.get("bodies", {})
    if not isinstance(bodies.get(locale), dict):
        return [f"{rel}: cannot check disclosure because locale {locale} has no catalog"]
    stripped = text.lstrip()
    for candidate in candidates:
        bucket = bodies.get(candidate) or {}
        disclosure = bucket.get("ai_disclosure")
        choice = bucket.get("ai_or_human")
        if not isinstance(disclosure, str) or not isinstance(choice, str):
            continue
        if not stripped.startswith(disclosure.strip()):
            continue
        if choice.strip() not in text or text.find(choice.strip()) < text.find(disclosure.strip()):
            return [f"{rel}: the first assistant message must include ai_or_human after the disclosure"]
        return []
    return [f"{rel}: the first assistant message must start with ai_disclosure"]


def check_availability_file(rel, path, check, offerings, sources, business, fixture) -> list[str]:
    if not isinstance(check, dict):
        return []
    errors = []
    if path.stem != check.get("id"):
        errors.append(f"{rel}: id must match the filename")
    if not re.fullmatch(r"CHK-[0-9]{8}-[0-9]{4}", path.stem):
        errors.append(f"{rel}: filename must look like CHK-YYYYMMDD-NNNN.yaml")
    offering = offerings.get(check.get("offering_id"))
    if offering is None:
        errors.append(f"{rel}: unknown offering")
    else:
        need = units_needed(offering, check.get("party_size"))
        if "units_needed" in check and check.get("units_needed") != need:
            errors.append(f"{rel}: units_needed must be {need} for this offering and party size")
        if need > 1 and "units_needed" not in check:
            errors.append(f"{rel}: a check for a party that uses {need} units must record units_needed")
        errors.extend(check_option_ids(rel, check.get("resource_option_ids"), offering, check.get("party_size"), "resource_option_ids"))
    source = sources.get(check.get("source_id"))
    if source is None:
        errors.append(f"{rel}: unknown source")
    elif isinstance(source, dict) and check.get("method") != (source.get("check") or {}).get("method"):
        errors.append(f"{rel}: method does not match the source check method")
    if check.get("slot", {}).get("timezone") != business.get("timezone"):
        errors.append(f"{rel}: check timezone must match the business")
    if fixture == "example":
        evidence = check.get("evidence", "")
        if not isinstance(evidence, str) or "fictional" not in evidence.lower():
            errors.append(f"{rel}: example evidence must say it is fictional")
    return errors


def check_routines(rel, routines, bookings, business, fixture) -> list[str]:
    if not isinstance(routines, dict):
        return []
    errors = []
    if fixture == "example" and routines.get("fictional_sample") is not True:
        errors.append(f"{rel}: example routine ledger must set fictional_sample true")
    items = routines.get("items") if isinstance(routines.get("items"), list) else []
    by_booking: dict[str, list[dict]] = {}
    seen = set()
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        if item.get("id") in seen:
            errors.append(f"{rel}: duplicate routine id {item.get('id')}")
        seen.add(item.get("id"))
        if item.get("timezone") != business.get("timezone"):
            errors.append(f"{rel}: routine {item.get('id')} timezone mismatch")
        run_at = item.get("run_at_local")
        if isinstance(run_at, str) and CIVIL_RE.fullmatch(run_at) and not valid_civil(run_at):
            errors.append(f"{rel}: routine {item.get('id')} run_at_local is not a real local time")
        kind = item.get("kind")
        if kind == "telegram_poll":
            errors.extend(check_poll_routine(rel, item, business))
            continue
        if item.get("repeat") == "interval" or "every_minutes" in item:
            errors.append(f"{rel}: routine {item.get('id')} uses an interval, which is only for telegram_poll")
        if kind == "no_show_sweep":
            if item.get("repeat") != "daily":
                errors.append(f"{rel}: no-show sweep must repeat daily")
            expected = (business.get("reminders") or {}).get("no_show_sweep_local_time")
            if isinstance(run_at, str) and isinstance(expected, str) and not run_at.endswith(f"T{expected}:00"):
                errors.append(f"{rel}: no-show sweep must run at {expected}")
            continue
        if kind != "reminder":
            continue
        booking = next((document for document in bookings.values() if document.get("id") == item.get("booking_id")), None)
        if booking is None:
            errors.append(f"{rel}: routine {item.get('id')} points at a missing booking")
            continue
        by_booking.setdefault(booking["id"], []).append(item)
        slot = booking.get("slot") or {}
        if item.get("offset_before") and valid_date(str(slot.get("date"))) and TIME_RE.fullmatch(str(slot.get("start") or "")):
            expected_run = subtract_offset(slot["date"], slot["start"], item["offset_before"])
            if expected_run is not None:
                errors.extend(check_reminder_time(rel, item, expected_run, business))
        reminder = next(
            (
                entry
                for entry in booking.get("reminders") or []
                if isinstance(entry, dict) and entry.get("routine_id") == item.get("id")
            ),
            None,
        )
        if reminder is None:
            errors.append(f"{rel}: booking has no reminder pointing at routine {item.get('id')}")
        else:
            allowed = REMINDER_STATUS_FOR_ROUTINE.get(item.get("status"), set())
            if reminder.get("status") not in allowed:
                errors.append(f"{rel}: reminder status does not match routine {item.get('id')}")
            if reminder.get("offset_before") != item.get("offset_before"):
                errors.append(f"{rel}: reminder offset does not match routine {item.get('id')}")
    return errors


def check_poll_routine(rel: str, item: dict, business: dict) -> list[str]:
    errors = []
    name = item.get("id")
    if item.get("repeat") != "interval":
        errors.append(f"{rel}: telegram_poll routine {name} must repeat on an interval")
    if "booking_id" in item or "offset_before" in item:
        errors.append(f"{rel}: telegram_poll routine {name} must not point at a booking")
    every = item.get("every_minutes")
    if not isinstance(every, int):
        errors.append(f"{rel}: telegram_poll routine {name} needs every_minutes")
        return errors
    poll = telegram_block(business).get("poll")
    if isinstance(poll, dict):
        if every != poll.get("interval_minutes"):
            errors.append(f"{rel}: telegram_poll routine {name} every_minutes must equal telegram.poll.interval_minutes")
    return errors


def check_reminder_time(rel: str, item: dict, expected_run: str, business: dict) -> list[str]:
    name = item.get("id")
    run_at = item.get("run_at_local")
    quiet = quiet_window(business)
    expected = datetime.strptime(expected_run, "%Y-%m-%dT%H:%M:%S")
    expected_quiet = quiet is not None and in_quiet(expected.hour * 60 + expected.minute, quiet)
    if item.get("shifted_for_quiet_hours") is not True:
        if run_at != expected_run:
            return [f"{rel}: routine {name} must run at {expected_run} for offset {item.get('offset_before')}"]
        if expected_quiet and item.get("status") == "scheduled":
            return [f"{rel}: routine {name} at {expected_run} falls inside telegram.quiet_hours; move it earlier and set shifted_for_quiet_hours"]
        return []
    if not expected_quiet:
        return [f"{rel}: routine {name} is marked shifted_for_quiet_hours but {expected_run} is not in quiet hours"]
    if not isinstance(run_at, str) or not valid_civil(run_at):
        return []
    actual = datetime.strptime(run_at, "%Y-%m-%dT%H:%M:%S")
    if not (expected - timedelta(hours=12) <= actual < expected):
        return [f"{rel}: routine {name} shifted for quiet hours must run within 12 hours before {expected_run}"]
    if in_quiet(actual.hour * 60 + actual.minute, quiet):
        return [f"{rel}: routine {name} was shifted but still runs inside telegram.quiet_hours"]
    return []


def check_telegram_sync(rel: str, sync: object, business: dict, conversations: dict, fixture: object) -> list[str]:
    if not isinstance(sync, dict):
        return []
    errors = []
    if sync.get("status") == "rate_limited" and not sync.get("backoff_until"):
        errors.append(f"{rel}: status rate_limited needs backoff_until from retry_after")
    lock = sync.get("lock") if isinstance(sync.get("lock"), dict) else {}
    lease_values = [lock.get(key) for key in ("holder", "acquired_at", "expires_at")]
    if any(lease_values) and not all(lease_values):
        errors.append(f"{rel}: a lease needs holder, acquired_at and expires_at together")
    if not any(lease_values) and (lock.get("send_count") or sync.get("poll_caught_up")):
        errors.append(f"{rel}: send_count and poll_caught_up require a lease")
    for key in ("acquired_at", "expires_at"):
        value = lock.get(key)
        if value and (not isinstance(value, str) or not valid_timestamp(value)):
            errors.append(f"{rel}: lock.{key} must be a real timestamp")
    acquired, expires = lock.get("acquired_at"), lock.get("expires_at")
    if all(isinstance(value, str) and value and valid_timestamp(value) for value in (acquired, expires)):
        if datetime.fromisoformat(expires) <= datetime.fromisoformat(acquired):
            errors.append(f"{rel}: lock.expires_at must be after acquired_at")
    cutoff = sync.get("activation_cutoff_at")
    if ((cutoff or business.get("mode") == "live")
            and (not isinstance(cutoff, str) or not valid_timestamp(cutoff))):
        errors.append(f"{rel}: a live workspace needs a real activation_cutoff_at")
    approval = (business.get("go_live") or {}).get("at")
    if all(isinstance(value, str) and valid_timestamp(value) for value in (cutoff, approval)):
        if datetime.fromisoformat(cutoff) < datetime.fromisoformat(approval):
            errors.append(f"{rel}: activation cutoff is before the owner's go-live approval")
    if sync.get("status") in {"ok", "paused_by_owner"} and (
        (sync.get("status") == "paused_by_owner") != sync.get("owner_paused") or sync.get("backoff_until")
    ):
        errors.append(f"{rel}: healthy sync status must reflect owner_paused and have no backoff")
    for key in ("last_update_received_at", "backoff_until"):
        value = sync.get(key)
        if value and (not isinstance(value, str) or not valid_timestamp(value)):
            errors.append(f"{rel}: {key} must be a real timestamp")
    recent = [value for value in (sync.get("recent_update_ids") or []) if type(value) is int]
    if len(recent) != len(set(recent)):
        errors.append(f"{rel}: recent_update_ids has duplicates")
    last = sync.get("last_update_id")
    if type(last) is int and last > 0 and last != sync.get("activation_cutoff_update_id"):
        known = set(recent)
        for conversation in conversations.values():
            for item in conversation.get("history") or []:
                if isinstance(item, dict) and type(item.get("update_id")) is int:
                    known.add(item["update_id"])
        if last not in known:
            errors.append(f"{rel}: last_update_id must be an update that was recorded or ignored")
    limits = telegram_block(business).get("limits")
    sends = sync.get("sends") if isinstance(sync.get("sends"), dict) else {}
    if isinstance(limits, dict) and isinstance(sends.get("count_day"), int) and isinstance(limits.get("max_sends_per_day"), int):
        if sends["count_day"] > limits["max_sends_per_day"]:
            errors.append(f"{rel}: sends.count_day is over telegram.limits.max_sends_per_day")
    if isinstance(limits, dict) and type(limits.get("max_sends_per_run")) is int:
        if lock["send_count"] > limits["max_sends_per_run"]:
            errors.append(f"{rel}: lock.send_count is over telegram.limits.max_sends_per_run")
    if fixture == "example" and sync.get("fictional_sample") is not True:
        errors.append(f"{rel}: example telegram-sync must set fictional_sample true")
    return errors



def check_telegram_journal(rel: str, journal: dict, sync, business: dict, recorded_updates: set) -> list[str]:
    errors = []
    fixture = business.get("fixture")
    if fixture == "example" and journal.get("fictional_sample") is not True:
        errors.append(f"{rel}: example journal must set fictional_sample true")
    if fixture == "template" and (journal["pending"] or journal["handled"]):
        errors.append(f"{rel}: template journal must be empty")
    seen = set()
    pending_ids = []
    owner_id = telegram_block(business).get("owner_user_id")
    for item in journal["pending"]:
        update_id, kind = item["update_id"], item["kind"]
        if kind == "ignored":
            if set(item) != {"update_id", "kind", "reason"}:
                errors.append(f"{rel}: ignored update {update_id} must contain only its id and reason")
        else:
            required = {"chat_id", "telegram_message_id", "message_at", "text"}
            if not required <= item.keys() or not valid_timestamp(item.get("message_at", "")):
                errors.append(f"{rel}: pending update {update_id} needs its chat, message id, timestamp and text")
            if (kind == "owner") != (item.get("chat_id") == owner_id):
                errors.append(f"{rel}: pending update {update_id} has the wrong owner identity")
            if "reason" in item or (kind == "owner" and set(item) - required - {"update_id", "kind"}):
                errors.append(f"{rel}: pending update {update_id} has unsupported data for {kind}")
        seen.add(update_id)
        pending_ids.append(update_id)
    if pending_ids != sorted(seen):
        errors.append(f"{rel}: pending update ids must be unique and ordered")
    for item in journal["handled"]:
        update_id = item["update_id"]
        if update_id in seen:
            errors.append(f"{rel}: update {update_id} appears more than once in the journal")
        seen.add(update_id)
        if (item["kind"] == "owner") != ("command" in item):
            errors.append(f"{rel}: handled owner update {update_id} needs its command marker")
    if business.get("mode") == "live" and isinstance(sync, dict):
        handled_ids = [item["update_id"] for item in journal["handled"]]
        if not recorded_updates <= {item["update_id"] for item in journal["handled"] if item["kind"] == "customer"}:
            errors.append(f"{rel}: live inbound history requires its handled journal marker")
        if handled_ids:
            if sync.get("last_update_id") != handled_ids[-1] or sync.get("recent_update_ids") != handled_ids[-500:]:
                errors.append(f"{rel}: cursor and recent ids must match the handled journal")
        elif sync.get("last_update_id") != sync.get("activation_cutoff_update_id") or sync.get("recent_update_ids"):
            errors.append(f"{rel}: a new journal cursor must match the activation cutoff")
    return errors


def valid_civil(value: str) -> bool:
    try:
        datetime.strptime(value, "%Y-%m-%dT%H:%M:%S")
    except ValueError:
        return False
    return True


def subtract_offset(date_s: str, time_s: str, offset: str) -> str | None:
    match = OFFSET_RE.fullmatch(offset or "")
    if match is None:
        return None
    amount = int(match.group(1))
    unit = match.group(2)
    delta = {"m": timedelta(minutes=amount), "h": timedelta(hours=amount), "d": timedelta(days=amount)}[unit]
    start = datetime.strptime(f"{date_s}T{time_s}:00", "%Y-%m-%dT%H:%M:%S")
    return (start - delta).strftime("%Y-%m-%dT%H:%M:%S")


def check_setup_status(rel: str, status: object, business: dict) -> list[str]:
    if not isinstance(status, dict):
        return []
    errors = []
    gates = status.get("gates") if isinstance(status.get("gates"), dict) else {}
    if business.get("mode") == "live":
        for gate in READ_SETUP_STEPS:
            if gate == "workspace":
                continue
            if gates.get(gate) != "done":
                errors.append(f"{rel}: live workspace needs {gate} done")
    tg = telegram_block(business)
    linked = (tg.get("owner_link") or {}).get("status") == "linked" if isinstance(tg.get("owner_link"), dict) else False
    if gates.get("telegram_bot") == "done" and not (tg.get("connected") is True and linked):
        errors.append(f"{rel}: telegram_bot cannot be done until getMe passed (telegram.connected) and the owner link is linked")
    recorded = (business.get("safety_ack") or {}).get("recorded")
    if recorded is True and gates.get("safety_ack") != "done":
        errors.append(f"{rel}: safety acknowledgement is recorded but the gate is not done")
    if recorded is False and gates.get("safety_ack") == "done":
        errors.append(f"{rel}: safety_ack gate cannot be done before the phrase is recorded")
    approved = (business.get("go_live") or {}).get("approved")
    if approved is True and gates.get("go_live") != "done":
        errors.append(f"{rel}: go_live approved but the gate is not done")
    if approved is False and gates.get("go_live") == "done":
        errors.append(f"{rel}: go_live gate cannot be done before YES GO LIVE")
    return errors


def check_audit(rel: str, path: Path, bookings: dict, conversations: dict, fixture: object) -> list[str]:
    errors = []
    booking_ids = {document.get("id") for document in bookings.values()}
    conversation_ids = {document.get("conversation_id") for document in conversations.values()}
    outbound_ids = {
        item.get("id")
        for document in conversations.values()
        for item in (document.get("outbox") or [])
        if isinstance(item, dict)
    }
    lines = path.read_text(encoding="utf-8").splitlines()
    if fixture == "example" and not any(line.strip() for line in lines):
        errors.append(f"{rel}: example audit log is empty")
    for number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"{rel}:{number}: {exc}")
            continue
        if not isinstance(item, dict):
            errors.append(f"{rel}:{number}: must be an object")
            continue
        extra = set(item) - AUDIT_KEYS
        if extra:
            errors.append(f"{rel}:{number}: unsupported fields {sorted(extra)}")
        if item.get("actor") not in {"agent", "owner", "system"}:
            errors.append(f"{rel}:{number}: bad actor")
        if not isinstance(item.get("action"), str) or re.fullmatch(r"[a-z0-9_.]+", item["action"]) is None:
            errors.append(f"{rel}:{number}: bad action")
        elif item["action"].startswith("telegram.") and item["action"] not in TELEGRAM_AUDIT_ACTIONS:
            errors.append(f"{rel}:{number}: unknown Telegram action {item['action']} (see docs/telegram-channel.md Audit)")
        if "update_id" in item and (not isinstance(item["update_id"], int) or isinstance(item["update_id"], bool) or item["update_id"] < 1):
            errors.append(f"{rel}:{number}: update_id must be a positive integer")
        if "outbound_id" in item and item["outbound_id"] not in outbound_ids:
            errors.append(f"{rel}:{number}: unknown outbound_id")
        if not isinstance(item.get("ts"), str) or not valid_timestamp(item["ts"]):
            errors.append(f"{rel}:{number}: bad ts")
        if "booking_id" in item and item["booking_id"] not in booking_ids:
            errors.append(f"{rel}:{number}: unknown booking_id")
        if "conversation_id" in item and item["conversation_id"] not in conversation_ids:
            errors.append(f"{rel}:{number}: unknown conversation_id")
        if fixture == "example" and item.get("sample") is not True:
            errors.append(f"{rel}:{number}: example audit lines must set sample true")
        errors.extend(find_forbidden(item, f"{rel}:{number}"))
    return errors


def check_overlaps(display: str, bookings: dict, offerings: dict) -> list[str]:
    errors = []
    groups: dict[str, list[tuple[int, int, str]]] = {}
    blocking = {"held_local", "pending_owner", "confirmed"}
    for booking in bookings.values():
        if not isinstance(booking, dict) or booking.get("status") not in blocking:
            continue
        offering = offerings.get(booking.get("offering_id"))
        slot = booking.get("slot") or {}
        if not isinstance(offering, dict) or not valid_date(str(slot.get("date", ""))) or TIME_RE.fullmatch(str(slot.get("start", ""))) is None:
            continue
        if TIME_RE.fullmatch(str(slot.get("end", ""))) is None:
            continue
        start_m = minutes(slot["start"])
        end_m = minutes(slot["end"]) + int(offering.get("buffer_minutes") or 0)
        stamp = datetime.strptime(slot["date"], "%Y-%m-%d").toordinal() * 24 * 60
        need = units_needed(offering, booking.get("party_size"))
        chosen = booking.get("resource_option_ids") if isinstance(booking.get("resource_option_ids"), list) else []
        groups.setdefault(offering.get("resource_id"), []).append(
            (stamp + start_m, stamp + end_m, str(booking.get("id")), need, tuple(chosen))
        )
    for resource, intervals in groups.items():
        units = None
        for offering in offerings.values():
            if offering.get("resource_id") == resource:
                units = offering.get("units_available")
                break
        intervals.sort()
        active: list[tuple[int, str, int, tuple]] = []
        for start, end, booking_id, need, chosen in intervals:
            active = [item for item in active if item[0] > start]
            for other in active:
                for option in sorted(set(other[3]) & set(chosen)):
                    errors.append(f"{display}: resource option {option} on {resource} is double-booked ({other[1]}, {booking_id})")
            active.append((end, booking_id, need, chosen))
            if isinstance(units, int) and sum(item[2] for item in active) > units:
                ids = ", ".join(item[1] for item in active)
                errors.append(f"{display}: resource {resource} is overbooked ({ids})")
    return errors


def self_test() -> list[str]:
    errors = []
    errors.extend(test_parser())
    errors.extend(test_schema_and_mutations())
    errors.extend(test_groups_labels_and_statuses())
    errors.extend(test_optional_business_profile())
    errors.extend(test_telegram_runtime())
    return errors


OPTIONAL_PROFILE_BLOCK = '''  display_name: "Kyo-Nishiki Kimono"
  legal_name: "Kyo-Nishiki Kimono Rental (fictional sole proprietor)"
  kind: rental
  operator:
    role: sole_proprietor
'''
OPTIONAL_LOCATION_BLOCK = '''  location:
    country: JP
    postal_code: "605-0000"
    address: "1-2-3 Kasou-cho, Higashiyama-ku, Kyoto"
    public_area: "Higashiyama, Kyoto (fictional sample)"
    meeting_point: "Sample story only: a navy noren marked with the character 錦. This place is not real."
'''


def test_optional_business_profile() -> list[str]:
    """Only the description is required; name, kind, operator, and location may be absent,
    but a value that is present must still be valid and not a stand-in."""
    errors = []
    example = ROOT / "examples" / "kyoto-kimono"
    original = (example / "business.yaml").read_text(encoding="utf-8")
    if OPTIONAL_PROFILE_BLOCK not in original or OPTIONAL_LOCATION_BLOCK not in original:
        return ["self-test could not strip the optional profile fields from kyoto-kimono"]
    minimal = original.replace(OPTIONAL_PROFILE_BLOCK, "", 1).replace(OPTIONAL_LOCATION_BLOCK, "", 1)
    schema = load_schema("business.schema.json")
    with tempfile.TemporaryDirectory() as tmp:
        copy_dir = Path(tmp) / "minimal"
        shutil.copytree(example, copy_dir)
        (copy_dir / "business.yaml").write_text(minimal, encoding="utf-8")
        found = validate_workspace(copy_dir)
        if found:
            errors.append("a profile without name, kind, operator, or location was rejected")
            errors.extend(found)
    owner = parse_yaml(minimal.replace("fixture: example", "fixture: owner", 1), name="minimal-owner")
    profile = owner["business"]
    for key in ("display_name", "legal_name", "kind", "operator", "location"):
        if key in profile:
            errors.append(f"self-test minimal profile still has {key}")
    if validate_instance(owner, schema, "$") or find_placeholder_values(profile, "$.business"):
        errors.append("an owner profile with only id and description was rejected")
    template = (ROOT / "config" / "templates" / "business.yaml").read_text(encoding="utf-8")
    filled = parse_yaml(
        template.replace("fixture: template", "fixture: owner", 1)
        .replace("id: replace-me", "id: kimono-rental", 1)
        .replace('"TODO: One sentence about what the shop offers."', '"Kimono rental and dressing for visitors."', 1),
        name="filled-template",
    )
    leftover: list[str] = []
    find_todos(filled, "$", leftover)
    found = validate_instance(filled, schema, "$") + find_placeholder_values(filled, "$") + leftover
    if found:
        errors.append("the business template with only the services filled was rejected")
        errors.extend(found)
    del profile["description"]
    if not any("description" in item for item in validate_instance(owner, schema, "$")):
        errors.append("a profile without description was accepted")
    profile["description"] = "Kimono rental and dressing for visitors."
    profile["location"] = {"country": "JP", "postal_code": "6050000"}
    if not validate_instance(owner, schema, "$"):
        errors.append("an invalid postal code was accepted")
    profile["location"]["postal_code"] = "000-0000"
    if not any("000-0000" in item for item in find_placeholder_values(profile, "$.business")):
        errors.append("the 000-0000 stand-in was accepted in an owner profile")
    profile["location"] = {"postal_code": "605-0001"}
    if not validate_instance(owner, schema, "$"):
        errors.append("a location block without country was accepted")
    profile.pop("location")
    profile["operator"] = {"role": "freelancer"}
    if not validate_instance(owner, schema, "$"):
        errors.append("an unknown operator role was accepted")
    profile.pop("operator")
    profile["display_name"] = "TODO: Shop display name"
    todos: list[str] = []
    find_todos(owner, "$", todos)
    if not todos:
        errors.append("a TODO display_name was not detected")
    return errors


def test_groups_labels_and_statuses() -> list[str]:
    """Group capacity, named staff, and customer-facing text rules reject a broken copy of an example."""
    errors = []
    salon = ROOT / "examples" / "tokyo-salon"
    kimono = ROOT / "examples" / "kyoto-kimono"
    for example in (salon, kimono):
        if not example.is_dir():
            return [f"self-test needs {example.relative_to(ROOT)}"]
    baseline = validate_workspace(salon)
    if baseline:
        return ["tokyo-salon baseline failed"] + baseline
    group = "data/bookings/BK-2026-0004.yaml"
    second = (salon / group).read_text(encoding="utf-8").replace("BK-2026-0004", "BK-2026-0005")
    cases = (
        (
            "a party that needs more units than units_available was accepted",
            salon,
            "units_per_guest",
            [("inventory.yaml", "party_size_max: 2\n", "party_size_max: 3\n")],
            {},
        ),
        (
            "a resource option the offering does not list was accepted",
            salon,
            "is not a resource option",
            [(group, "  - lin\n", "  - kenji\n")],
            {},
        ),
        (
            "two groups on two stylists at the same time were accepted",
            salon,
            "overbooked",
            [],
            {"data/bookings/BK-2026-0005.yaml": second},
        ),
        (
            "one named stylist booked twice at the same time was accepted",
            salon,
            "double-booked",
            [],
            {"data/bookings/BK-2026-0005.yaml": second},
        ),
        (
            "a group check without units_needed was accepted",
            salon,
            "units_needed",
            [("data/checks/CHK-20261205-0001.yaml", "units_needed: 2\n", "")],
            {},
        ),
        (
            "a raw status shown to a customer was accepted",
            salon,
            "internal value pending_owner",
            [("data/conversations/tg_70000006.yaml", "Status: waiting for the shop to confirm; not final yet.", "Status: pending_owner.")],
            {},
        ),
        (
            "an English summary label in a Japanese reply was accepted",
            kimono,
            "English label",
            [("data/conversations/tg_88001005.yaml", "      日時：2026-12-06", "      When: 2026-12-06")],
            {},
        ),
    )
    with tempfile.TemporaryDirectory() as tmp:
        for index, (message, example, needle, edits, files) in enumerate(cases):
            copy_dir = Path(tmp) / f"group-{index}"
            shutil.copytree(example, copy_dir)
            applied = True
            for relative, old, new in edits:
                target = copy_dir / relative
                body = target.read_text(encoding="utf-8")
                if old not in body:
                    applied = False
                    errors.append(f"self-test could not apply mutation for: {message}")
                    break
                target.write_text(body.replace(old, new, 1), encoding="utf-8")
            for relative, body in files.items():
                (copy_dir / relative).write_text(body, encoding="utf-8")
            if applied and not any(needle in item for item in validate_workspace(copy_dir)):
                errors.append(message)
    if not internal_tokens_in("Status: no_show") or internal_tokens_in("marked as a no-show"):
        errors.append("internal status detection does not match whole snake_case values")
    return errors


def test_parser() -> list[str]:
    errors = []
    document = parse_yaml(
        'name: "a # b: c"\nitems:\n  - id: a\n    note: |\n      こんにちは\n      line\nflag: true\nempty: []\n',
        name="self-test",
    )
    if document["name"] != "a # b: c" or document["items"][0]["note"] != "こんにちは\nline\n" or document["flag"] is not True:
        errors.append("parser returned an unexpected document")
    for label, text in (
        ("tab", "a:\n\tb: 1\n"),
        ("duplicate", "a: 1\na: 2\n"),
        ("flow", "a: {b: 1}\n"),
    ):
        try:
            parse_yaml(text, name=label)
        except YamlError:
            continue
        errors.append(f"parser accepted invalid input ({label})")
    return errors


def test_schema_and_mutations() -> list[str]:
    errors = []
    schema = {"type": "object", "additionalProperties": False, "required": ["n"], "properties": {"n": {"type": "integer"}}}
    if not validate_instance({"n": True}, schema, "$"):
        errors.append("boolean must not satisfy integer")
    if validate_instance({"n": 1}, schema, "$"):
        errors.append("valid instance was rejected")
    example = ROOT / "examples" / "kyoto-kimono"
    baseline = validate_workspace(example)
    if baseline:
        return errors + ["example baseline failed"] + baseline
    with tempfile.TemporaryDirectory() as tmp:
        live = Path(tmp) / "live"
        shutil.copytree(example, live)
        business = live / "business.yaml"
        business.write_text(business.read_text(encoding="utf-8").replace("mode: dry_run", "mode: live", 1), encoding="utf-8")
        live_errors = validate_workspace(live)
        if not any("mode live" in item for item in live_errors):
            errors.append("live mode without approval was accepted")
        owner = Path(tmp) / "owner"
        shutil.copytree(example, owner)
        target = owner / "business.yaml"
        target.write_text(target.read_text(encoding="utf-8").replace("fixture: example", "fixture: owner", 1), encoding="utf-8")
        owner_errors = validate_workspace(owner)
        if not any("fictional_sample" in item for item in owner_errors):
            errors.append("owner fixture accepted fictional sample records")
        leaked = Path(tmp) / "leaked"
        shutil.copytree(example, leaked)
        inventory = leaked / "inventory.yaml"
        inventory.write_text(
            inventory.read_text(encoding="utf-8").replace(
                "https://example.com/kyo-nishiki/availability",
                "https://example.com/kyo-nishiki/availability?api_key=abc",
                1,
            ),
            encoding="utf-8",
        )
        leaked_errors = validate_workspace(leaked)
        if not any("credential" in item for item in leaked_errors):
            errors.append("embedded api_key query was accepted")
        missing_playbook = Path(tmp) / "missing-playbook"
        shutil.copytree(example, missing_playbook)
        inventory = missing_playbook / "inventory.yaml"
        inventory.write_text(
            inventory.read_text(encoding="utf-8").replace(
                "docs/playbooks/unknown-website.md",
                "docs/playbooks/not-a-real-playbook.md",
                1,
            ),
            encoding="utf-8",
        )
        playbook_errors = validate_workspace(missing_playbook)
        if not any("playbook: file does not exist" in item for item in playbook_errors):
            errors.append("missing inventory playbook was accepted")
        for item in ("owner_link", "telegram_poll"):
            if not any(item in error for error in live_errors):
                errors.append(f"live mode without {item} was accepted")
        first = "data/conversations/tg_88001001.yaml"
        fake_token = "7" * 10 + ":" + "AbCdEfGhIjKlMnOpQrStUvWxYz_-0123456"
        mutations = (
            (
                "a first reply without disclosure was accepted",
                "ai_disclosure",
                [(first, "This is the shop's AI assistant on Telegram. Replies in this chat are written by AI, not typed by a person.", "Hello, I am the owner.")],
            ),
            (
                "a conversation whose chat is not the customer's private chat was accepted",
                "private chats",
                [(first, '  telegram_user_id: "88001001"', '  telegram_user_id: "88001099"')],
            ),
            (
                "the same Telegram update recorded twice was accepted",
                "stored twice",
                [(first, "    update_id: 500103\n", "    update_id: 500101\n")],
            ),
            (
                "a customer message answered twice was accepted",
                "answered twice",
                [(first, "    in_reply_to:\n      - m-customer-2\n", "    in_reply_to:\n      - m-customer-1\n")],
            ),
            (
                "reminders after an opt-out were accepted",
                "opted out",
                [(first, 'opted_out: false\n  at: ""', 'opted_out: true\n  at: "2026-11-30T12:08:00+09:00"')],
            ),
            (
                "a lease without an expiry was accepted",
                "lease",
                [("data/telegram-sync.yaml", 'holder: ""', 'holder: "poll-run-1"')],
            ),
            (
                "a last_update_id that skips unhandled updates was accepted",
                "last_update_id",
                [("data/telegram-sync.yaml", "last_update_id: 500206", "last_update_id: 500999")],
            ),
            (
                "a reminder inside quiet hours was accepted",
                "quiet_hours",
                [("business.yaml", '    start: "22:00"\n    end: "08:00"', '    start: "11:00"\n    end: "13:00"')],
            ),
            (
                "a bot token written into a workspace file was accepted",
                "bot token",
                [("business.yaml", "notes_for_agent: |\n", f"notes_for_agent: |\n  Token {fake_token}\n")],
            ),
            (
                "a token_env other than TELEGRAM_BOT_TOKEN was accepted",
                "token_env",
                [("business.yaml", "token_env: TELEGRAM_BOT_TOKEN", "token_env: SHOP_TOKEN")],
            ),
            (
                "a customer conversation for the owner's own account was accepted",
                "owner's Telegram account",
                [("business.yaml", 'owner_user_id: ""', 'owner_user_id: "88001001"'), ("business.yaml", "    status: not_linked\n    at: \"\"", '    status: linked\n    at: "2026-11-29T10:00:00+09:00"')],
            ),
        )
        for index, (message, needle, edits) in enumerate(mutations):
            copy_dir = Path(tmp) / f"mutation-{index}"
            shutil.copytree(example, copy_dir)
            applied = True
            for relative, old, new in edits:
                target = copy_dir / relative
                body = target.read_text(encoding="utf-8")
                if old not in body:
                    applied = False
                    errors.append(f"self-test could not apply mutation for: {message}")
                    break
                target.write_text(body.replace(old, new, 1), encoding="utf-8")
            if applied and not any(needle in item for item in validate_workspace(copy_dir)):
                errors.append(message)
    if find_forbidden({"telegram_user_id": "1234567890123456"}, "$"):
        errors.append("a long Telegram id was mistaken for a card number")
    fake = "123456789" + ":" + "A" * 35
    if not find_secret_text(f"token {fake}", "$"):
        errors.append("a Telegram bot token in free text was accepted")
    if find_secret_text("timeout 10:30 and booking BK-2026-0001", "$"):
        errors.append("ordinary text was mistaken for a bot token")
    old = chr(88)
    for sample in (f"Reply on {old} as the shop.", f"see {old.lower()}.com", f"{old.lower()}.handle", f"{old.lower()}_poll"):
        if not find_old_channel(sample, "$"):
            errors.append(f"a leftover reference to the dropped channel was accepted: {sample!r}")
    for sample in ("e.g. a salon", "2 × 3 units", "telegram.poll", "Grok Bot", "max_sends_per_run"):
        if find_old_channel(sample, "$"):
            errors.append(f"ordinary text was flagged as the dropped channel: {sample!r}")
    if not find_forbidden({"text": "4111 1111 1111 1111"}, "$"):
        errors.append("a card number in free text was accepted")
    return errors


def test_telegram_runtime() -> list[str]:
    from contextlib import redirect_stdout
    from io import BytesIO, StringIO
    from types import SimpleNamespace
    from unittest.mock import patch

    import telegram_api as api
    import telegram_state as state

    def expect(ok, message):
        if not ok:
            raise AssertionError(message)

    def put(path, data):
        path.write_text(state.yaml_text(data) + "\n", encoding="utf-8")

    def update(update_id, sender, text, *, chat=None):
        return {"update_id": update_id, "message": {
            "from": {"id": sender, "is_bot": False},
            "chat": {"id": sender if chat is None else chat, "type": "private"},
            "date": int(state.now().timestamp()) + 1, "message_id": update_id, "text": text,
        }}

    def result(value):
        return 0, {"ok": True, "result": value}

    def rejection(code, description, **parameters):
        return 1, {"ok": False, "error_code": code, "description": description, "parameters": parameters}

    def poll_once(args, value, token):
        with patch.object(api, "api_call", return_value=value) as transport:
            status, body = api.run(args, {}, token)
            expect(transport.call_count == 1, "poll transport was not called")
        return status, body

    def send_once(args, params, value, token):
        with patch.object(api, "api_call", return_value=value) as transport:
            try:
                response = api.run(args, params, token)
            except state.StateError:
                expect(not transport.called, "refused send reached the transport")
                return 3
            expect(transport.call_count == 1, "send transport was not called")
            return response[0]

    sample = ROOT / "examples" / "kyoto-kimono"
    owner, customer = 88001099, 88001001
    token = "7700000001" + ":unit-test"
    timestamp = state.stamp()
    before = (state.now() - timedelta(minutes=2)).isoformat()
    try:
        pages = [result([{"update_id": number} for number in range(1, 101)]),
                 result([update(101, owner, "PairMe12"), update(102, customer, "PairMe12", chat=owner)])]
        with patch.object(api, "api_call", side_effect=pages) as transport:
            status, body = api.setup_drain({"code": "PairMe12", "issued_at": int(state.now().timestamp())}, token)
            expect(status == 0 and body["result"]["owner_candidates"] == [str(owner)], "pairing missed a second-page owner")
            expect(transport.call_args_list[1].args[1]["offset"] == 101 and body["result"]["last_update_id"] == 102,
                   "setup drain did not advance over all pages")

        for raw, expected in ((b"<html>forbidden</html>", 2),
                              (b'{"ok": false, "error_code": 403, "description": "Forbidden"}', 1)):
            http_error = api.urllib.error.HTTPError(api.API, 403, "Forbidden", {}, BytesIO(raw))
            with patch.object(api.urllib.request, "urlopen", side_effect=http_error):
                expect(api.api_call("getUpdates", {}, token)[0] == expected,
                       "transport exit codes conflate ambiguity and rejection")

        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            data = workspace / "data"
            shutil.copytree(ROOT / "config" / "templates" / "data", data)
            for name in WORKSPACE_FILES:
                content = (sample / name).read_text(encoding="utf-8").replace("example.com", "shop.test")
                (workspace / name).write_text(content, encoding="utf-8")
            business_path = workspace / "business.yaml"
            business = load_yaml(str(business_path))
            business["fixture"] = "owner"
            business["telegram"].update(connected=True, verified_at=before, owner_user_id=str(owner),
                                        owner_link={"status": "linked", "at": before})
            business["go_live"].update(approved=True, phrase="YES GO LIVE", at=before)
            put(business_path, business)
            ledger_path = data / "setup-status.yaml"
            ledger = load_yaml(str(ledger_path))
            ledger["gates"] = dict.fromkeys(ledger["gates"], "done")
            put(ledger_path, ledger)
            routines = load_yaml(str(sample / "data" / "routines.yaml"))["items"]
            routines = [item for item in routines if item["kind"] in {"telegram_poll", "no_show_sweep"}]
            for item in routines:
                item["grok_routine_ref"] = item["id"]
            put(data / "routines.yaml", {"schema_version": 1, "items": routines})
            sync = load_yaml(str(sample / "data" / state.SYNC))
            sync.pop("fictional_sample")
            sync.update(activation_cutoff_at=before, last_update_id=0, recent_update_ids=[],
                        last_update_received_at="", sends={"count_day": 0, "day": "", "last_sent_at": ""})
            put(data / state.SYNC, sync)
            errors = validate_workspace(workspace, ready=True)
            expect(not errors, "prepared dry-run preflight failed: " + "; ".join(errors))
            ledger_path.unlink()
            expect(any("setup-status.yaml" in error for error in validate_workspace(workspace, ready=True)),
                   "preflight accepted a missing setup ledger")
            put(ledger_path, ledger)

            send_args = SimpleNamespace(workspace=workspace, lease="placeholder", method="sendMessage", send=True,
                                        setup_drain=False, outbox="out-test-1", owner_notice=False)
            expect(send_once(send_args, {}, result({}), token) == 3, "dry-run send was accepted")
            ws = state.WorkspaceState(workspace, business)
            with ws.locked(), redirect_stdout(StringIO()) as output:
                expect(state.activate(workspace, ws) == 0 and output.getvalue() == "OK\n", "prepared activation failed")
            business = load_yaml(str(business_path))
            expect(business["mode"] == "live" and ws.sync()["activation_cutoff_at"] != before,
                   "activation failed to refresh the cutoff and enable live mode")
            ws = state.WorkspaceState(workspace, business)
            with ws.locked():
                lease = ws.acquire()
                try:
                    ws.acquire()
                except state.StateError:
                    pass
                else:
                    raise AssertionError("two routine leases could be acquired")
            send_args.lease = lease
            poll_args = SimpleNamespace(workspace=workspace, lease=lease, method="getUpdates", setup_drain=False)
            expect(poll_once(poll_args, result([update(1, owner, "PAUSE ALL")]), token)[0] == 0, "owner poll failed")
            expect(ws.journal()["pending"][0]["kind"] == "owner" and ws.sync()["last_update_id"] == 0,
                   "owner command was not saved before advancing the cursor")

            atomic_write = state.atomic_write

            def interrupt_install(path, text):
                if path.name == state.SYNC:
                    raise OSError("mock crash after durable transaction plan")
                atomic_write(path, text)

            with ws.locked(), patch.object(state, "atomic_write", side_effect=interrupt_install):
                try:
                    ws.commit(ws.sync(), {"updates": [1], "owner_commands": {"1": "PAUSE"}, "owner_paused": True})
                except OSError:
                    pass
            with ws.locked():
                expect(ws.journal()["handled"] == [{"update_id": 1, "kind": "owner", "command": "PAUSE"}]
                       and ws.sync()["last_update_id"] == 1 and ws.sync()["status"] == "paused_by_owner",
                       "crash recovery lost the owner marker, effects or cursor")
            expect(poll_once(poll_args, rejection(429, "Too Many Requests", retry_after=30), token)[0] == 1,
                   "poll 429 was not a structured rejection")
            expect(ws.sync()["status"] == "rate_limited" and ws.sync()["owner_paused"], "rate limit erased the owner pause")
            with ws.locked():
                ws.store_sync(dict(ws.sync(), backoff_until=before))
            expect(poll_once(poll_args, result([update(2, owner, "RELEASE ALL")]), token)[0] == 0,
                   "owner commands could not be polled during pause")
            with ws.locked():
                expect(ws.sync()["status"] == "paused_by_owner" and not ws.sync()["backoff_until"], "poll did not recover from 429")
                ws.commit(ws.sync(), {"updates": [2], "owner_commands": {"2": "RELEASE"}, "owner_paused": False})
                expect(ws.sync()["status"] == "ok", "RELEASE ALL did not restore ok")

            expect(poll_once(poll_args, result([update(3, customer, "Hello.")]), token)[0] == 0, "customer poll failed")
            conv_name = f"conversations/tg_{customer}.yaml"
            conv_path = data / conv_name
            catalog = load_yaml(str(ROOT / "templates" / "messages" / "en.yaml"))["keys"]
            text = catalog["ai_disclosure"] + catalog["ai_or_human"]
            item = {
                "id": "out-test-1", "turn": "test", "in_reply_to": ["m-in-3"], "kind": "reply",
                "part": 1, "parts": 1, "status": "queued", "created_at": timestamp, "approved_at": timestamp, "text": text,
            }
            conv = {
                "schema_version": 1, "conversation_id": f"tg:{customer}", "channel": "telegram",
                "telegram_chat_id": str(customer), "customer": {"telegram_user_id": str(customer)},
                "detected_language": "en", "preferred_language": "en", "state": "new",
                "ai_paused": False, "paused_reason": "", "disclosure_sent": False, "active_booking_id": "",
                "last_inbound_message_id": "m-in-3", "collected": {}, "updated_at": timestamp,
                "history": [{"id": "m-in-3", "at": timestamp, "role": "customer", "text": "Hello.",
                             "update_id": 3, "telegram_message_id": 3}],
                "outbox": [item],
            }
            with ws.locked():
                ws.commit(ws.sync(), {"updates": [3], "files": {conv_name: state.yaml_text(conv)}})
            errors = validate_workspace(workspace)
            expect(not errors, "committed live workspace did not validate: " + "; ".join(errors))
            missing_ids = copy.deepcopy(conv)
            missing_ids["history"][0].pop("update_id")
            expect(any("live inbound Telegram history" in e for e in
                       check_conversation(conv_name, conv_path, missing_ids, business, {}, {})),
                   "live history accepted missing dedupe evidence")
            expect(not check_conversation(conv_name, conv_path, missing_ids, dict(business, mode="dry_run"), {}, {}),
                   "rehearsal did not allow omitted Telegram IDs")

            params = {"chat_id": str(customer), "text": text}
            expect(send_once(send_args, params, rejection(429, "Rate limited", retry_after=30), token) == 1,
                   "send 429 was not recorded")
            conv = load_yaml(str(conv_path))
            expect(conv["outbox"][0]["approved_at"] == timestamp and conv["outbox"][0]["status"] == "queued",
                   "a 429 lost owner approval")
            with ws.locked():
                ws.store_sync(dict(ws.sync(), backoff_until=before))
            expect(poll_once(poll_args, result([]), token)[0] == 0 and ws.sync()["status"] == "ok",
                   "a successful poll never returned to ok after backoff")
            expect(send_once(send_args, params, rejection(403, "Unrecognized forbidden response"), token) == 1,
                   "unknown 403 was not a structured failure")
            conv = load_yaml(str(conv_path))
            failed = conv["outbox"][0]
            expect(failed["status"] == "failed" and failed["owner_alert"] == "owner_send_forbidden",
                   "unknown 403 did not stop the item and queue an owner alert")
            expect(send_once(send_args, params, result({"message_id": 50}), token) == 3, "failed item retried automatically")

            with ws.locked():
                ws.commit(ws.sync(), {"owner_paused": True})
            expect(poll_once(poll_args, result([update(4, owner, f"SAY tg:{customer} Hello")]), token)[0] == 0,
                   "paused poll missed SAY")
            say = dict(item, id="out-say-4-1", kind="owner_message", turn="say", in_reply_to=[], text="Owner: Hello")
            conv.update(state="human_paused", ai_paused=True, paused_reason="owner replied with SAY")
            conv["outbox"].append(say)
            with ws.locked():
                ws.commit(ws.sync(), {"updates": [4], "owner_commands": {"4": "SAY"},
                                      "files": {conv_name: state.yaml_text(conv)}})
            send_args.outbox = say["id"]
            expect(send_once(send_args, dict(params, text=say["text"]), result({"message_id": 50}), token) == 0,
                   "explicit SAY could not dispatch during global pause")
            conv = load_yaml(str(conv_path))
            expect(conv["history"][-1]["role"] == "owner" and conv["outbox"][-1]["status"] == "sent",
                   "SAY dispatch did not atomically record delivery")
            queued = dict(item, id="out-waiting-1", turn="waiting", parts=2)
            conv["outbox"].extend([queued, dict(queued, id="out-waiting-2", part=2, status="drafted")])
            with ws.locked():
                ws.commit(ws.sync(), {"files": {conv_name: state.yaml_text(conv)}})
            send_args.outbox = queued["id"]
            expect(send_once(send_args, params, result({"message_id": 51}), token) == 3,
                   "automated customer send bypassed global pause")
            expect(poll_once(poll_args, result([update(5, customer, "/stop")]), token)[0] == 0, "paused poll missed STOP")
            expect(ws.journal()["pending"][0]["stop"], "poll did not mark explicit STOP before pause")
            episode = state.stamp()
            ack = dict(item, id="out-stop-5-1", turn="stop", kind="opt_out_ack", opt_out_at=episode,
                       text=text + catalog["opt_out_ack"], templates=["opt_out_ack"], in_reply_to=["m-in-5"])
            conv.update(opt_out={"opted_out": True, "at": episode}, last_inbound_message_id="m-in-5")
            conv["history"].append({"id": "m-in-5", "at": episode, "role": "customer", "text": "/stop",
                                    "update_id": 5, "telegram_message_id": 5, "command": "stop"})
            conv["outbox"].append(ack)
            with ws.locked():
                ws.commit(ws.sync(), {"updates": [5], "files": {conv_name: state.yaml_text(conv)}})
                ws.commit(ws.sync(), {"owner_paused": False})
            conv = load_yaml(str(conv_path))
            expect(all(entry["status"] == "superseded" for entry in conv["outbox"][-3:-1])
                   and not conv["reminder_consent"], "STOP did not supersede queued and drafted work")
            expect(send_once(send_args, params, result({"message_id": 51}), token) == 3,
                   "superseded reply reached dispatch after STOP")
            send_args.outbox = ack["id"]
            expect(send_once(send_args, dict(params, text=ack["text"]), result({"message_id": 52}), token) == 0,
                   "one-time STOP acknowledgement was refused")
            expect(send_once(send_args, dict(params, text=ack["text"]), result({"message_id": 53}), token) == 3,
                   "STOP acknowledgement could be sent twice")
            conv = load_yaml(str(conv_path))
            conv["outbox"].append(dict(item, id="out-crash-1", status="sending", attempted_at=timestamp))
            with ws.locked():
                ws.store({conv_name: state.yaml_text(conv), state.SYNC: state.yaml_text(dict(
                    ws.sync(), lock=dict(ws.sync()["lock"], expires_at=before)))})
                ws.acquire()
            abandoned = load_yaml(str(conv_path))["outbox"][-1]
            expect(abandoned["status"] == "unknown" and abandoned["owner_alert"] == "owner_send_unknown",
                   "an interrupted sender stayed in sending")
    except (AssertionError, state.StateError) as exc:
        return [f"Telegram runtime: {exc}"]
    return []


if __name__ == "__main__":
    sys.exit(main(sys.argv))
