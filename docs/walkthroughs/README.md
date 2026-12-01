# Walkthroughs

Both walkthroughs use fictional workspaces in `dry_run`. The histories, outboxes, and polling cursors illustrate Telegram exchanges. No real bot was polled and no messages or bookings were sent.

| Walkthrough | What it covers |
| --- | --- |
| [Tokyo salon](tokyo-salon.md) | Setup with a 繁體中文-speaking owner and English-speaking customers, Telegram bot verification and owner linking, a read-only booking portal, and six customer threads |
| [Kyoto kimono](kyoto-kimono.md) | Resuming an example workspace, multilingual FAQs and bookings, a human handoff and release, and a private Telegram exchange from `/start maps` to `/stop` |

| Scenario | Where |
| --- | --- |
| Multiple FAQ questions and an unknown answer | Tokyo 1, Kyoto 2 |
| Owner approval, reminders, and cancellation | Tokyo 1, 2, 5, 6 and Kyoto 1, 3 |
| Named stylist and one unit per guest | Tokyo 6 |
| Closed day, another time, or no same-day alternatives | Tokyo 2, Kyoto 5 |
| Human handoff and owner reply | Tokyo 3, Kyoto 5 |
| Unsupported language, abuse, or customer text posing as an owner command | Tokyo 3, 4 and Kyoto 4 |
| Payment data redaction | Kyoto 2 |
| One reply to two messages in the same private chat | Kyoto 6 |
| Telegram opt-out | Kyoto 6 |

Follow [Setup](../setup.md) to prepare a real workspace, [Telegram channel](../telegram-channel.md) for bot and delivery rules, and [Runtime](../runtime.md) for handling customer messages. To validate the checked-in examples, run `python3 tools/validate.py` from the checkout.
