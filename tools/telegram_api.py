#!/usr/bin/env python3
"""Call the Telegram Bot API with the token from the TELEGRAM_BOT_TOKEN environment variable.

Uses only the Python standard library. The token is never taken from the command line,
never printed, and is removed from any error text before it is shown.

    python3 tools/telegram_api.py getMe
    python3 tools/telegram_api.py getUpdates '{"offset": 101, "timeout": 0, "allowed_updates": ["message"]}'
    python3 tools/telegram_api.py --send sendMessage < message.json

Parameters are one JSON object, given as the second argument or on standard input.
Prefer standard input for sendMessage so customer text does not appear in a command line.
The response JSON from Telegram is printed as is. The exit code is 0 when Telegram
answers "ok": true, 1 when it answers with an error (error_code, description, and
parameters such as retry_after are printed), and 2 for a usage or network problem.

Only the methods this framework uses are allowed. sendMessage needs --send, as a last
check that the workspace is live (dry_run forbids every send).
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

TOKEN_ENV = "TELEGRAM_BOT_TOKEN"
API = "https://api.telegram.org"

READ_METHODS = {"getMe", "getUpdates", "getWebhookInfo"}
SETUP_METHODS = {"deleteWebhook", "setMyCommands", "setMyDescription", "setMyShortDescription"}
SEND_METHODS = {"sendMessage"}


def redact(text: str, token: str) -> str:
    return text.replace(token, "<redacted>") if token else text


def main(argv: list[str]) -> int:
    args = argv[1:]
    allow_send = "--send" in args
    args = [arg for arg in args if arg != "--send"]
    if not args or args[0] in {"-h", "--help"}:
        print(__doc__.strip())
        return 2
    method = args[0]
    if method not in READ_METHODS | SETUP_METHODS | SEND_METHODS:
        print(f"method {method} is not used by this framework", file=sys.stderr)
        return 2
    if method in SEND_METHODS and not allow_send:
        print(f"{method} sends a message; pass --send only when the workspace is live", file=sys.stderr)
        return 2
    token = os.environ.get(TOKEN_ENV, "").strip()
    if not token:
        print(f"{TOKEN_ENV} is not set; ask the owner to save it with the secret form, not in chat", file=sys.stderr)
        return 2
    if len(args) > 1:
        raw = args[1]
    elif not sys.stdin.isatty():
        raw = sys.stdin.read()
    else:
        raw = ""
    try:
        params = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError as exc:
        print(f"parameters must be one JSON object: {exc}", file=sys.stderr)
        return 2
    if not isinstance(params, dict):
        print("parameters must be one JSON object", file=sys.stderr)
        return 2
    if method == "sendMessage" and "parse_mode" in params:
        print("send plain text: drop parse_mode", file=sys.stderr)
        return 2
    request = urllib.request.Request(
        f"{API}/bot{token}/{method}",
        data=json.dumps(params, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    timeout = 15 + int(params.get("timeout", 0) or 0)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8")
            status = 0
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        status = 1
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        print(redact(f"network error, the result is unknown: {exc}", token), file=sys.stderr)
        return 2
    print(redact(body, token))
    try:
        return 0 if json.loads(body).get("ok") is True else 1
    except (json.JSONDecodeError, AttributeError):
        return max(status, 1)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
