# Unknown booking website

Follow the [shared rules](index.md) first. This is a discovery fallback, not a
generic license to automate arbitrary sites.

## Default posture

- `check` is read-only.
- `book.method` stays `handoff` until an owner-supervised first run is complete,
  the owner has reviewed the site's current terms/robots instructions and their
  merchant contract, and the private verification record identifies a safe
  write path.
- Open only the exact configured URLs and same-site navigation needed for the
  selected offering. Never search the web for a different booking page and
  never follow ads, shortened links, or third-party login/payment redirects.

## First discovery

1. Confirm hostname, TLS, business name/address, offering, timezone, language,
   and whether the page is public or merchant/admin.
2. The owner completes login, consent, and 2FA. Do not accept new terms for
   them. Stop at CAPTCHA, bot challenge, payment, identity checks, or a request
   to install software/extension.
3. Locate date navigation, offering/resource/staff selectors, party size,
   duration, and the page's own available/full states without opening a write
   flow. Compare one known-free and one known-busy test slot with the owner.
4. Inspect the site's Terms, acceptable-use link, `robots.txt`/machine-readable
   instructions when applicable, and merchant contract. If automation is
   forbidden, unclear, or needs approval, keep `method: owner`/`handoff`.
5. Record selectors/screens in the private format from the index. Run a
   non-customer test booking only when the owner and site permit it, then have
   the owner verify and remove it.

## Check availability after verification

Reconfirm hostname and business, select the exact offering/resource/party/date,
then read the verified marker for the complete duration plus buffer. Cross-check
admin and public views when both exist. Do not click a control that the private
record marks as the first write. Any changed label, layout, redirect, stale
data, waitlist-only state, or conflict returns `uncertain`.

## Create or hold after verification

There is no assumed hold. Form entry does not reserve inventory.

1. Require owner approval, reload, and re-check the exact slot.
2. Follow only the recorded path, entering approved fields. Do not create an
   account for the customer, guess required answers, accept terms for them, or
   select paid add-ons.
3. Immediately before the final control, confirm the slot again and compare a
   review screen against the booking record. Stop on any warning or changed
   price/policy.
4. Submit exactly once. Verify a stable reference and a matching admin/public
   reservation. An email sent or spinner alone is not proof.

If the site documents a pending request or merchant hold, record its exact
state, expiry, release path, notifications, and owner approval policy before
using it. Otherwise rely on the local hold.

## Failure and escalation

Stop after one navigation failure and one safe reload. Never work around a
challenge, rotate sessions/IPs, replay a request, or submit again. Escalate with
the visible error, URL hostname, requested slot, last safe step, and whether the
final control was clicked. If submit may have succeeded, the owner must search
the site's reservation list before anyone retries.

## Sources and verification status

This fallback intentionally contains no site-specific UI claims. The configured
site's official help, current terms, and owner-observed UI become the sources
for its private first-run record. Until that record exists, all write steps are
unverified and forbidden.
