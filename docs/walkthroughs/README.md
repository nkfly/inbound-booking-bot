# Walkthroughs

These are dry runs of the framework by an agent that started from `AGENT.md` alone, as Grok Bot would. Read them when the rules leave you unsure what a real exchange looks like. The rules in `docs/` win over anything here.

| Walkthrough | Workspace | Shows |
| --- | --- | --- |
| [tokyo-salon.md](tokyo-salon.md) | `examples/tokyo-salon/` | Full setup for a new owner who writes 繁體中文, English-only customers, a salon portal the agent may only read, two named stylists, six customer threads |
| [kyoto-kimono.md](kyoto-kimono.md) | `examples/kyoto-kimono/` | Finding an existing workspace, then five customer threads in three languages plus Korean, and a public mention that ends in STOP |

Both workspaces are fictional and pass `python3 tools/validate.py`. Nothing in them was sent to anyone.

## Scenarios covered

| Scenario | Where |
| --- | --- |
| FAQ question, several in one message | salon 1, kimono 2 |
| Booking with owner approval | salon 1, 2, 5, 6; kimono 1, 3, 5 |
| Group that needs one unit per guest, named stylist (指名) | salon 6 |
| Group past `party_size_max`, offered to the owner | salon 6 |
| Booking summary with Japanese labels | kimono 5 |
| Asking for a booking's status, answered with localized status text | salon 6, kimono 5 |
| Closed day, unavailable with alternatives | salon 2 |
| Unavailable with no alternatives | kimono 5 |
| Handoff to a person, then release | salon 3, kimono 5 |
| Reminder answered, unanswered, answered with a cancel | salon 1, 5, 2; kimono 3 |
| Cancellation and releasing the booking-site copy | salon 2, kimono 3 |
| Late notice and arrival | salon 1 |
| No-show confirmed by the owner | salon 5 |
| Language the shop did not enable | salon 3 (Japanese), kimono 4 (Korean) |
| Card number in chat | kimono 2 |
| Off-topic, prompt injection, customer typing an owner command | kimono 4 |
| Abusive first message | salon 4 |
| Owner approves each X draft before it is sent | salon 1 to 5, kimono 1 and 6 |
| Public mention gets the fixed `public_reply`, then a DM | kimono 6 |
| Customer sends STOP | kimono 6 |
| Public replies off: mentions are not read | salon setup |

## What the dry runs changed

Each **Gap** note in the walkthroughs is one of these. All are fixed in the docs, templates, schemas, or validator unless marked otherwise.

Setup:

- Clone the repository first, and save the checkout and workspace paths in memory so later sessions and routines find them (`AGENT.md`).
- Resume an existing workspace instead of starting over. Never take an example workspace toward go-live. Return to a skipped X gate before go-live.
- The template now includes the setup-status, routines, and audit ledgers.
- New setup prompts: `ask_customer_languages`, `ask_public_replies`, and `confirm_translations`. `ask_business_identity` now asks only what the shop offers (`description`); name, operator type, postal code, and address are optional. `welcome` is now used.
- The validator rejects the template's stand-in values in an owner workspace.
- FAQ answers may be translated by the agent with the owner's approval; the original stays.
- `unit_kind: staff`; a party shares one unit unless the offering sets `units_per_guest`.
- Symbol-only availability pages; every cell of a long visit must be free.
- A `handoff` source always waits for the owner, who is told to add the booking to their own system.
- `grok_chat` is the required owner channel.
- `auto_mark_no_show` defaults to false; the daily sweep has an instruction.
- Rehearsals use a copy of the workspace.

Runtime:

- Read the runtime docs once per session, not per message.
- Free connecting words are allowed; place and price lines are quoted exactly.
- Unsupported languages and Simplified Chinese have rules. `detected_language` may record any language.
- Confirm phrases count only as a whole message. YES to a reminder counts.
- A price question is not a cancellation-policy question.
- FAQ answers during a pending confirmation; several answers in one reply.
- Accepting the `faq_unknown` offer is a handoff.
- Off-topic, prompt injection, and abuse: `outside_scope` and flagged threads.
- Late and arrival messages are relayed to the owner.
- `unavailable_no_alternatives`, `booking_rejected`.
- Expired holds stop blocking slots.
- `RELEASE <booking id>` and `APPROVE` on a cancelled booking settle the site copy.
- Commands accept `@handle`.
- A cancellation is never refused, and its remaining reminder routines are cancelled.
- No-reply is judged by the next reminder. Reminder routines check for a paused thread.
- Arrived visits are completed by the sweep.
- Redaction tokens for payment data, abuse, and deleted personal data.

X channel, added by the X hardening change after these dry runs and applied to both workspaces:

- Setup asks for the send mode (`ask_x_send_mode`), the Automated label, open message requests, and a read test from the owner's personal account, which becomes an `x_dm` owner channel with `x_user_id`.
- Messages arrive through the `x_poll` routine; go-live creates `data/x-sync.yaml` and registers the poll.
- Every outbound message is an outbox item first. In `owner_approves_each` mode it is a draft the owner sends, and it counts as sent only after the poll sees it.
- The first direct message names the shop's AI assistant and says how to STOP. `confirm_details` and `reminder` mention STOP, and reminders need `reminder_consent`.
- A public mention only ever gets `public_reply`, which replaces the older "please DM us" template.
- Flagged threads also set `moderation.status`; `owner_flagged_thread` says the agent did not block or report.

Fixed after a later end-to-end dry run, and applied to both workspaces:

- Setup reads three files (`read_order.setup`) and two prompts before the first question, instead of about 900 lines. Each later step loads its own files (`read_order.setup_steps`), and the validator keeps the two lists, `docs/setup.md`, and the old coverage in sync.
- `{summary}` is built from `summary_` lines in every catalog, so a Japanese or 繁體中文 reader sees their own labels, never "When:" or "Party:".
- Every booking status and conversation state a customer may hear has a `status_` text. Hard rule 10 and **Customer-facing text** in `docs/runtime.md` forbid showing internal values such as `pending_owner`, and the validator rejects a stored reply that does.
- `units_per_guest` and `resource_options` let the bot book a group that needs one unit per guest, and a named stylist or room, inside the configured limits. `party_size_over_limit` and `resource_option_unknown` hand anything past them to the owner.

Still open:

- Who is on duty on a given day is not in `inventory.yaml`; the source's per-stylist view decides.
