# Setup

Read `AGENT.md` first. For a new shop, the first question (`welcome` and `confirm_owner_language`) is sent from `AGENT.md` before you open this file or clone the framework.

Then go one step at a time. Each step below starts with a **Load** line, which is the same list as `read_order.setup_steps` in `framework.yaml`. When you reach a step, read its section here, its prompts in `templates/setup/{owner-language}.yaml`, and the files on its Load line. Do not read ahead. Files from earlier steps stay loaded. Open a schema in `config/schemas/` only when you need a field's exact shape. The walkthroughs in `docs/walkthroughs/` are optional examples, not part of any step.

You may split a long prompt into shorter questions. Do not skip a gate. After each gate, update `data/setup-status.yaml` and its `updated_at`.

## 0. Workspace

Load: this file.

Clone the framework (see `AGENT.md`, **Where files live**). Create the workspace by copying all of `config/templates/` to a private directory: `business.yaml`, `inventory.yaml`, `faq.yaml`, `handoff.yaml`, and `data/` with its `setup-status.yaml`, `routines.yaml`, `audit.jsonl`, and empty folders. Set `fixture: owner` on the copy. Leave `mode: dry_run`. Save the workspace path and the checkout path in Grok Bot's memory.

Replace every value that starts with `TODO:`, and every stand-in that is not marked TODO because its format forbids it: `replace-me`, `@replace_me`, and `example.com` URLs. The validator rejects all of them, and a postal code `000-0000`, in an owner workspace. Optional fields that the template leaves out stay out until the owner gives a real value; never fill one with a stand-in.

Do not copy `examples/` over a real shop. Those folders are fictional and must stay `fixture: example`.

## Gates

| Gate | Done when |
| --- | --- |
| `language` | The owner confirms the setup language and the customer languages. |
| `business_profile` | `description` says what the shop offers, `business.id` is a real slug, and `timezone` and `currency` are set. Name, kind, operator, postal code, and address are optional and never hold this gate. |
| `x_connector` | The connector shows the shop account, the send mode is chosen, and the read test passed. Or the owner says `SKIP` and the gate is `skipped_dry_run`. |
| `inventory` | Offerings, hours, and at least one enabled source are filled. Hints are real, not `TODO:`. |
| `faq` | The six required answers are in every customer language, the owner gave the facts, and the owner accepted any translation. |
| `handoff` | The owner chat channel and the human-reply hours are filled. |
| `reminders` | Offsets, grace, no-show marking, and the daily sweep time are confirmed. |
| `safety_ack` | The owner sends the exact text `YES I UNDERSTAND`. |
| `validator` | `python3 tools/validate.py <workspace>` prints `OK`. |
| `go_live` | The owner sends the exact text `YES GO LIVE` after the rows above are done. |

`SKIP` on X is allowed. It keeps `x.connected` false and `mode` `dry_run`. It does not allow go-live.

A gate that cannot finish, such as an FAQ answer the owner does not know yet, is `blocked`. Move on to the next gate and come back later.

## 1. Language

Load: `templates/messages/index.yaml`, for the customer locales you can offer.

The entry step in `AGENT.md` already sent `welcome` and `confirm_owner_language`. On YES, set `languages.owner`. If the owner answers in or asks for another catalog language, send `confirm_owner_language` again in that language. If they ask for a language with no catalog, say which ones exist and continue in English.

Then send `ask_customer_languages`. Write `languages.customers` and `languages.customer_default` from the answer. The defaults are `en`, `ja`, and `zh-TW`, with `customer_default: en`. The owner's language does not have to be a customer language. Owner notifications always use `languages.owner`, so that locale must have a catalog.

## 2. What this is

Load: nothing new.

Send `explain_scope`, then `explain_phase_boundary`. Answer questions from this repo. Do not promise deposits, card holds, or gift cards. Point to `docs/roadmap.md` if they ask.

## 3. Business profile

Load: `config/templates/business.yaml` (the copy is already in the workspace).

Send `ask_business_identity`. It asks only what the shop offers. Write `business.yaml`:

- `description`: one sentence about the services, from the owner's answer. Read it back. This is the only required answer in this step
- `business.id`: a lowercase slug you make yourself from the services (`hair-salon`) or a generic one (`shop`). Do not ask the owner for it
- `timezone`: `Asia/Tokyo` unless the owner names another real zone
- `currency`: `JPY`

Do not ask for a shop name, legal or trade name, kind of business, sole proprietor or company, postal code, address, public area, or meeting point. You may say once that these can be added later. If the owner volunteers any of them, now or later, write it:

- `display_name`, `legal_name`, `kind`, `operator.role`
- a `location` block with `country: JP`, plus `postal_code`, `address`, `public_area`, or `meeting_point` as given. Write `location` only when the owner gave at least one of these; never invent an address or postal code
- `address` and `meeting_point` only if the customer may see them; otherwise put the private detail in `notes_for_agent`. Customers are told the place through FAQ `access`, which exists in their language and is written in step 6, not here

Leave every field the owner did not give out of the file. Do not write `TODO:` or a made-up value for it. The gate is `done` once `description` is filled.

## 4. X account

Load: `docs/x-channel.md` (**Connect the account**, **Account settings the owner sets**, **Send modes**, and **Human handoff on X** are what this step uses). For the profile bio, read only the `x_profile_bio` line from `templates/messages/{locale}.yaml` for each customer language.

Send `explain_x_permissions`, `explain_x_not_needed`, then `ask_x_connect`.

Use Grok Bot's X connector. The owner signs in on X's screen. Never ask for the X password, and never put a token in a yaml file.

When the connector reports the shop account:

- set `x.handle` and `business.x_handle` to that exact handle, and `x.user_id` to its numeric id
- set `x.connected` true

If the owner says `SKIP`:

- set `x.connected` false
- set the gate to `skipped_dry_run`
- keep `mode: dry_run`

Send `ask_public_replies`. `PUBLIC` sets `x.accept_public_replies` true. `DM ONLY` sets it false. `x.accept_dms` stays true for a shop that wants customers. `safety.move_personal_details_to_dm` stays true whenever public replies are on. Tell the owner that public replies are always the fixed `public_reply` text asking the person to DM.

Then, in this order:

1. Send `ask_x_send_mode`. `OWNER` sets `x.send_mode: owner_approves_each`. `AUTO` sets `auto_send` only if the owner confirms their Grok Bot settings send X messages without drafts; otherwise keep `owner_approves_each` and say why.
2. Send `explain_x_automated_label`. Offer the `x_profile_bio` line in the customer languages, with `{managing_handle}` filled. `DONE @handle` sets `x.automated_label.status: set` and `managing_handle`. `NOT NOW` sets `not_set`; that is allowed for `owner_approves_each` but blocks go-live for `auto_send`. Ask for a privacy policy URL if the shop has one, and set `x.privacy_policy_url`.
3. Send `ask_x_dm_settings`. Set `x.dm_requests_from_everyone` from the answer. If the owner keeps requests closed, say that customers who do not follow the shop may be unable to write.
4. Send `ask_x_read_test`. When the owner says they sent it, read the shop's DMs with the plugin, once. Do not reply. If you find the message as readable text, set `x.read_test` to `passed` with the time, put the sender's numeric id in `handoff.yaml` as `x_user_id` on the `x_dm` channel, adding that channel with the sender's handle as `target` if there is none, and append `x.read_test`. Otherwise set `failed`, describe what you saw, and help the owner fix it (plugin scopes, credits, or encrypted Chat).
5. Keep `x.poll`, `x.quiet_hours`, and `x.limits` at the template defaults unless the owner asks. Explain that replies arrive within about `poll.interval_minutes`, slower during quiet hours, and that each poll uses Grok Bot usage and X API credits.

Set the gate to `done` when the account is connected, the send mode is recorded, and the read test passed.

## 5. Inventory

Load: `docs/inventory.md` and `docs/playbooks/index.md`. Read the one playbook you choose, not all of them.

Send `ask_offerings`, `ask_hours`, `ask_inventory_source`, `ask_browser_hints`, and `ask_approval_policy`.

Write `inventory.yaml`:

- `local_store_is_source_of_truth` stays false
- one block per offering with its resource pool (`resource_id`, `unit_kind`, `units_available`), duration, buffer, `party_size_min` and `party_size_max`, the five required customer fields, and `special_requests`. Use `unit_kind: staff` for stylists and instructors
- group size: by default the whole party shares one unit (one dressing room for three friends). When each guest needs their own stylist, seat, or guide, set `units_per_guest: 1`. Then `party_size_max` × `units_per_guest` must fit in `units_available`; a salon with two stylists takes groups of up to two
- named units: when customers may ask for a particular stylist (指名) or room, list each one in `resource_options` with a stable `id` and a public `name` in every customer language and the owner language. Write no more options than `units_available`. Ask how the source shows one named unit free, and how it shows several units free at the same time, and put both in the check hints
- anything past these limits (a bigger group, a name not in `resource_options`, a time no unit can cover) is a handoff to the owner, so set the limits to what the bot may book on its own
- weekly hours, grid, and closed dates. Irregular closures ("third Tuesday") are listed as dates; ask for the next three months
- one or more sources. The default check method is `computer_use`. Also allowed: `api`, `google_calendar`, and `owner` when there is no page
- each source's `playbook`, chosen from `docs/playbooks/index.md` by the system the page runs on; use `docs/playbooks/unknown-website.md` when none matches. The playbook can forbid browser checks or writes (SALON BOARD without Recruit authorization means `check.method: owner`), and its first-run verification with the owner comes before the first live check
- the book method. Use `computer_use` or `api` only when the agent may submit that site with the shop's own signed-in session. When the page is a portal the customer would normally book through, or the owner enters bookings in their own admin screen, use `book.method: handoff`. A `handoff` booking always waits for the owner, even after `AUTO`
- hints that say how to see a free slot and what not to click
- `safety.require_owner_approval_before_external_booking` and `require_owner_approval_before_external_cancel` true unless the owner replies `AUTO`. Record `AUTO` in `notes_for_agent` so the choice is visible. Still stop on payment forms.

`KEEP` leaves both approval flags true.

## 6. FAQ

Load: `config/templates/faq.yaml`.

Send `ask_faq`. Write `faq.yaml` with `unknown_policy: escalate` and these ids: `access`, `prices`, `payment`, `cancellation`, `languages`, `hours`. Add `included`, `contact`, and `no_show` when the owner has words for them.

Every enabled customer language needs an answer. The owner supplies the facts, usually in their own language. You may translate. A translation copies every number, price, time, and date exactly and adds nothing. Keep the owner's original under their language key even when that language is not a customer language. Then send `confirm_translations` with `{languages}` set to the labels you translated into. Only the owner's YES or correction finishes the gate.

The `payment` answer must tell the customer not to send card numbers in chat. Do not draft a price or a fee the owner did not say. If they do not know, leave the gate blocked and do not invent the sentence. Read **Cancellation fees** in `docs/safety.md` before you help with `cancellation`. A customer can always cancel; the answer may ask for notice but must not say a cancellation will be refused.

## 7. Handoff

Load: `config/templates/handoff.yaml`.

Send `ask_handoff`. Write `handoff.yaml`:

- `channels` starts with `type: grok_chat`. Owner notifications always go there, and owner commands are accepted there
- add `x_dm`, `email`, or `phone` only when the owner gives one. Commands are also accepted from the exact `x_dm` handle. Email gets a copy only if Grok Bot has a mail connector that can send. Phone is for the owner's records; you cannot call
- human-reply hours, which may differ from visit hours
- `inside_hours_wait_minutes`
- `outside_hours_expectation` in the owner language and every customer language
- `pause_ai: true`
- owner commands that include `APPROVE`, `REJECT`, `RELEASE`, `ARRIVED`, `NO-SHOW`, and `PAUSE`. The owner may add words in their language

Tell the owner that commands work in their chat with you, not when a customer types them. A conversation can be named by its id (`x:123…`) or by the customer's `@handle`.

## 8. Reminders

Load: nothing new.

Send `ask_reminder_offsets`. Defaults are `24h` and `2h`, grace `30m`, sweep `21:00`, `no_reply_notifies_owner: true`, and `auto_mark_no_show: false`. `AUTO-NO-SHOW` sets `auto_mark_no_show: true`. A no-reply does not cancel the booking. Pick a sweep time after the latest closing time plus the grace, or the sweep will look at today's last visits tomorrow. Write the chosen values into `business.reminders`.

## 9. Safety acknowledgement

Load: `docs/safety.md`, all of it.

Send `safety_summary`. Only the exact message `YES I UNDERSTAND` sets:

```yaml
safety_ack:
  recorded: true
  phrase: "YES I UNDERSTAND"
  at: "TIMESTAMP"
```

Use an ISO timestamp with the business offset, such as `2026-11-30T18:00:00+09:00`. A paraphrase does not count. Ask them to send the exact token. Set the gate to `done` only after that.

## 10. Validator

Load: `docs/data-model.md`, the sections for the files the validator reports.

Run, from the framework checkout:

```bash
python3 tools/validate.py <workspace>
```

Fix every reported line. Do not hand-edit the validator to hide an error. When it prints `OK`, set the `validator` gate to `done` and send `files_written` and `dry_run_next`.

### Rehearsal

Read `docs/runtime.md` before you start a rehearsal. To role-play customers before go-live, copy the workspace to a sibling folder such as `<workspace>-rehearsal`, set `fixture: example` on the copy, say in its `notes_for_agent` that it is fictional, and write role-play records there with `fictional_sample: true` (audit lines get `"sample": true`). Never write role-play bookings into the owner workspace: they would take booking ids and block slots in the local preflight. Delete the rehearsal copy when the owner is done.

## 11. Go live

Load: `docs/runtime.md` (**X poll routine** and **Daily sweep**), plus **Inbound discovery** in `docs/x-channel.md`.

Send `go_live_question` only when `language`, `business_profile`, `inventory`, `faq`, `handoff`, `reminders`, `safety_ack`, and `validator` are `done`, and `x_connector` is `done`. A skipped X connection cannot go live: go back to step 4 first. `x.connected` must be true. Never send it for `fixture: example` or `fixture: template`.

Only the exact message `YES GO LIVE` sets `go_live.approved` true, `go_live.phrase` to `YES GO LIVE`, and `go_live.at` to the timestamp. Then set `mode: live` and the `go_live` gate to `done`.

Next, before the validator runs again:

1. Create `data/x-sync.yaml` with `status: ok`, empty cursors, an empty lock, zero counters, and no event ids. Set the DM watermark to the newest DM event that exists now and add that id to `recent_event_ids`, so old conversations are not answered as new. Tell the owner that messages from before go-live are theirs to answer.
2. Register the `x_poll` routine with the instruction in `docs/runtime.md` and store it in `data/routines.yaml` with its `grok_routine_ref`.
3. Register one daily Grok Bot routine for the sweep, using the instruction in **Daily sweep** in `docs/runtime.md`. Store it in `data/routines.yaml` with `kind: no_show_sweep`.

Then run the validator. A live workspace without a scheduled poll routine does not pass. If the routine tool fails, say so, set `mode` back to `dry_run`, and do not claim the routine exists. Inbound X messages reach you only through the poll routine (`docs/x-channel.md`); until it runs, the shop is not answering customers, so tell the owner plainly.

Tell the owner how to stop everything: `PAUSE ALL` in the owner chat, and `RELEASE ALL` to resume.

Per-booking reminders are created later, when a booking becomes `confirmed`.

## Resume

If `data/setup-status.yaml` exists, continue at the first gate that is `not_started` or `blocked`. Do not ask finished questions again unless a required value is missing. An absent shop name, operator, kind, or location is not missing. A `skipped_dry_run` X gate is revisited before go-live. If `fixture` is `example`, do not resume toward go-live: explain that the folder is a fictional dry run and offer to start a real workspace from `config/templates/`.
