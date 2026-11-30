# Data model

The owner's workspace holds configuration and records. This repository holds schemas and a fictional example. Do not commit a real workspace.

```text
workspace/
  business.yaml
  inventory.yaml
  faq.yaml
  handoff.yaml
  messages/                 optional full-file overrides of templates/messages
  data/
    bookings/BK-YYYY-NNNN.yaml
    conversations/x_<user id>.yaml
    checks/CHK-YYYYMMDD-NNNN.yaml
    routines.yaml
    setup-status.yaml
    x-sync.yaml
    audit.jsonl
```

`schema_version` is `1` on every file. Schemas are in `config/schemas/`. `python3 tools/validate.py <workspace>` checks the shape, the cross-references, and the hard safety flags.

## business.yaml

Who the shop is, which languages are on, the timezone, the X handle, whether X is connected, approval flags, reminder offsets, and `mode`. `fixture` is `template`, `example`, or `owner`. Only `owner` may become `live`, and only after `YES I UNDERSTAND`, a connected X account, a passed X read test, and `YES GO LIVE`.

`x` holds the X channel settings: `send_mode`, `user_id`, `automated_label`, `dm_requests_from_everyone`, `read_test`, `privacy_policy_url`, `allowed_link_domains`, `poll`, `quiet_hours`, and `limits`. Their meaning and defaults are in `docs/x-channel.md`. `auto_send` cannot go live until `automated_label.status` is `set`.

`data_dir` is a relative path inside the workspace. `notes_for_agent` is for the agent, not a customer-facing fact.

## inventory.yaml

Offerings and sources. See `docs/inventory.md`. Hours here are when a visit may happen.

## faq.yaml

The only prose you may quote as shop fact. `unknown_policy` is `escalate`. Required ids: `access`, `prices`, `payment`, `cancellation`, `languages`, `hours`.

## handoff.yaml

Where the owner is reached and when they answer. Hours here are human-reply hours. They may be longer or shorter than visit hours.

## Booking

`data/bookings/BK-2026-0001.yaml` is the record of one reservation. Status moves in one direction except that a confirmed booking can later become `cancelled`, `completed`, or `no_show`.

| Status | Meaning |
| --- | --- |
| `held_local` | Summary shown. Expires at `hold.expires_at`. Not a promise. |
| `pending_owner` | Customer said YES. Waiting for the owner, or for an external write the owner must approve. |
| `confirmed` | The shop has accepted, and any required external write succeeded. |
| `cancelled` | Customer or shop cancelled. File is kept. |
| `completed` | Owner marked the customer arrived and the visit is over. |
| `no_show` | Grace passed, or the owner marked it. |
| `failed` | External write failed, or the owner rejected it. The customer was told it is not confirmed. |

`external_reservation` says what happened on the outside site. `not_submitted` means you never sent it. `release_status: pending_owner` means the customer cancelled and the site may still list them.

The worked example is `examples/kyoto-kimono/data/bookings/BK-2026-0001.yaml`.

## Conversation

One file per X user. `disclosure_sent` becomes true when the first assistant direct message is stored, and that message must start with the disclosure template. A public reply does not count. Each customer message keeps its X event id in `x_event_id`; an event id that is already stored is never handled again. `last_inbound_message_id` is the newest customer message.

`collected` is the scratch copy of the booking fields. The booking file is the record after a hold exists.

Each history item may carry `channel` (`x_dm` or `x_public`), `x_event_id`, `outbound_id` (assistant messages), `edited_by_owner`, and `no_reply_reason` (customer messages the bot deliberately did not answer).

`outbox` is the send queue and the idempotency record. One item per message part:

| Field | Meaning |
| --- | --- |
| `id` | `out-<customer message id>-<part>`, `out-reminder-<routine id>-1`, or `out-notice-<booking id>-<event>-1`. Never reused. |
| `turn` | Groups the parts of one reply. Only one turn may be open at a time. |
| `in_reply_to` | Customer message ids this turn answers. A customer message is answered by at most one sent turn. |
| `kind` | `reply`, `public_reply`, `reminder`, or `notice`. |
| `status` | `queued`, `sending`, `drafted`, `sent`, `discarded`, `expired`, `failed`, `unknown`, or `superseded`. Open means `queued`, `sending`, `drafted`, or `unknown`. |
| `x_event_id`, `sent_at` | Set from the plugin result or readback once sent. |
| `error` | The X problem type, such as `dm-recipient-not-accepting`. Never the message body. |

A `sent` item appears exactly once in `history` with the same `outbound_id`, holding the text the customer received.

`opt_out`, `reminder_consent`, `moderation`, and `delivery` record the customer's STOP, their agreement to reminders, spam or abuse handling, and whether X can deliver to or read the thread. See `docs/x-channel.md`.

## X sync

`data/x-sync.yaml` is the poll routine's state: channel `status`, `backoff_until` and `backoff_step`, the DM watermark, `mentions_since_id`, the run `lock`, the send counters in `sends`, and `recent_event_ids` (the last 500 handled X event ids). It is created at go-live. A live workspace without it does not validate.

## Availability check

One file per check, written before you announce the result. `evidence` is a quotation of the page, calendar, or the owner's reply. The example check is marked fictional on purpose.

## Routines

`data/routines.yaml` is the ledger of Grok Bot routines. `kind: reminder` points at one booking and one offset; `shifted_for_quiet_hours: true` means it was moved earlier out of `x.quiet_hours`. `kind: no_show_sweep` repeats daily. `kind: x_poll` repeats on an interval of `every_minutes`. `grok_routine_ref` is empty until the routine tool returns an id. An empty ref means it is not actually scheduled.

## Setup status

`data/setup-status.yaml` remembers the gates in `docs/setup.md` so a later session can resume.

## Audit

`data/audit.jsonl` is append-only. One JSON object per line. It is an index of actions, not a second copy of the customer's contact details.

## Overrides

To change wording for one shop, copy the whole locale file from `templates/messages/` into `workspace/messages/` and edit it. Keep every key. The validator accepts the override only when it still has the full key set.

## Retention

Keep bookings through the visit and the no-show window. When a customer asks you to delete their details, delete or blank the name, contact, history text, and outbox `text` in their conversation and in bookings that contain them, within 24 hours, and append an audit action `privacy.deleted` with ids only. Say that you will do it, then do it, then confirm. The owner remains the party responsible for the personal data. See `docs/safety.md`.
