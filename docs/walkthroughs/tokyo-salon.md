# Walkthrough for the Tokyo salon

[Komorebi Hair Ebisu](../../examples/tokyo-salon/README.md) is a fictional two-chair salon. Lin runs it in 繁體中文 and serves customers in English through the bot. The setup below illustrates the real owner workflow. The checked-in workspace stays in `dry_run` with `fixture: example`, a fictional bot identity, `telegram.connected: false`, an unlinked owner, `telegram_bot: skipped_dry_run`, and `go_live: not_started`.

## Setup

### Workspace, language, and business profile

Starting from `AGENT.md`, the agent locates or clones the framework, checks for an existing workspace, copies `config/templates/` for a new shop, and remembers the checkout and workspace paths. It reads `framework.yaml` and `templates/setup/index.yaml` before the first questions and loads the files for each later step as needed.

Lin confirms 繁體中文 after `welcome` and `confirm_owner_language`. At `ask_customer_languages` she chooses English only, giving `languages.owner: zh-TW`, `languages.customers: [en]`, and `languages.customer_default: en`. After `explain_scope` and `explain_phase_boundary`, the agent sends `ask_business_identity` and records her description of the salon. The example's business ID is `komorebi-hair`, timezone `Asia/Tokyo`, and currency `JPY`. The shop name and address are optional profile details. Customer directions come from FAQ `access`.

### Telegram bot

1. The agent sends `explain_telegram` and `ask_botfather`. Lin opens the verified @BotFather account in Telegram, sends `/newbot`, chooses a display name that identifies the AI assistant, and picks a username ending in `bot`. She can disable group joins with `/setjoingroups`.
2. The agent sends `ask_bot_token_form` and opens a Grok Bot secret request named `TELEGRAM_BOT_TOKEN`. Lin enters the token only in that secure form. Keep it out of chat, files, memory, and command arguments. `telegram.token_env` stores the variable name. If the token was pasted into chat, Lin uses `/revoke` in BotFather and enters its replacement in the form.
3. After Lin says `DONE`, the agent runs `python3 tools/telegram_api.py getMe`. It verifies the bot, records `telegram.bot_username`, `telegram.bot_id` as a string, `telegram.connected`, and `telegram.verified_at`, then sends `confirm_bot_verified`. It checks `getWebhookInfo` and clears a configured webhook with Lin's permission.
4. At `ask_bot_profile`, Lin can choose `YES` to set the English `telegram_bot_description` and `telegram_bot_about` using `setMyDescription` and `setMyShortDescription`, and publish the `/start`, `/help`, `/human`, and `/stop` menu with `setMyCommands`. `NOT NOW` skips this optional step.
5. At `ask_send_mode`, Lin chooses `OWNER`, setting `telegram.send_mode: owner_approves_each`. Each AI draft waits for her `SEND <conversation id>`. In this workspace she can also use 發送. `DISCARD` or 捨棄 drops a draft. Booking approval has its own command, `APPROVE <booking id>` or 核准.
6. The agent sends `ask_owner_link` with a one-time link in the owner chat. Lin opens it in Telegram and presses **Start**. The agent calls `getUpdates` without an offset and matches the code in a private message. On a unique match it stores the numeric sender ID in `telegram.owner_user_id` and sets `telegram.owner_link.status` to `linked`. That ID identifies Lin's owner commands. The agent offers a `telegram_owner` channel for copies of notices and drafts.
7. The agent sends `explain_share_link` with the bot's `https://t.me/<bot username>` link. Lin can share it directly or print its QR code. The default polling intervals are five minutes, or 15 minutes during quiet hours from 22:00 to 08:00. Draft approval adds the time Lin takes to respond.

For a rehearsal without a bot, `SKIP` records `skipped_dry_run` and setup continues with inventory. A real shop completes verification, send-mode selection, and owner linking before go-live.

### Inventory, FAQ, handoff, and reminders

- **Inventory.** The agent uses `ask_offerings`, `ask_hours`, `ask_inventory_source`, `ask_browser_hints`, and `ask_approval_policy`. The [inventory](../../examples/tokyo-salon/inventory.yaml) has a 60-minute cut and a 150-minute cut and color on a 30-minute grid, 10:00–20:00 with Tuesdays and year-end dates closed. Both offerings specify `unit_kind: staff`, `resource_id: stylist`, `units_available: 2`, `units_per_guest: 1`, and `party_size_max: 2`. The `resource_options` are Lin and Mika. The fictional portal uses `check.method: computer_use` and `book.method: handoff`. Check every cell the visit spans, using each stylist's grid for two guests. ◎, ○, and △ mean free, × means full, and － or TEL means uncertain. Lin enters bookings in the salon admin screen after approval.
- **FAQ.** At `ask_faq`, Lin supplies the answers in 繁體中文, including 6600 yen for a cut and a starting price of 13200 yen for cut and color. The agent retains her original answers, translates them into English with the prices intact, and asks her to approve the translations with `confirm_translations`.
- **Handoff.** At `ask_handoff`, Lin chooses `grok_chat`, an optional email copy, a 20-minute expectation during salon hours, and localized commands such as 核准, 交還, 已到, and 未到. The sample's [handoff file](../../examples/tokyo-salon/handoff.yaml) lists the Grok chat and email.
- **Reminders.** At `ask_reminder_offsets`, Lin keeps 24h and 2h reminders, a 30m no-show grace period, a 21:00 sweep, and `auto_mark_no_show: false`. Silence triggers an owner notice and leaves the booking in place.

### Safety, validation, and go-live

The agent sends `safety_summary`. Lin replies with the exact `YES I UNDERSTAND`. The agent runs `python3 tools/validate.py <workspace>`, fixes any reported errors, then sends `files_written` and `dry_run_next`. Rehearsal records belong in a separate fictional copy of the workspace.

In a real workspace, once all required gates are done, `go_live_question` asks for the exact `YES GO LIVE`. The agent sets `mode: live`, checks for a webhook, and calls `getUpdates` without an offset. It seeds `data/telegram-sync.yaml` with the newest returned `update_id` (or zero if empty), so waiting updates are skipped. It registers a `telegram_poll` and the daily sweep, records their `grok_routine_ref` values in `data/routines.yaml`, and validates again. If routine registration fails, it returns the workspace to `dry_run`.

## How messages move

The poll uses `getUpdates` with the persisted `last_update_id` plus one as the offset when a cursor exists. It processes private chats from people only. It recognizes owner commands by the linked numeric sender ID and advances the cursor only after recording or ignoring the update. The [example cursor](../../examples/tokyo-salon/data/telegram-sync.yaml) ends at 700057.

The first reply to `/start` or any first customer message begins with `ai_disclosure` and `ai_or_human`. Customers can use `/human` for handoff or `/stop` to opt out. For AI replies Lin sees `owner_draft_ready` and authorizes a draft with `SEND`. The agent sends plain text with `sendMessage` and records the returned `telegram_message_id` on the outbox item along with `status: sent` and `sent_at`. Customer history items carry both `update_id` and `telegram_message_id`. The hold for a booking starts when `confirm_details` is sent.

## Conversations

### 1. FAQ, booking, reminder, and arrival

In [tg_70000001.yaml](../../examples/tokyo-salon/data/conversations/tg_70000001.yaml), Emma asks about balayage and the cost of a cut. The first reply includes the price and `faq_unknown` for balayage. Emma asks for a cut on December 3 at 15:00, supplies her details, and receives `available` and `confirm_details`. Her `YES` grants reminder consent and leads to a recheck and `booking_pending_owner`. Lin approves BK-2026-0001 and gets `owner_add_to_your_system`.

Emma answers the 24-hour reminder, getting `thanks_confirmed_attendance`. On the visit day the agent relays her late notice with `relayed_to_owner` and acknowledges her arrival message with `thanks_on_site`. Lin sends `ARRIVED BK-2026-0001` and the evening sweep completes the booking.

### 2. Closed day, another slot, and cancellation

In [tg_70000002.yaml](../../examples/tokyo-salon/data/conversations/tg_70000002.yaml), Liam asks for cut and color on Tuesday and gets `closed_day`. Saturday at 14:00 is full. The `unavailable` reply offers 10:00 and 17:00, which both fit the 150-minute service. The agent checks 10:00 again after Liam chooses it. After his `YES` and Lin's `核准 BK-2026-0002`, the agent sends `booking_confirmed`.

Liam cancels after the 24-hour reminder. The agent uses `cancel_received`, notifies Lin with `owner_customer_cancelled` and `owner_release_needed`, and cancels the two-hour routine. Lin reports removing the salon's copy with `RELEASE BK-2026-0002`.

### 3. Japanese request and human handoff

In [tg_70000003.yaml](../../examples/tokyo-salon/data/conversations/tg_70000003.yaml), Sora writes in Japanese. The agent records `detected_language: ja` and responds in English with the disclosure, human option, and `language_fallback`. Sora asks for a Japanese speaker, which triggers the same handoff as `/human`. The agent uses `handoff_ack` and `handoff_wait_inside` with a 20-minute estimate.

Lin uses the `SAY` command for `tg:70000003` to send her Japanese message. The bot prefixes it with `owner_message_label` and records it as `role: owner`, linked to `out-say-1-1` of kind `owner_message`. The thread remains `human_paused`.

### 4. Abusive first message

In [tg_70000004.yaml](../../examples/tokyo-salon/data/conversations/tg_70000004.yaml), the agent stores `[abusive message]`, sets `paused_reason: "flagged: abuse"` and `moderation.status: abusive`, and notifies Lin with `owner_flagged_thread`. The customer receives no reply.

### 5. Silence and an owner-confirmed no-show

In [tg_70000005.yaml](../../examples/tokyo-salon/data/conversations/tg_70000005.yaml), Noah supplies his booking details in his first message. After availability, his `YES`, and Lin's approval, BK-2026-0003 is confirmed. Noah leaves the 24-hour reminder unanswered. The two-hour routine marks the earlier reminder `no_reply` and sends `owner_reminder_no_reply`. The sweep sends Lin `owner_arrival_unmarked`. Lin later sends `NO-SHOW BK-2026-0003`, and the agent sends `no_show_note` with the FAQ `no_show` answer.

### 6. Two guests with a named stylist

In [tg_70000006.yaml](../../examples/tokyo-salon/data/conversations/tg_70000006.yaml), Olivia initially asks for three cuts, triggering `party_size_over_limit`. She revises the request to two guests, with Lin for her cut. The agent records `collected.resource_option_ids: [lin]` and checks both stylists for the December 6 13:00 start. CHK-20261205-0001 shows ○ ○ for Lin and ○ △ for Mika. The `confirm_details` summary uses `summary_resource_options` for the requested stylist.

After Olivia's `YES`, a recheck leads to `booking_pending_owner` and Lin receives the approval request in 繁體中文. When Olivia asks for an update, `booking_status` uses `status_pending_owner` to tell her the shop still needs to confirm. BK-2026-0004 ends in `pending_owner`.
