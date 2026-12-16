# Deploy

Avalon runs on the home Raspberry Pi (`blu3berry-pi`, Pi 4, arm64, k3s), run by
Argo CD. The cluster is described in the private `blu3berry-why/infra` repo
(`clusters/pi/`), which holds the Argo `Application` pointing at this folder.

```
push to main → Actions (ubuntu-24.04-arm, native): build game, email, forwardauth
             → ghcr.io/blu3berry-why/avalon-{game,email,forwardauth}:sha-<commit>
             → commit newTag in deploy/k8s/kustomization.yaml [skip ci]
Argo CD on the Pi sees main change → syncs deploy/k8s → rollout
Cloudflare Tunnel → avalon.blu3berry.com → Traefik (IngressRoute avalon)
  POST /login, /register, /guest → forwardauth
  GET /                          → game
  everything else                → forwardAuth (/auth) → game, with the caller in
                                   Avalon-Header-Logged-In-User-Username
```

Traefik strips any client-sent `Avalon-Header-Logged-In-User-Username`, so
only forwardAuth can set the identity avalon-spring trusts.

**Prerequisite:** Traefik with its CRDs on the cluster. k3s on the Pi is
installed with `--disable traefik` (infra repo), so until Traefik is installed
Argo CD cannot apply `30-gateway.yaml` and the tunnel must keep pointing at
`game`. Cut-over steps: [DEPLOY.md → Cut the tunnel over to Traefik](../DEPLOY.md#cut-the-tunnel-over-to-traefik).
Check the routes with `tests/gateway_smoke.sh https://avalon.blu3berry.com`.

Pull requests build the images without pushing them.
The tag bump pushes with a write deploy key (`DEPLOY_KEY` secret), the only bypass of
the "Cant push to main directly" ruleset.
**Rollback = `git revert` the `deploy:` commit.**

| File | What |
|---|---|
| `k8s/10-mongo.yaml` | namespace, Mongo 4.4.18 StatefulSet (5 Gi), Service `mongo` |
| `k8s/20-apps.yaml` | `game`, `email`, `forwardauth` (all ClusterIP) |
| `k8s/30-gateway.yaml` | Traefik `IngressRoute` `avalon` + `strip-identity` and `require-auth` (forwardAuth) Middlewares |
| `k8s/kustomization.yaml` | the image tags CI rewrites |

Mongo stays on 4.4.18: it is the last release a Pi 4 CPU can run.

## Secrets (created by hand, never in git)

| Namespace / name | Keys | How |
|---|---|---|
| `avalon/avalon` | `email-secret-key`, `jwt-secret` (ForwardAuth token signing key; forwardauth won't start without it), optional `app-password-email` (Gmail app password, for reset emails) | `kubectl -n avalon create secret generic avalon --from-literal=email-secret-key=$(openssl rand -base64 48) --from-literal=jwt-secret=$(openssl rand -base64 48)` |
| `avalon/ghcr` | image pull secret | classic GitHub token with `read:packages` (same as Re-Claw's) |

The `avalon` Secret already exists on the Pi, so add `jwt-secret` to it **before merging**:

```bash
sudo k3s kubectl -n avalon patch secret avalon \
  -p "{\"stringData\":{\"jwt-secret\":\"$(openssl rand -base64 48)\"}}"
```

Rotating `jwt-secret` logs every player out (old tokens fail with 401); restart
forwardauth afterwards: `sudo k3s kubectl -n avalon rollout restart deploy/forwardauth`.
