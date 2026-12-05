# Tasks

## 1. ForwardAuth

- [ ] 1.1 Cherry-pick `0499d6b` from `feat/add-auth-gateway` (app.py, tests, requirements-dev.txt, .gitignore; drop its `add-auth-gateway/tasks.md` hunk) and verify `python -m pytest ForwardAuth/tests` passes
- [ ] 1.2 Write the standard `exp` claim next to `expire` in `/login`, add a test that both lie ~24 h ahead and that an expired `exp` is rejected, and verify pytest passes

## 2. Manifests

- [ ] 2.1 Give the `forwardauth` Deployment `JWT_SECRET` from Secret `avalon` key `jwt-secret` (not optional) and verify it appears in `kubectl kustomize deploy/k8s`
- [ ] 2.2 Add `deploy/k8s/30-gateway.yaml` with the `strip-identity` and `require-auth` Middlewares and the `avalon` IngressRoute (router table in design.md), list it in `kustomization.yaml`, and verify `kubectl kustomize deploy/k8s` renders all three objects
- [ ] 2.3 Update the `game` Service comment in `20-apps.yaml` (public via Traefik, not directly) and verify the render still succeeds

## 3. CI

- [ ] 3.1 Add a `test-forwardauth` pytest job to `deploy-pi.yml` that `build` needs, and verify the workflow parses as YAML and the forwardauth build matrix entry and `newTag` sed still cover the forwardauth image

## 4. Docs and smoke test

- [ ] 4.1 Update `deploy/README.md` (flow diagram, routing, files table, `jwt-secret` key and how to create it, Traefik prerequisite) and verify every file it names exists
- [ ] 4.2 Add the owner-only "Cut the tunnel over to Traefik" steps (and rollback) to `DEPLOY.md` and verify the in-cluster Service URLs it names match the manifests
- [ ] 4.3 Port `tests/gateway_smoke.sh` from `feat/add-auth-gateway` with an optional `HOST_HEADER` for hitting Traefik by IP, and verify `bash -n` passes

## 5. Gate

- [ ] 5.1 Run the full gate: ForwardAuth pytest, `kubectl kustomize deploy/k8s`, and `cd avalon-spring && ./gradlew test` (tasks actually executed, not cached), and record results

## Workflow follow-up

- `[USER-GATE]` Install Traefik with CRDs on the Pi (infra repo), create the `jwt-secret` key, merge, then re-point the tunnel (DEPLOY.md) and run `tests/gateway_smoke.sh https://avalon.blu3berry.com`.
- Archive the change after review and merge.
