# deploy-auth-gateway-k3s — design (draft)

Goal: login works on the live k3s deploy and identity can't be spoofed.

## Decisions from the board

- Decision: k3s Traefik: IngressRoute + forwardAuth Middleware (follow-up to #36, which asked for pros/cons) — Matyi, 2026-12-05, project-board #38

## What this means for the plan

- Cloudflare tunnel points at k3s's Traefik instead of the `game` service.
- `deploy/k8s/`: IngressRoute routing `/login` + `/register` to the auth service, everything else to `game` through a `forwardAuth` Middleware that sets the identity header; auth service as its own Deployment + Service; `JWT_SECRET` as a k8s secret.
- Reuse the ForwardAuth code from `feat/add-auth-gateway` (OpenSpec change `add-auth-gateway`); drop its docker-compose Traefik part.
- Strip any client-supplied identity header at the edge so only forwardAuth can set it.
