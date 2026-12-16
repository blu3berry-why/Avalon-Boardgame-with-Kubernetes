# Tasks

## 1. ForwardAuth guest login

- [ ] 1.1 Extract the `/login` token issuance into one helper used by `/login` and `/guest`; verify the existing `/login` tests still pass
- [ ] 1.2 Add `POST /guest` per the design.md contract (trim + NFC, 1–20 letters/digits/space/`_`/`-`, `<nickname>#<4 digits>` from `secrets.randbelow`, `guest: true` claim and response field); verify with new tests in `ForwardAuth/tests/test_auth.py` for a valid (accented) guest, each invalid-nickname case and the missing/non-string/non-object bodies
- [ ] 1.3 Make `/register` return 400 JSON for a username containing `#`; verify with a test that also checks no user was created
- [ ] 1.4 Verify `/auth` unchanged: tests that a `/guest` token passes `/auth` with the username header and an expired guest token gets 401

## 2. Routing

- [ ] 2.1 Route `POST /guest` to forwardauth next to `/login` in `deploy/k8s/30-gateway.yaml` (and its header comment), `helm/forwardauth/templates/ingressRoute.yaml` and `ForwardAuth/yamls/ingressRoute.yaml`; verify by grep that every file routing `/login` also routes `/guest`
- [ ] 2.2 Add a `/guest` call beside the login one in `tests/gateway_smoke.sh` and update the routing table in `deploy/README.md`; verify with `bash -n tests/gateway_smoke.sh`

## 3. Gate

- [ ] 3.1 Run `python -m pytest ForwardAuth/tests -q` in a fresh venv from `ForwardAuth/requirements-dev.txt`; verify all tests pass

## Workflow follow-up

- Run `tests/gateway_smoke.sh https://avalon.blu3berry.com` after deploy (owner).
- Archive after review and merge (owner).
