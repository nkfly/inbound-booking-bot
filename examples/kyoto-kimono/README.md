# Kyo-Nishiki Kimono (fictional)

This folder is a finished **dry-run** workspace for a shop that does not exist. Use it to see how the config, a booking, a conversation, and a routine ledger fit together.

- The address, phone, X handles, and confirmation `DEMO-1001` are not real.
- `example.com` is not a booking site. Do not submit it.
- Leave `fixture: example` and `mode: dry_run`. Do not go live with this folder.
- Do not message real people from this sample.

Check it with:

```bash
python3 tools/validate.py examples/kyoto-kimono
```

An agent that is setting up a real shop should copy `config/templates/`, set `fixture: owner`, and follow `docs/setup.md`. It should not copy this example's fictional safety acknowledgement into a live workspace.
