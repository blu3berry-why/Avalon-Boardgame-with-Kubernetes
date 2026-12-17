# Design

## Context

See proposal.md - Why. ForwardAuth (`ForwardAuth/app.py`, Flask + PyJWT, run by gunicorn) already issues 24 h HS256 tokens from `/login` and validates them in `/auth`, which the Traefik `forwardAuth` Middleware calls before every protected request. avalon-spring trusts the `Avalon-Header-Logged-In-User-Username` header that `/auth` sets and does not look players up in the users collection on any lobby or game path. So a guest only needs a signed token. It needs no server-side record.

## Contract

Fixed by the board (decision #33); the mobile app is built against it. Copied verbatim from the task brief:

> `POST /guest`, JSON body `{"nickname": "<string>"}`
> - Trim the nickname. Valid: 1–20 characters, each a Unicode letter or digit, a space, `_` or `-`
>   (Hungarian accents must pass). Anything else, or a missing/non-string field: 400 with the
>   existing `json_message` shape.
> - Username = `<nickname>#<4 digits>`, digits from `secrets.randbelow(10000)`, zero-padded. Guests
>   are not stored in the database.
> - Token: the same claims `/login` issues (`username`, `expire`, `exp`, 24 h) plus `"guest": true`,
>   signed the same way.
> - 200 response: `{"username": "<username>", "token": "<jwt>", "guest": true}`.
>
> Also:
> - `/register` rejects a username containing `#` with 400, so no account can take a guest's name.
>   `/login` is unchanged.
> - `/auth` needs no change: check with a test that a guest token passes `/auth` and sets the
>   username header, and that an expired guest token gets 401.

## Goals / Non-Goals

**Goals:**
- Implement the contract above in ForwardAuth and make `/guest` public in every place `/login` is routed.

**Non-Goals:**
- Guest name uniqueness. Two guests can draw the same `<nickname>#<digits>`; at 1 in 10 000 per same-nickname pair this is accepted for a friends build.
- Guest-to-account upgrade, guest rate limiting, or changes to `/login`, `/auth` or avalon-spring.

## Decisions

- **"Letter or digit" = `str.isalpha()` or `str.isdecimal()`.** `isalpha` is exactly Unicode categories L* (so `á`, `ő`, `ű` pass); `isdecimal` is category Nd. `str.isalnum()` was rejected: it also admits numeric characters such as `²` and `½`, which are not digits.
- **NFC-normalise the nickname before validating.** A keyboard that sends a decomposed `a` + combining acute would otherwise fail (the combining mark is not a letter), which breaks "Hungarian accents must pass". Precomposed input is unchanged by NFC, so clients that already send NFC see no difference.
- **Length is counted in code points after trim and NFC.**
- **Trim uses `str.strip()`** (all Unicode whitespace at the ends). Inside the nickname only U+0020 is allowed; tabs and newlines give 400.
- **One token helper** shared by `/login` and `/guest`, so the claims and signing cannot drift apart.
- **`/register` checks `#` after the existing credential checks**, so malformed bodies still get the existing 400 first, and before the duplicate check, so `alice#1234` never reaches the database.

## Risks / Trade-offs

- [Non-latin-1 names in the identity header] gunicorn writes response headers as latin-1 (`gunicorn/http/wsgi.py`, `send_headers`). `á`, `é`, `ö`, `ü` are latin-1, but Hungarian `ő` and `ű` are not, so `/auth` cannot emit `Avalon-Header-Logged-In-User-Username` for a guest such as `Kőműves#1234`. The same already holds for any registered username with such characters. → Out of this change's scope (the contract says `/auth` needs no change, and a fix needs an encoding that avalon-spring decodes). Reported to the owner as a blocker for the friends build.
- [Guest name collisions] see Non-Goals.

## Migration Plan

Deploy is additive: new route and endpoint, no data migration. Rollback is reverting the commit; issued guest tokens then still pass `/auth` until they expire (≤ 24 h), which is harmless.
