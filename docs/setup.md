# Setup

Read `AGENT.md` first. For a new shop, the first question (`welcome` and `confirm_owner_language`) is sent from `AGENT.md` before you open this file or clone the framework.

Then go one step at a time. Each step below starts with a **Load** line, which is the same list as `read_order.setup_steps` in `framework.yaml`. When you reach a step, read its section here, its prompts in `templates/setup/{owner-language}.yaml`, and the files on its Load line. Do not read ahead. Files from earlier steps stay loaded. Open a schema in `config/schemas/` only when you need a field's exact shape. The walkthroughs in `docs/walkthroughs/` are optional examples, not part of any step.

You may split a long prompt into shorter questions. Do not skip a gate. After each gate, update `data/setup-status.yaml` and its `updated_at`.

## 0. Workspace

Load: this file.

Clone the framework (see `AGENT.md`, **Where files live**). Create the workspace by copying all of `config/templates/` to a private directory: `business.yaml`, `inventory.yaml`, `faq.yaml`, `handoff.yaml`, and `data/` with its `setup-status.yaml`, `routines.yaml`, `audit.jsonl`, and empty folders. Set `fixture: owner` on the copy. Leave `mode: dry_run`. Save the workspace path and the checkout path in Grok Bot's memory.

Replace every value that starts with `TODO:`, and every stand-in that is not marked TODO because its format forbids it: `replace-me` and `example.com` URLs. The validator rejects all of them, and a postal code `000-0000`, in an owner workspace. Never write the Telegram bot token into any workspace file. Optional fields that the template leaves out stay out until the owner gives a real value; never fill one with a stand-in.

Do not copy `examples/` over a real shop. Those folders are fictional and must stay `fixture: example`.

## Gates

| Gate | Done when |
| --- | --- |
| `language` | The owner confirms the setup language and the customer languages. |
| `business_profile` | `description` says what the shop offers, `business.id` is a real slug, and `timezone` and `currency` are set. Name, kind, operator, postal code, and address are optional and never hold this gate. |
| `telegram_bot` | `getMe` works with the `TELEGRAM_BOT_TOKEN` secret, the send mode is chosen, and the owner link passed. Or the owner says `SKIP` and the gate is `skipped_dry_run`. |
| `inventory` | Offerings, hours, and at least one enabled source are filled. Hints are real, not `TODO:`. |
| `faq` | The six required answers are in every customer language, the owner gave the facts, and the owner accepted any translation. |
| `handoff` | The owner chat channel and the human-reply hours are filled. |
| `reminders` | Offsets, grace, no-show marking, and the daily sweep time are confirmed. |
| `safety_ack` | The owner sends the exact text `YES I UNDERSTAND`. |
| `validator` | `python3 tools/validate.py <workspace>` prints `OK`. |
| `go_live` | The owner sends `YES GO LIVE`, both routines are registered, the backlog is drained, and the final readiness validation passes. |

`SKIP` on the Telegram step is allowed. It keeps `telegram.connected` false and `mode` `dry_run`. It does not allow go-live.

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

## 4. Telegram bot

Load: `docs/telegram-channel.md` (**Create the bot**, **The token**, **Verify the bot**, **Bot profile**, **Owner link**, **Share link**, and **Send modes** are what this step uses). For the bot profile, read only `telegram_bot_description`, `telegram_bot_about`, and the `command_` lines from `templates/messages/{locale}.yaml` for each customer language.

Send `explain_telegram`, then `ask_botfather`. The owner creates the bot in their own Telegram app with @BotFather. You never use the owner's personal account.

If the owner says `SKIP`: set `telegram.connected` false, set the gate to `skipped_dry_run`, keep `mode: dry_run`, and go on to step 5.

Then, in this order:

1. Send `ask_bot_token_form` and open Grok Bot's secret request for a secret named exactly `TELEGRAM_BOT_TOKEN`. The owner pastes the token into that secure form, not into the chat. Never ask for it in chat, never echo it, and never write it to a file or to Grok Bot's memory. If the owner pastes it in chat anyway, do not repeat it; ask them to `/revoke` it in BotFather and save the new one in the form.
2. On `DONE`, run `python3 tools/telegram_api.py getMe` from the checkout. On success set `telegram.bot_username`, `telegram.bot_id`, `telegram.connected: true`, and `telegram.verified_at`, append `telegram.verified`, and send `confirm_bot_verified`. Then check `getWebhookInfo` and clear a webhook with the owner's OK. On 401 or a missing variable, help the owner save the secret again.
3. Send `ask_bot_profile`. On `YES`, set the description, about text, and commands as **Bot profile** describes, and record `telegram.profile`. `NOT NOW` leaves it for later; it does not block go-live.
4. Send `ask_send_mode`. `OWNER` sets `telegram.send_mode: owner_approves_each`. `AUTO` sets `auto_send`. Explain that in `OWNER` mode drafts wait for `SEND`, so replies are only as fast as the owner.
5. Make a one-time code and send `ask_owner_link`, as **Owner link** describes. With the owner’s approval to drain pending pages, run the pairing scan in **Owner link**. On one verified match set `telegram.owner_user_id` and `telegram.owner_link` and append `telegram.owner_linked`. Offer a `telegram_owner` channel in `handoff.yaml` (step 7) so notifications and drafts also reach the owner's phone.
6. Send `explain_share_link` with `{share_link}` set to `https://t.me/<bot username>`.
7. Keep `telegram.poll`, `telegram.quiet_hours`, and `telegram.limits` at the template defaults unless the owner asks. Explain that replies arrive within about `poll.interval_minutes`, slower during quiet hours, and that each poll uses Grok Bot usage. The Bot API itself is free.

Set the gate to `done` when `getMe` passed, the send mode is recorded, and the owner link is `linked`.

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
- add `telegram_owner` (the owner's private chat with the bot, only after the owner link passed), `email`, or `phone` only when the owner wants one. Owner commands are accepted from `telegram.owner_user_id` whether or not this channel is listed; the channel only adds copies of notifications and drafts. Email gets a copy only if Grok Bot has a mail connector that can send. Phone is for the owner's records; you cannot call
- human-reply hours, which may differ from visit hours
- `inside_hours_wait_minutes`
- `outside_hours_expectation` in the owner language and every customer language
- `pause_ai: true`
- owner commands that include `APPROVE`, `REJECT`, `RELEASE`, `ARRIVED`, `NO-SHOW`, `PAUSE`, `SEND`, `DISCARD`, and `SAY`. The owner may add words in their language

Tell the owner that commands work in their chat with you and in their own Telegram chat with the bot, never when a customer types them. A conversation can be named by its id (`tg:123…`) or by the customer's `@username` when they have one. The owner answers a customer personally with `SAY <conversation id> <message>`, because nobody can type as the bot in the Telegram app.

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

Load: `docs/runtime.md` (**Telegram poll routine** and **Daily sweep**), plus **Inbound discovery** in `docs/telegram-channel.md`.

Send `go_live_question` only when `language`, `business_profile`, `inventory`, `faq`, `handoff`, `reminders`, `safety_ack`, and `validator` are `done`, and `telegram_bot` is `done`. A skipped Telegram step cannot go live: go back to step 4 first. `telegram.connected` must be true and the owner link `linked`. Never send it for `fixture: example` or `fixture: template`.

Explain that activation skips all updates already waiting at the cutoff. Only the exact message `YES GO LIVE` authorizes this drain and sets `go_live.approved` true, `go_live.phrase` to `YES GO LIVE`, and `go_live.at` to the timestamp. Keep `mode: dry_run` through the following steps.

1. Register one `telegram_poll` routine and one daily `no_show_sweep` routine with the instructions in `docs/runtime.md`. Record their actual `grok_routine_ref` values in `data/routines.yaml`. On resume, reuse and check any registration already recorded.
2. Check `getWebhookInfo` and clear any webhook with the owner’s OK. From the checkout, run `python3 tools/telegram_api.py --workspace <workspace> --setup-drain getUpdates '{}'`. It reads through the first short page, passing the newest update id plus one as the offset for each next page. Continue only on exit 0. Tell the owner how many updates were waiting.
3. Initialize `data/telegram-sync.yaml` with the shape below. Keep the empty journal from the template. Use the reported `activation_cutoff_at` for the drain time and set both cursor ids to the drain's reported `last_update_id` (0 for an empty backlog). The first live poll confirms the final page using that cursor, and skips any later-arriving message dated at or before the cutoff.

   ```yaml
   schema_version: 1
   status: ok
   updated_at: "TIMESTAMP"
   activation_cutoff_at: "TIMESTAMP"
   activation_cutoff_update_id: 0
   last_update_id: 0
   last_update_received_at: ""
   last_poll_started_at: ""
   last_poll_finished_at: ""
   webhook_cleared_at: ""
   owner_paused: false
   poll_caught_up: false
   backoff_until: ""
   backoff_step: 0
   lock:
     holder: ""
     acquired_at: ""
     expires_at: ""
     send_count: 0
   sends:
     day: ""
     count_day: 0
     last_sent_at: ""
   recent_update_ids: []
   ```

4. Set the `go_live` gate to `done` for the readiness check. Run `python3 tools/telegram_state.py --workspace <workspace> activate`. Under the workspace lock, it runs the same live checks as `python3 tools/validate.py --ready <workspace>` while the file is still dry. After validation passes, it refreshes the cutoff timestamp and writes `mode: live` as the final change. It then prints `OK`.
5. If activation fails, keep dry run. Mark the `go_live` gate `blocked` and reset the approval fields so the owner can authorize activation again after the problem is fixed.

Inbound Telegram messages reach you when the poll routine runs. Telegram keeps unread updates for about a day, so a longer interruption can lose messages.

Tell the owner how to pause and resume automated customer replies: `PAUSE ALL` in the owner chat, and `RELEASE ALL` to resume. Give them the share link again so they can publish it.

Per-booking reminders are created later, when a booking becomes `confirmed`.

## Resume

If `mode: dry_run` with `go_live` marked `done`, activation was interrupted. Return to step 11 and rerun the drain and readiness check before enabling live mode. If `data/setup-status.yaml` exists, continue at the first gate that is `not_started` or `blocked`. Do not ask finished questions again unless a required value is missing. An absent shop name, operator, kind, or location is not missing. A `skipped_dry_run` Telegram gate is revisited before go-live. If `fixture` is `example`, do not resume toward go-live: explain that the folder is a fictional dry run and offer to start a real workspace from `config/templates/`.
