# Kyo-Nishiki Kimono (fictional)

This folder is a finished **dry-run** workspace for a shop that does not exist. Use it to see how the config, bookings, conversations, checks, and the routine ledger fit together. The owner role-played every customer; nothing was sent on X.

- The address, phone, X handles, and confirmations `DEMO-1001` and `DEMO-1002` are not real.
- `example.com` is not a booking site. Do not submit it.
- Leave `fixture: example` and `mode: dry_run`. Do not go live with this folder.
- Do not message real people from this sample.

| Conversation | Shows |
| --- | --- |
| `data/conversations/x_88001001.yaml` | English booking with owner approval, `BK-2026-0001` |
| `data/conversations/x_88001002.yaml` | 繁體中文 FAQ with two answers, then a card number that is redacted |
| `data/conversations/x_88001003.yaml` | Booking `BK-2026-0002`, reminder, cancellation, owner releases the site copy |
| `data/conversations/x_88001004.yaml` | Korean (not enabled), prompt injection, a customer typing `APPROVE` |
| `data/conversations/x_88001005.yaml` | 日本語 handoff, owner release, closed day, no free time at all |

The step-by-step transcript is in [docs/walkthroughs/kyoto-kimono.md](../../docs/walkthroughs/kyoto-kimono.md).

Check it with:

```bash
python3 tools/validate.py examples/kyoto-kimono
```

An agent that is setting up a real shop should copy `config/templates/`, set `fixture: owner`, and follow `docs/setup.md`. It should not copy this example's fictional safety acknowledgement into a live workspace.
