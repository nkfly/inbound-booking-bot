# Kyo-Nishiki Kimono (fictional)

This folder is a finished **dry-run** workspace for a shop that does not exist. Use it to see how the config, bookings, conversations, checks, and the routine ledger fit together. The owner role-played every customer; no Telegram bot was created, polled, or used to send anything.

- The address, phone, Telegram bot username and ids, customer usernames, and confirmations `DEMO-1001` and `DEMO-1002` are not real.
- `example.com` is not a booking site. Do not submit it.
- Leave `fixture: example` and `mode: dry_run`. Do not go live with this folder.
- Do not message real people from this sample.

The first and last threads below are written as the shop's fictional live story in `owner_approves_each` mode, so they carry an `outbox`, Telegram `update_id` and `telegram_message_id` values, and `data/telegram-sync.yaml` records where the poll stopped (`last_update_id`). The other threads are rehearsals and have no outbox.

| Conversation | Shows |
| --- | --- |
| `data/conversations/tg_88001001.yaml` | English booking with owner approval, `BK-2026-0001` |
| `data/conversations/tg_88001002.yaml` | 繁體中文 FAQ with two answers, then a card number that is redacted |
| `data/conversations/tg_88001003.yaml` | Booking `BK-2026-0002`, reminder, cancellation, owner releases the site copy |
| `data/conversations/tg_88001004.yaml` | Korean (not enabled), prompt injection, a customer typing `APPROVE` |
| `data/conversations/tg_88001005.yaml` | 日本語 handoff, owner release, closed day, no free time at all, then booking `BK-2026-0003` with a Japanese summary and status text |
| `data/conversations/tg_88001006.yaml` | 繁體中文 customer who opens the bot from a share link (`/start maps`, stored as `start_param`), gets the AI disclosure, sends two messages that get one combined reply, then `/stop` |

The step-by-step transcript is in [docs/walkthroughs/kyoto-kimono.md](../../docs/walkthroughs/kyoto-kimono.md).

Check it with:

```bash
python3 tools/validate.py examples/kyoto-kimono
```

An agent that is setting up a real shop should copy `config/templates/`, set `fixture: owner`, and follow `docs/setup.md`. It should not copy this example's fictional safety acknowledgement into a live workspace.
