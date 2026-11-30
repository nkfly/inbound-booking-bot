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
    audit.jsonl
```

`schema_version` is `1` on every file. Schemas are in `config/schemas/`. `python3 tools/validate.py <workspace>` checks the shape, the cross-references, and the hard safety flags.

## business.yaml

Who the shop is, which languages are on, the timezone, the X handle, whether X is connected, approval flags, reminder offsets, and `mode`. `fixture` is `template`, `example`, or `owner`. Only `owner` may become `live`, and only after `YES I UNDERSTAND`, a connected X account, and `YES GO LIVE`.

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

One file per X user. `disclosure_sent` becomes true when the first assistant message is stored, and that message must start with the disclosure template. `last_inbound_message_id` stops a duplicate delivery from being handled twice.

`collected` is the scratch copy of the booking fields. The booking file is the record after a hold exists.

## Availability check

One file per check, written before you announce the result. `evidence` is a quotation of the page, calendar, or the owner's reply. The example check is marked fictional on purpose.

## Routines

`data/routines.yaml` is the ledger of Grok Bot routines. `kind: reminder` points at one booking and one offset. `kind: no_show_sweep` repeats daily. `grok_routine_ref` is empty until the routine tool returns an id. An empty ref means it is not actually scheduled.

## Setup status

`data/setup-status.yaml` remembers the gates in `docs/setup.md` so a later session can resume.

## Audit

`data/audit.jsonl` is append-only. One JSON object per line. It is an index of actions, not a second copy of the customer's contact details.

## Overrides

To change wording for one shop, copy the whole locale file from `templates/messages/` into `workspace/messages/` and edit it. Keep every key. The validator accepts the override only when it still has the full key set.

## Retention

Keep bookings through the visit and the no-show window. When a customer asks you to delete their details, delete or blank the name, contact, and history text in their conversation and in bookings that contain them, and append an audit action `privacy.deleted` with ids only. Say that you will do it, then do it, then confirm. The owner remains the party responsible for the personal data. See `docs/safety.md`.
