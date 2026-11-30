# Deploy

Avalon runs on the home Raspberry Pi (`blu3berry-pi`, Pi 4, arm64, k3s), run by
Argo CD. The cluster is described in the private `blu3berry-why/infra` repo
(`clusters/pi/`), which holds the Argo `Application` pointing at this folder.

```
push to main → Actions (ubuntu-24.04-arm, native): build game, email, forwardauth
             → ghcr.io/blu3berry-why/avalon-{game,email,forwardauth}:sha-<commit>
             → commit newTag in deploy/k8s/kustomization.yaml [skip ci]
Argo CD on the Pi sees main change → syncs deploy/k8s → rollout
Cloudflare Tunnel → avalon.blu3berry.com → Service game → pod :8080
```

Pull requests build the images without pushing them.
The tag bump pushes with a write deploy key (`DEPLOY_KEY` secret), the only bypass of
the "Cant push to main directly" ruleset.
**Rollback = `git revert` the `deploy:` commit.**

| File | What |
|---|---|
| `k8s/10-mongo.yaml` | namespace, Mongo 4.4.18 StatefulSet (5 Gi), Service `mongo` |
| `k8s/20-apps.yaml` | `game` (public), `email`, `forwardauth` (internal) |
| `k8s/kustomization.yaml` | the image tags CI rewrites |

Mongo stays on 4.4.18: it is the last release a Pi 4 CPU can run.

## Secrets (created by hand, never in git)

| Namespace / name | Keys | How |
|---|---|---|
| `avalon/avalon` | `email-secret-key`, optional `app-password-email` (Gmail app password, for reset emails) | `kubectl -n avalon create secret generic avalon --from-literal=email-secret-key=$(openssl rand -base64 48)` |
| `avalon/ghcr` | image pull secret | classic GitHub token with `read:packages` (same as Re-Claw's) |
