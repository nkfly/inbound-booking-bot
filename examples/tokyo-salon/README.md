# Komorebi Hair Ebisu (fictional)

This folder is the workspace from [docs/walkthroughs/tokyo-salon.md](../../docs/walkthroughs/tokyo-salon.md), made fictional for publishing as **Sharing a workspace** in `docs/data-model.md` describes. In the walkthrough the owner connected X and went live; this copy is reset to `fixture: example`, `mode: dry_run`, and `x.connected: false`.

What it shows that the Kyoto example does not:

- an owner who writes in 繁體中文 while customers are served in English only
- a third-party salon portal that the agent only reads (`check.method: computer_use`, `book.method: handoff`); the owner enters every booking in their own admin screen
- one stylist per guest (`unit_kind: staff`, `units_per_guest: 1`), so a pair of friends takes both stylists, and two named stylists customers can ask for (`resource_options`, 指名)
- reminders answered, unanswered, and answered with a cancel; a late notice; an arrival; a no-show the owner confirms
- a Japanese customer on a shop that did not enable Japanese, and an abusive first message
- every X message as a draft the owner sent (`x.send_mode: owner_approves_each`), with an `outbox` in each conversation, the `x_poll` routine, and `data/x-sync.yaml`
- public replies off, so mentions are never read

| Conversation | Booking |
| --- | --- |
| `data/conversations/x_70000001.yaml` | `BK-2026-0001` completed |
| `data/conversations/x_70000002.yaml` | `BK-2026-0002` cancelled, owner released the portal copy |
| `data/conversations/x_70000003.yaml` | none, handed to the owner |
| `data/conversations/x_70000004.yaml` | none, flagged |
| `data/conversations/x_70000005.yaml` | `BK-2026-0003` no-show |
| `data/conversations/x_70000006.yaml` | `BK-2026-0004` two guests, one asks for Lin; waiting for the owner, and the customer is told so in words, not `pending_owner` |

- Names, handles, addresses, and `example.com` are invented. Do not contact them.
- Leave `fixture: example` and `mode: dry_run`.

```bash
python3 tools/validate.py examples/tokyo-salon
```
