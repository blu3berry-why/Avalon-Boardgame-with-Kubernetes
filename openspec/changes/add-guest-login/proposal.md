# Proposal

## Why

Board decision #33 (`Avalon-mobile/openspec/changes/ship-friends-build/design.md`) keeps register/login and adds a guest login with a nickname only, so a friend can join a table without making an account. The auth service is the only issuer of identities the gateway trusts, so it must issue the guest identity too. The mobile app is being built against the contract in `design.md` in parallel.

## What Changes

- **New `POST /guest`** on ForwardAuth: takes `{"nickname": "<string>"}`, validates it (1–20 Unicode letters, digits, spaces, `_` or `-` after trimming), and returns a 24 h token for the username `<nickname>#<4 digits>`. The token carries the same claims as a `/login` token plus `"guest": true`. Guests are not stored in the database.
- **`/register` rejects usernames containing `#`** with 400, so no account can take a guest's name. Existing accounts are not touched; `/login` is unchanged.
- **`/auth` is unchanged**; tests show that a guest token passes it and sets the identity header, and that an expired guest token gets 401.
- **Routing**: `/guest` is public exactly like `/login` and `/register` in `deploy/k8s/30-gateway.yaml`, the legacy `helm/forwardauth` IngressRoute and `ForwardAuth/yamls/ingressRoute.yaml`. `tests/gateway_smoke.sh` calls `/guest`.

## Capabilities

### New Capabilities
<!-- none -->

### Modified Capabilities
<!-- Both capabilities are introduced by the not-yet-archived change deploy-auth-gateway-k3s
     (openspec/specs/ is still empty). The deltas use ADDED requirements only, so they apply
     whichever change is archived first. -->
- `user-auth`: adds guest login, and forbids `#` in registered usernames.
- `api-gateway`: adds `POST /guest` to the public auth routes.

## Impact

- **Files**: `ForwardAuth/app.py`, `ForwardAuth/tests/test_auth.py`, `deploy/k8s/30-gateway.yaml`, `helm/forwardauth/templates/ingressRoute.yaml`, `ForwardAuth/yamls/ingressRoute.yaml`, `tests/gateway_smoke.sh`, `deploy/README.md`.
- **API**: one new public endpoint. `/register` gets a new 400 case for `#`.
- **Clients**: Avalon-mobile adds the guest flow against this contract (separate repo).
- **Not touched**: avalon-spring (read-only check: lobby and game paths take the username from the gateway header and never look it up in the users collection), `.github/workflows`, the database schema.
