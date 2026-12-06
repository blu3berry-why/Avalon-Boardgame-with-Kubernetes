# Proposal

## Why

On the live k3s deploy the Cloudflare tunnel maps `avalon.blu3berry.com` straight to the `game` Service. Nothing routes to ForwardAuth, so `/login` and `/register` return 404 and no client can sign in. avalon-spring trusts the `Avalon-Header-Logged-In-User-Username` request header as the caller's identity, and nothing strips or sets it, so any client can claim to be any user. Board decision #38 picked k3s Traefik (IngressRoute + `forwardAuth` Middleware) as the fix; this change carries it out. It replaces the docker-compose gateway of the unmerged `add-auth-gateway` change, which targeted Coolify and is obsolete now that Coolify is gone.

## What Changes

- **Traefik routing in `deploy/k8s/`** (Traefik CRDs, `traefik.io/v1alpha1`):
  - An `IngressRoute` for host `avalon.blu3berry.com`: `POST /login` and `POST /register` go to ForwardAuth, `GET /` goes to `game` without a token, and every other request goes to `game` through a `forwardAuth` Middleware.
  - A `forwardAuth` Middleware calling ForwardAuth `/auth`, copying `Avalon-Header-Logged-In-User-Username` from the auth response onto the forwarded request.
  - A `headers` Middleware that removes any client-supplied `Avalon-Header-Logged-In-User-Username` on every route.
- **ForwardAuth** (ported from `add-auth-gateway`, commit `0499d6b`):
  - `/auth` returns the token's username in `Avalon-Header-Logged-In-User-Username` on success.
  - **BREAKING**: `/auth` returns **401** (was 403) for a missing, malformed, foreign-key or expired token, and never 500.
  - **BREAKING**: tokens are signed and verified with the required `JWT_SECRET` instead of the hardcoded `"secret"`. Every existing token becomes invalid; users log in once more.
  - Issued tokens also carry the standard `exp` claim next to the existing `expire` claim, so standard JWT tooling sees the expiry.
  - `/login` errors return a JSON `message` body.
  - pytest + mongomock tests for the whole `user-auth` contract.
- **`forwardauth` Deployment** reads `JWT_SECRET` from the hand-made `avalon` Secret (key `jwt-secret`); no value is committed.
- **CI** (`deploy-pi.yml`): run the ForwardAuth tests before the arm64 image builds. The forwardauth image build/push and tag bump already exist and stay.
- **Docs**: `deploy/README.md` gains the routing table and the `jwt-secret` key; `DEPLOY.md` gains the owner-only Cloudflare tunnel cut-over steps. `tests/gateway_smoke.sh` (from `add-auth-gateway`) checks the routes against the live host.
- Not brought over: the compose Traefik service and `traefik/compose/` config from `add-auth-gateway` (commit `f9ccf45`).

## Capabilities

### New Capabilities
- `api-gateway`: the public entry point. Which routes are public and which are protected, how the caller's identity reaches the game service, and that clients cannot forge it.
- `user-auth`: issuing and validating login tokens. The `/login`, `/register` and `/auth` contract, signing-key handling, and the status codes clients rely on.

### Modified Capabilities
<!-- none: openspec/specs/ is empty -->

## Impact

- **Files**: `ForwardAuth/app.py`, `ForwardAuth/tests/` (new), `ForwardAuth/requirements-dev.txt` (new), `deploy/k8s/20-apps.yaml`, `deploy/k8s/30-gateway.yaml` (new), `deploy/k8s/kustomization.yaml`, `.github/workflows/deploy-pi.yml`, `deploy/README.md`, `DEPLOY.md`, `tests/gateway_smoke.sh` (new), `.gitignore`.
- **Cluster prerequisites (owner, outside this repo)**:
  - Traefik with its CRDs must be running on the Pi. Today k3s is installed with `--disable traefik` (infra repo `README.md`), so Argo CD cannot apply the `IngressRoute`/`Middleware` objects until Traefik is installed.
  - The `avalon` Secret needs a `jwt-secret` key before merge, or `forwardauth` will not start.
  - The Cloudflare tunnel hostname must be re-pointed from the `game` Service to Traefik.
- **Clients**: Avalon-mobile and the legacy app keep the same base URL. Avalon-mobile's `forwardauth-api.yaml` needs the `/auth` 403→401 update (follow-up in that repo).
- **Not touched**: avalon-spring (it already trusts the header), the email service, the legacy AKS workflows and `helm/` charts, `docker-compose.yml`.
