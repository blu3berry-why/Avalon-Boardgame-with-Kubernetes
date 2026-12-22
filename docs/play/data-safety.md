# Google Play: Data safety and policy answers (board #69)

These are the answers to fill in on Play Console, under **App content**. They are based on what the code does as of 2026-12-22: ForwardAuth `app.py`, the avalon-spring game server, and the KMP app. If a data type changes, update this file and the form.

## URLs

| Field | Value |
|---|---|
| Privacy policy | `https://avalon.blu3berry.com/privacy` |
| Account deletion (web link) | `https://avalon.blu3berry.com/privacy#deletion` |

Both work only after this branch is deployed. Check that both pages load before you submit.

## Data collection and security

| Question | Answer | Why |
|---|---|---|
| Does your app collect or share any of the required user data types? | **Yes** | Username and game actions |
| Is all collected data encrypted in transit? | **Yes** | HTTPS through Cloudflare; the app's network security config denies cleartext |
| Do you provide a way for users to request that their data is deleted? | **Yes** | By email, as the policy's `#deletion` section describes |

## Data types

| Category → type | Collected | Shared | Ephemeral | Required / optional | Purposes |
|---|---|---|---|---|---|
| Personal info → **User IDs** (username or guest nickname) | Yes | No | No | Required. Guest is an option, but some name is needed to play | App functionality, Account management |
| App activity → **App interactions** (votes, team picks, quest cards) | Yes | No | No | Required | App functionality |

Everything else is **not collected**: location, contacts, email, phone number, photos, audio, files, calendar, health, financial info, web history, device or advertising IDs, crash logs and diagnostics. There is no analytics or crash SDK in the app.

Notes:
- **Passwords** are not a Data safety type. They are stored as salted PBKDF2 hashes.
- **Cloudflare/server IP logs** are kept for security and fraud prevention. Play's guidance puts these under "Device or other IDs" only if they are used to identify users, and here they aren't. Check this again if analytics is ever added.
- **Shared = No:** Cloudflare is a service provider acting for us, and Play doesn't count that as sharing.

## Other App content forms

| Form | Answer |
|---|---|
| Ads | The app contains no ads |
| App access | Every feature needs sign-in. Give reviewers the instruction "Tap *Play as guest*, enter any nickname". A guest account needs no credentials |
| Target audience | 13+ (not designed for children). The policy says so too |
| Content rating (IARC) | A social deduction game with no violence, gambling, user-to-user chat or location sharing. Players only see each other's nicknames |
| Government app / financial features / health | No |
