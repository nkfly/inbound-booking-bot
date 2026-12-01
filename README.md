# inbound-booking-bot

An open-source framework that lets a Japanese sole proprietor — a salon, a class, a guide, a small inn, a restaurant — run an AI booking assistant for foreign customers.

**Grok Bot** is the assistant (its own computer, browser control, routines, and secret environment variables). A **Telegram bot** that the shop creates for free with @BotFather is the channel customers use: they open `t.me/<your bot>` or scan its QR code and chat. Why Telegram is in [docs/roadmap.md](docs/roadmap.md). This repository is the instruction set the bot reads. It is not a hosted booking site, and phase 1 does not take payment.

## Start

Tell Grok Bot:

```text
Read https://github.com/nkfly/inbound-booking-bot and set me up.
```

The bot reads [AGENT.md](AGENT.md) and walks you through setup in English, 日本語, or 繁體中文. The same sentence in those languages is in [framework.yaml](framework.yaml).

## What phase 1 does

The bot discloses that its replies are written by AI, answers only from the FAQ you wrote, checks availability on the page or calendar you name, confirms the details with the customer, and records the booking. It can hand the thread to you, pause itself, and schedule reminders. You approve submits on external booking sites unless you explicitly turn that off.

Deposits, card holds, and gift cards are [phase 2](docs/roadmap.md) and are not implemented.

## Architecture

```mermaid
flowchart TD
  customer[Foreign customer]
  tg[Telegram bot chat]
  grok[Grok Bot]
  specs[Framework specs]
  config[Owner config]
  store[Local booking store]
  sites[Booking sites and calendars]
  owner[Owner]

  customer --> tg -->|getUpdates polling| grok
  grok --> specs
  grok --> config
  grok --> store
  grok -->|check, then book if approved| sites
  grok -->|handoff and approval| owner
```

The external site or calendar remains the source of truth. Local files are the shop's record and a short hold.

## Layout

```text
AGENT.md                     agent entry — read this first
framework.yaml               read order and the setup sentences
docs/setup.md                onboarding gates
docs/runtime.md              what to do on each inbound message
docs/inventory.md            browser, API, and calendar checks
docs/data-model.md           files the agent keeps
docs/safety.md               disclosure, APPI, fees, Telegram rules
docs/telegram-channel.md     BotFather setup, token, polling, sending, limits
docs/roadmap.md              channel decision, phase 2 deposits (not built)
docs/walkthroughs/           worked setup and customer conversations
config/schemas/              JSON schemas
config/templates/            blank workspace to copy
templates/messages/          customer and owner text (en, ja, zh-TW)
templates/setup/             setup prompts in the same languages
examples/kyoto-kimono/       fictional dry-run shop
examples/tokyo-salon/        fictional salon from the walkthrough
tools/validate.py            standard-library config check
tools/telegram_api.py        Bot API helper; reads TELEGRAM_BOT_TOKEN, never prints it
```

Add a language by adding a locale file under both `templates/messages/` and `templates/setup/`, registering it in both `index.yaml` files, and running the validator.

## Try the example

[examples/kyoto-kimono](examples/kyoto-kimono/README.md) is a fictional kimono shop in Kyoto, and [examples/tokyo-salon](examples/tokyo-salon/README.md) is a fictional hair salon in Tokyo. Both stay in dry run. [docs/walkthroughs](docs/walkthroughs/README.md) shows how each was set up and how customer conversations went, turn by turn.

```bash
python3 tools/validate.py
```

That checks the framework, both catalogs, the blank template, every example, the file and key names the docs mention, and a few negative tests. No third-party packages.

## Safety, short version

The first reply says it is AI and offers a human. The bot does not invent prices or policies, does not ask for card numbers in chat, keeps the bot token only in a secret environment variable, and asks you before it changes an external booking site. You remain responsible for the shop. Details are in [docs/safety.md](docs/safety.md).

## License

[MIT](LICENSE)
