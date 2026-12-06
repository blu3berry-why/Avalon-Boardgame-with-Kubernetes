# Avalon roadmap

> **What this is:** the order in which Avalon becomes a game friends actually play. It covers both
> repos: this backend (`Avalon-Boardgame-with-Kubernetes`) and the client (`Avalon-mobile`). It lists
> milestones (the epics) and a ranked list of work items inside each. It does **not** hold execution
> detail: that lives in the OpenSpec change (`openspec/changes/<slug>/`) in whichever repo owns it.
>
> **One rule:** work on the highest unfinished milestone. Anything else needs a one-line reason in
> the PR. Platform work (the last section) is capped at roughly one item in five.
>
> **Sizes:** S ≤ 1 session · M 2–4 sessions · L more. **Status:** todo · in progress · done · blocked.
> **Kind:** ops (configuration, no code) · code (an OpenSpec change) · e2e (a device run against prod) ·
> decision (the owner or the board). **Repo:** be = backend · mob = Avalon-mobile.

## Where we are (2026-12-05)

- Backend: runs on the Pi's k3s via Argo CD, with arm64 images built in CI (#5, #6). Login does not
  work on the live deploy: the auth service is not routed, and avalon-spring trusts the identity
  header and the username in the request body.
- Game logic: after the 3rd successful quest, good wins immediately. The assassin phase is never
  reached.
- Client: the KMP migration is done (auth, lobby, game, profile on `main`). There is no CI, a release
  build can't reach a server (both flavors point at `localhost`), errors are dead ends, and there is
  no iOS host or web target.

Nobody has played a full game on it yet. As with Re-Claw, the bottleneck is **a first real game, not
features**. M1 comes before anything that only matters once people install it themselves.

Decisions: project-board #29–39 (2026-12-05), recorded in the `design.md` of each change below.
Owner, 2026-12-06: the end screen shows only your own role. No endpoint reveals the other players' roles, not even after the game.

## M1 — One full game at one table, against the live server *(current)*

**Done when** 5+ people at one table play a full round to the end (including the assassin guess),
each on their own Android phone running a sideloaded release build against `avalon.blu3berry.com`.

| # | Item | Kind | Repo | Size | Status | Notes |
|---|---|---|---|---|---|---|
| 1 | `deploy-auth-gateway-k3s`: IngressRoute + forwardAuth Middleware, auth service as its own Deployment, `JWT_SECRET` as a k8s secret, strip client-supplied identity headers (#38) | code | be | M | todo | Decision on `ba/deploy-auth-gateway-k3s`. Reuse the ForwardAuth code from `feat/add-auth-gateway`; its docker-compose Traefik part is superseded |
| 2 | `fix-assassin-endgame`: assassin phase after the 3rd success, `/assassin` checks caller + phase; `/vote` and `/adventureVote` take the user from the identity header, not the body | code | be | M | todo | Decision on `ba/fix-assassin-endgame` (#32). Needs item 1 for the header to be trustworthy |
| 3 | **What does Arnold do?** Decided 2026-12-06: a loyal servant with no power in the game; his player is the first king of the next game in the same lobby | decision | — | S | done | Built in Avalon-3-Spring #15 (via be #8) |
| 4 | Role visibility tests: Percival sees Merlin+Morgana, Mordred hidden from Merlin, Oberon hidden from evil | code | be | S | todo | Part of `fix-assassin-endgame` (#32: all roles ship in v1) |
| 5 | Mobile CI: a green-build gate (`work-plan.md` Phase 1) | code | mob | S | todo | Every later mobile item verifies through it |
| 6 | Mobile release config: production flavor at `https://avalon.blu3berry.com`, signed release, network config, `forwardauth-api.yaml` 403→401 (`work-plan.md` Phase 4) | code | mob | S | todo | Needs item 1 for the 401 contract |
| 7 | `game-table-polish`: design-system layers (tokens → atoms → molecules → screens) + error/loading states that can be dismissed and retried (`work-plan.md` Phase 3, minus the visual identity) | code | mob | M | todo | Decision on `ba/game-table-polish` (#31 #35). Looks can wait; the layering is non-negotiable for v1 |
| 8 | Dry run: two or three phones, full round, against prod | e2e | both | S | todo | Uses `tests/` scripts first, then devices |
| 9 | **The real game night** + fix what it finds | e2e | both | M | todo | Done = M1 done |

## M2 — Friends install it themselves

**Done when** a friend who wasn't at the M1 table installs the game from the Play closed-testing
link, logs in as a guest, and plays a full round, including dropping out and rejoining.

Decisions: `ship-friends-build` (#29 #30 #33 #34 #39), on `ba/ship-friends-build`.

| # | Item | Kind | Repo | Size | Status | Notes |
|---|---|---|---|---|---|---|
| 1 | Google Play developer account + closed-testing track + store listing (#30) | ops | — | S | todo | New for Matyi. Account verification can take days: start it early |
| 2 | Guest login: nickname only, guest identity issued by the auth service (#33) | code | both | M | todo | |
| 3 | Rejoin: Android/iOS store the lobby code and rejoin automatically; web rejoins by lobby code; guests rejoin by nickname + lobby code (#34) | code | both | M | todo | |
| 4 | SSE for game state; actions stay HTTP; re-fetch full state on reconnect (#39) | code | both | M | todo | Replaces the 2 s polling. Moved here from M1: polling is fine at one table |
| 5 | Pi RAM check with the extra auth Deployment + SSE connections | ops | be | S | todo | `STRATEGY.md`: below ~2 GB free = stop adding |
| 6 | Remote game with friends who installed from Play | e2e | both | S | todo | Done = M2 done |

## M3 — Web and iOS

**Done when** one game has players on Android, iOS and a browser at the same time.

| # | Item | Kind | Repo | Size | Status | Notes |
|---|---|---|---|---|---|---|
| 1 | Adaptive layout (phone / tablet / wide), as in chirp and Re-Claw (#29) | code | mob | M | todo | Builds on M1-7's design layers |
| 2 | Web target (wasm/js) reachable by link (#29) | code | mob | L | todo | No web target exists today |
| 3 | iOS app shell: `iosApp/` Xcode project + Swift entry point (`work-plan.md` Phase 5) | code | mob | M | todo | Needs a Mac; the framework link step has never run |
| 4 | iOS distribution: Apple developer account, TestFlight | ops | — | S | todo | |
| 5 | Mixed-platform game | e2e | both | S | todo | Done = M3 done |

## M4 — Remote play and looks

**Done when** a game played entirely remotely feels finished: it looks like Avalon and players can
follow what happened.

| # | Item | Kind | Repo | Size | Status | Notes |
|---|---|---|---|---|---|---|
| 1 | Visual identity: launcher icon, app theme, Cinzel font, per-role art (the old `app/` had `ic_morgana`) | code | mob | M | todo | Touches the design layer only, thanks to M1-7 |
| 2 | Vote history / game log | code | both | M | todo | Not needed at a table (#31) |
| 3 | Remote-play extras (whatever the M2 remote game showed was missing) | decision | — | S | todo | Board, after M2-6 |

## Platform lane (capped: about 1 item in 5)

| Item | Repo | Size | Status | Notes |
|---|---|---|---|---|
| Data-layer tests: repositories, token storage, status-code table, bearer interceptor (`work-plan.md` Phase 2) | mob | M | todo | |
| Compose UI tests + remove the legacy `app/` module (`work-plan.md` Phase 6) | mob | M | todo | |
| Stronger password hashing (PBKDF2 1000 iterations today) + hash migration | be | M | todo | Non-goal of `add-auth-gateway` |
| Login rate limiting, refresh tokens | be | M | todo | |
| gunicorn instead of Flask's built-in server for ForwardAuth | be | S | todo | |
| Sync the MVI scaffolding with Re-Claw | mob | S | todo | Flagged by the migration sessions |
| Close or rebase `feat/add-auth-gateway` once M1-1 has taken its ForwardAuth code | be | S | todo | |
| Draft PR #3 (dev container): merge or close | be | S | todo | |

## Maintenance

- Reprioritising = moving a row. Do it in a `docs(roadmap): …` commit; no other file needs to change.
- `Avalon-mobile/docs/work-plan.md` predates the 2026-12-05 board decisions. Its phases are mapped to
  rows above; where the order differs, this file wins.
- When an item becomes an OpenSpec change, put the slug in Notes. When the change is archived, set
  the item to done.
- Open questions go on project-board (project `avalon`), with the feature slug = the change name.
