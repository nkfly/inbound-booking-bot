# Roadmap

## Phase 1 (this repository)

Phase 1 is the setup interview, the Telegram bot conversation, FAQ answers quoted from files, availability checks, bookings recorded locally, owner approval before an external submit, reminders, no-show notes, and the validator. Money does not move.

## Decision: Telegram replaces X (Dec 2026)

Decided by the owner of this framework in December 2026. The customer channel is the shop's own **Telegram bot**, and it is the only phase 1 channel. X and a LINE official account were dropped. This section is the only place in the repository that still names X.

- **X.** Reading and sending DMs through the X API needs prepaid X developer credits (about $0.010 per DM read and $0.015 per DM sent), which the Grok Bot subscription does not include. Automating x.com in a browser instead breaks X's terms and risks a ban.
- **LINE official account.** Reply tokens expire quickly, so replies need a real-time webhook server. Push messages are limited to 200 free messages a month. Few overseas customers use LINE.
- **Telegram Bot API.** Free, with no message cap and no reply deadline. `getUpdates` polling from a Grok Bot routine needs no server. A bot is created in minutes with @BotFather. Telegram is widely used by overseas customers (over a billion monthly users), and a Japanese owner can register with a phone number.
- **Also considered.** Discord needs a shared server before a bot can DM someone. WhatsApp's Business API is priced per conversation. Both fit worse.
- **Longer term.** The framework's maintainer may host a server and charge shops a subscription. Each shop pays for its own AI, for example its own Grok Bot. Payments and deposits stay out of phase 1; see the next section (later: Stripe Payment Links or PayPal links, never handling card numbers).

## Phase 2 — deposits, not built

Do not implement this phase because a file mentions it. There is no payment code in this repository on purpose.

The goal, when someone builds it later, is a hold that the shop can capture or release if the customer does not show, without the assistant ever seeing a card number.

### Simplest first step: payment links

Stripe Payment Links or PayPal payment links let the assistant send a URL the shop created in advance. The customer pays on the provider's page. The assistant never sees or handles a card number.

### Recommended: Stripe SetupIntent, then a separate charge

Use Stripe's hosted page or Customer Sheet so the card is collected by Stripe. A SetupIntent saves a payment method for later. A no-show fee, if the shop's policy and Article 9 of the Consumer Contract Act allow it, should be a later PaymentIntent created by the shop's backend, not by typing a card into a chat. Pre-authorization, when used, should be Stripe's card authorization with an explicit capture window, not a screenshot of a card.

The assistant's only job in that future phase would be to send the customer a Stripe-hosted URL and to record the PaymentIntent or SetupIntent id Stripe returns. It still must not ask for the card number in the chat.

### PayPal

PayPal authorizations or a PayPal-hosted checkout are the other acceptable rail, with the same rule: the customer pays or authorizes on PayPal's page, and the chat stores only PayPal's id.

### Amazon gift cards — optional and discouraged

Some small shops ask for an Amazon gift-card code as a homemade deposit. This framework does not recommend it. If a later phase allows it at all, the owner must turn it on explicitly after reading these limits:

- Amazon does not offer a public API that lets a shop reliably check a gift-card code and its balance. A code that "looks valid" can be empty, already spent, or later revoked.
- Amazon restricts gift cards as a way to transfer value. Accounts that buy, sell, or pass codes around can be frozen. A shop that treats codes as a payment rail can lose the account and the funds.
- Codes bought with a stolen card are clawed back. The deposit disappears after the shop thought it was covered. There is no card-network dispute process that makes the shop whole.
- Sending a code in a chat message puts a bearer secret in a chat log. Anyone who can read the log can spend it. That is a poor security control and a poor fit for APPI's security duty.
- Using gift cards this way can conflict with Amazon's terms. Those terms are Amazon's, and they change.

Do not build a gift-card step in phase 1. Do not ask a customer for a code while following this repository. If an owner insists during setup, record their request in `notes_for_agent`, leave payments off, and point them at this section.

### Still out of scope until a phase 2 design exists

Price totals, invoices, refunds, partial capture, and storing any PAN, CVV, or gift-card code.

## Later ideas, not scheduled

More channels (for example email, or a hosted webhook server instead of polling), multi-staff calendars, and an iCal feed. None of these are part of phase 1, and this list is not a promise.
