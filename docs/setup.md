# Setup

Read `AGENT.md` first. This file is the setup procedure. Say the prompts in `templates/setup/{owner-language}.yaml`. You may split a long prompt into shorter questions. Do not skip a gate. After each gate, update `data/setup-status.yaml`.

Create the workspace by copying `config/templates/` to a private directory. Copy `business.yaml`, `inventory.yaml`, `faq.yaml`, `handoff.yaml`, and the empty `data/` folders. Set `fixture: owner` on the copy. Leave `mode: dry_run`. Replace every value that starts with `TODO:`.

Do not copy `examples/kyoto-kimono/` over a real shop. That folder is fictional and must stay `fixture: example`.

## Gates

| Gate | Done when |
| --- | --- |
| `language` | The owner confirms the setup language. |
| `business_profile` | Name, kind, operator role, public location, and timezone are filled. |
| `x_connector` | The connector shows the shop account, or the owner says `SKIP` and the gate is `skipped_dry_run`. |
| `inventory` | Offerings, hours, and at least one enabled source are filled. Hints are real, not `TODO:`. |
| `faq` | The six required answers are in every customer language and are the owner's words. |
| `handoff` | At least one channel and the human-reply hours are filled. |
| `reminders` | Offsets, grace, and the daily sweep time are confirmed. |
| `safety_ack` | The owner sends the exact text `YES I UNDERSTAND`. |
| `validator` | `python3 tools/validate.py <workspace>` prints `OK`. |
| `go_live` | The owner sends the exact text `YES GO LIVE` after the rows above are done. |

`SKIP` on X is allowed. It keeps `x.connected` false and `mode` `dry_run`. It does not allow go-live.

## 1. Language

Detect the owner's language the same way `docs/runtime.md` detects a customer, limited to catalog locales. Send `confirm_owner_language` with `{language_label}` set to that catalog's `label`. On YES, set `languages.owner`. Customer languages default to `en`, `ja`, and `zh-TW`, and `customer_default` defaults to `en`. The owner may remove a customer language. Do not remove the owner's language from the catalogs; owner notifications use it.

## 2. What this is

Send `explain_scope`, then `explain_phase_boundary`. Answer questions from this repo. Do not promise deposits, card holds, or gift cards. Point to `docs/roadmap.md` if they ask.

## 3. Business profile

Send `ask_business_identity`. Write `business.yaml`:

- `business.id`: lowercase slug
- `display_name`, `legal_name`, `kind`, `operator.role`
- `location.country` is `JP`
- `address` and `meeting_point` only if the customer may see them; otherwise put the private detail in `notes_for_agent` and keep the public fields vague
- `timezone`: `Asia/Tokyo` unless the owner names another real zone
- `currency`: `JPY`

## 4. X account

Read `docs/x-channel.md`. Send `explain_x_permissions`, `explain_x_not_needed`, then `ask_x_connect`.

Use Grok Bot's X connector. The owner signs in on X's screen. Never ask for the X password, and never put a token in a yaml file.

When the connector reports the shop account:

- set `x.handle` and `business.x_handle` to that exact handle
- set `x.connected` true
- set the gate to `done`

If the owner says `SKIP`:

- set `x.connected` false
- set the gate to `skipped_dry_run`
- keep `mode: dry_run`

Ask whether public replies are wanted. Set `x.accept_public_replies` from that answer. `x.accept_dms` stays true for a shop that wants customers. `safety.move_personal_details_to_dm` stays true whenever public replies are on.

## 5. Inventory

Read `docs/inventory.md`. Send `ask_offerings`, `ask_hours`, `ask_inventory_source`, `ask_browser_hints`, and `ask_approval_policy`.

Write `inventory.yaml`:

- `local_store_is_source_of_truth` stays false
- one block per bookable offering, including unit kind, `resource_id`, `units_available`, duration, buffer, party size, and the five required customer fields plus `special_requests`
- weekly hours, grid, and closed dates
- one or more sources. The default check method is `computer_use`. Also allowed: `api`, `google_calendar`, and `owner` when there is no page
- hints that say how to see a free slot and what not to click
- `safety.require_owner_approval_before_external_booking` and `require_owner_approval_before_external_cancel` true unless the owner replies `AUTO`. Record `AUTO` in `notes_for_agent` so the choice is visible. Still stop on payment forms.

`KEEP` leaves both approval flags true.

## 6. FAQ

Send `ask_faq`. Write `faq.yaml` with `unknown_policy: escalate` and these ids: `access`, `prices`, `payment`, `cancellation`, `languages`, `hours`. Add `included`, `contact`, and `no_show` when the owner has words for them.

Every enabled customer language needs an answer. The `payment` answer must tell the customer not to send card numbers in chat. Do not draft a price or a fee the owner did not say. If they do not know, leave the gate blocked and do not invent the sentence.

## 7. Handoff

Send `ask_handoff`. Write `handoff.yaml`:

- at least one of `x_dm`, `email`, or `phone`
- human-reply hours, which may differ from visit hours
- `inside_hours_wait_minutes`
- `outside_hours_expectation` in the owner language and every customer language
- `pause_ai: true`
- owner commands that include `APPROVE`, `REJECT`, `RELEASE`, `ARRIVED`, `NO-SHOW`, and `PAUSE`

Tell the owner that commands work in their chat with you, not when a customer types them.

## 8. Reminders

Send `ask_reminder_offsets`. Defaults are `24h` and `2h`, grace `30m`, sweep `21:00`, and `no_reply_notifies_owner: true`. A no-reply does not cancel the booking. Write the chosen values into `business.reminders`.

## 9. Safety acknowledgement

Send `safety_summary`. Only the exact message `YES I UNDERSTAND` sets:

```yaml
safety_ack:
  recorded: true
  phrase: "YES I UNDERSTAND"
  at: "TIMESTAMP"
```

Use an ISO timestamp with the business offset, such as `2026-11-30T18:00:00+09:00`. A paraphrase does not count. Ask them to send the exact token. Set the gate to `done` only after that.

## 10. Validator

Run:

```bash
python3 tools/validate.py <workspace>
```

Fix every reported line. Do not hand-edit the validator to hide an error. When it prints `OK`, set the `validator` gate to `done` and send `files_written` and `dry_run_next`.

## 11. Go live

Send `go_live_question` only when `language`, `business_profile`, `inventory`, `faq`, `handoff`, `reminders`, `safety_ack`, and `validator` are `done`, and `x_connector` is `done`. A skipped X connection cannot go live. `x.connected` must be true.

Only the exact message `YES GO LIVE` sets `go_live.approved` true, `go_live.phrase` to `YES GO LIVE`, and `go_live.at` to the timestamp. Then set `mode: live` and the `go_live` gate to `done`. Run the validator again.

After it passes, register one daily Grok Bot routine for the no-show sweep. The routine's instruction must point at `docs/runtime.md` and this workspace, and it must refuse to run when `mode` is not `live`. Store it in `data/routines.yaml`. If the routine tool fails, say so. Do not claim the sweep exists.

Per-booking reminders are created later, when a booking becomes `confirmed`.

## Resume

If `data/setup-status.yaml` exists, continue at the first gate that is not `done` or `skipped_dry_run`. Do not ask finished questions again unless a value is missing.
