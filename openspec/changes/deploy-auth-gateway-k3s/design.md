# deploy-auth-gateway-k3s — design (draft)

Goal: login works on the live k3s deploy and identity can't be spoofed.

## Decisions from the board

- Decision: k3s Traefik: IngressRoute + forwardAuth Middleware (follow-up to #36, which asked for pros/cons) — Matyi, 2026-12-05, project-board #38

## What this means for the plan

- Cloudflare tunnel points at k3s's Traefik instead of the `game` service.
- `deploy/k8s/`: IngressRoute routing `/login` + `/register` to the auth service, everything else to `game` through a `forwardAuth` Middleware that sets the identity header; auth service as its own Deployment + Service; `JWT_SECRET` as a k8s secret.
- Reuse the ForwardAuth code from `feat/add-auth-gateway` (OpenSpec change `add-auth-gateway`); drop its docker-compose Traefik part.
- Strip any client-supplied identity header at the edge so only forwardAuth can set it.

## Context

- Argo CD syncs `deploy/k8s` (kustomize) on `main` into namespace `avalon` on the Pi. `game`, `email` and `forwardauth` are ClusterIP Services. CI builds all three arm64 images and rewrites every `newTag` in `kustomization.yaml` (`deploy/README.md`).
- The tunnel (`cloudflared` Deployment in the private infra repo, hostnames set in the Cloudflare dashboard) maps `avalon.blu3berry.com` → `http://game.avalon.svc.cluster.local`.
- **The Pi's k3s is installed with `--disable traefik --disable servicelb`** (infra repo `README.md`). There is no Traefik and no Traefik CRDs on the cluster today. The board decision assumed the bundled one; see Open Questions.
- avalon-spring reads the caller only from `@RequestHeader("Avalon-Header-Logged-In-User-Username")`. `GET /` and `GET /tryheader` (echoes the header) live in its `TestController`.
- ForwardAuth on `main` still signs with `"secret"`, returns 403/500 from `/auth` and sets no identity header. Commit `0499d6b` on `feat/add-auth-gateway` fixes all of that with tests.

## Goals / Non-Goals

**Goals:**
- Every `api-gateway` and `user-auth` scenario holds on the Pi once Traefik exists and the tunnel points at it, without touching avalon-spring.
- The manifests work with any Traefik that serves the Kubernetes CRD provider (`traefik.io/v1alpha1`, Traefik v2.10+ or v3), so the Traefik install choice does not change this repo.
- Rollback is `git revert` of the merge plus re-pointing the tunnel at `game`.

**Non-Goals:**
- Installing Traefik itself. That is cluster infrastructure and belongs to the infra repo.
- Editing the Cloudflare tunnel (owner-only; steps in `DEPLOY.md`).
- Stronger password hashing, rate limiting, refresh tokens, gunicorn — same as `add-auth-gateway`.
- Routing the email service through the gateway; Swagger stays behind the protected catch-all.
- Avalon-mobile changes (`forwardauth-api.yaml` 403→401).

## Decisions

### One new manifest file, `deploy/k8s/30-gateway.yaml`
It holds the two Middlewares and the IngressRoute, all in namespace `avalon`, so no `allowCrossNamespace` is needed. The forwardauth Deployment and Service already exist in `20-apps.yaml` and only gain `JWT_SECRET`.

### Router layout
One `IngressRoute` `avalon` on entry point `web` (the tunnel speaks plain HTTP; Cloudflare terminates TLS):

| Match | Priority | Middlewares | Service |
|---|---|---|---|
| ``Host(`avalon.blu3berry.com`) && Method(`POST`) && (Path(`/login`) \|\| Path(`/register`))`` | 100 | `strip-identity` | `forwardauth:5000` |
| ``Host(`avalon.blu3berry.com`) && Method(`GET`) && Path(`/`)`` | 90 | `strip-identity` | `game:80` |
| ``Host(`avalon.blu3berry.com`)`` | 1 | `strip-identity`, `require-auth` | `game:80` |

- *Host match:* a Traefik on the Pi will be shared with other apps (Re-Claw, project-board). A bare `PathPrefix(/)` catch-all would capture their traffic. Cloudflared forwards the original Host header by default, so the rule matches tunnel traffic as-is.
- *Explicit priorities* keep the precedence independent of rule length.

### Identity header handling
- `strip-identity`: `headers` middleware with `customRequestHeaders: {Avalon-Header-Logged-In-User-Username: ""}`. In Traefik an empty value deletes the header.
- `require-auth`: `forwardAuth` with `address: http://forwardauth.avalon.svc.cluster.local:5000/auth` and `authResponseHeaders: [Avalon-Header-Logged-In-User-Username]`. Traefik copies the `Authorization` header to the auth call, overwrites the request header with the auth response's value on 2xx, and returns the auth response (401 + JSON) unchanged otherwise.
- Strip runs before forwardAuth on protected routes, so the overwrite is defence in depth, not the only guard.

### `JWT_SECRET` from the existing `avalon` Secret
Key `jwt-secret` in the hand-made `avalon` Secret that already holds `email-secret-key`, referenced with `secretKeyRef` and **not** optional. A missing key leaves the pod in `CreateContainerConfigError` instead of starting with a guessable key, which matches the "refuse to start" requirement. *Alternative:* a separate `forwardauth` Secret — one more object for the owner to create for no isolation gain inside one namespace.

### ForwardAuth: cherry-pick `0499d6b`, then add `exp`
The commit is taken as-is (its `tasks.md` hunk for the other change is dropped). On top: `/login` also writes the standard `exp` claim (same value as `expire`). PyJWT then validates expiry itself (`ExpiredSignatureError` is an `InvalidTokenError` → 401), and the explicit `expire` check stays for tokens without `exp`. The token stays backward-compatible: `expire` and `username` are unchanged.

### CI
`deploy-pi.yml` already builds `ForwardAuth/` for `linux/arm64`, pushes `avalon-forwardauth:sha-<commit>`, and the bump `sed` rewrites every `newTag` line, including forwardauth's. The only CI change is a `test-forwardauth` job (pytest on `ubuntu-latest`) that `build` needs, so a failing auth test blocks the image and the deploy.

### Tests
- ForwardAuth unit tests (pytest + Flask test client + mongomock) cover every `user-auth` scenario.
- `api-gateway` is checked black-box by `tests/gateway_smoke.sh <base-url>` against the live host after cut-over. It takes an optional `HOST_HEADER` so it can also hit Traefik by IP on the LAN. Traefik CRDs have no unit-test seam; `kubectl kustomize deploy/k8s` proves the manifests render.

## Risks / Trade-offs

- [Argo CD sync fails while Traefik CRDs are missing] → Argo cannot apply `IngressRoute`/`Middleware` kinds that the API server doesn't know, so merging before Traefik is installed turns the `avalon` app `OutOfSync`/failed. → Merge order in Migration Plan: Traefik first.
- [Merging before `jwt-secret` exists] → `forwardauth` stops at `CreateContainerConfigError`; with the tunnel still on `game` nothing user-visible breaks, but the new pod never starts. → Create the key first (user gate).
- [Every existing session is invalidated by the new key] → Acceptable for a playground; clients fall back to the login screen.
- [`/auth` runs on every protected request, including 2 s game polling] → JWT check is CPU-only, no DB lookup. Watch latency in the smoke test.
- [Traefik adds ~50–100 MB on the Pi] → Within the headroom in the infra repo's k3s config notes; check after install.

## Migration Plan

1. `[USER-GATE]` Install Traefik with its CRDs on the Pi (infra repo; see Open Questions).
2. `[USER-GATE]` Add the signing key: `kubectl -n avalon patch secret avalon -p "{\"stringData\":{\"jwt-secret\":\"$(openssl rand -base64 48)\"}}"`.
3. Merge. Argo syncs the Middlewares, the IngressRoute and the new forwardauth image.
4. `[USER-GATE]` Re-point the tunnel hostname at Traefik (`DEPLOY.md`, "Cut the tunnel over to Traefik").
5. Run `tests/gateway_smoke.sh https://avalon.blu3berry.com`.
6. **Rollback:** point the tunnel hostname back at `http://game.avalon.svc.cluster.local`, then `git revert` the merge if needed. The `jwt-secret` key can stay.

## Open Questions

- **Where Traefik comes from.** Re-enabling the bundled k3s Traefik (drop `--disable traefik`) or an Argo CD-managed Traefik Helm release in the infra repo. Both give the CRDs and a `web` entry point, so this change's manifests and tasks are the same either way; only the tunnel target's Service name differs (bundled: `traefik.kube-system`). Owner decides in the infra repo.
