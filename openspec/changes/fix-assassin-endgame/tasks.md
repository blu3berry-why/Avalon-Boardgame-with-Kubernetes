# Tasks

All paths are relative to `avalon-spring/`. The gate is `./gradlew test`.

## 1. Assassin endgame

- [x] 1.1 Add the derived assassin-phase / game-over helpers and make the 3rd good score open the assassin phase (or set `GOOD` when nobody is the Assassin); verify with `LobbyAdventureVoteTest` cases for both paths
- [x] 1.2 Reject `select`, `vote` and `voteOnAdventure` with `ConflictException` while the game is in the assassin phase or has a winner; verify with one test per action
- [x] 1.3 Add the `assassinGuess` Lobby extension (caller must be the Assassin, game must be in the assassin phase, guessed name must exist, sets `assassinHasGuessed` and the winner) and route `GameService.guess` through it; verify with `LobbyAssassinGuessTest` covering every scenario in `specs/game/assassin-endgame`

## 2. Caller identity on game actions

- [x] 2.1 Add `VoteRequest(uservote, username?)`; `/vote` and `/adventureVote` build the `SingleVote` from the `Avalon-Header-Logged-In-User-Username` header (body `username` ignored), and `/assassin` passes the header user to `IGameService.guess`; verify with `GameControllerIdentityTest`
- [x] 2.2 Verify the controller binding with a standalone MockMvc test for `GameController` (`GameControllerIdentityTest`): header user wins over body user, a body without `username` is accepted, a missing header gives 4xx and reaches no game logic

## 3. Role visibility

- [x] 3.1 Make Oberon see no one in `sees_impl`; verify with one `LobbySeesTest` per rule in `specs/game/role-visibility` (Merlin/Mordred, Percival sees exactly Merlin+Morgana, evil does not see Oberon, Oberon sees no one, Arnold sees no one)

## 4. Next game and Arnold

- [x] 4.1 Allow `start` on a lobby with a winner: remember the previous Arnold, reset the game state, deal roles, and make the previous Arnold the first king if still in the lobby; an in-progress lobby still gets 409; verify with `LobbyStartTest` cases for every scenario in `specs/lobby/next-game`

## 5. Integration

- [x] 5.1 Run `./gradlew test` and confirm the new test classes actually executed (not UP-TO-DATE) in `build/test-results/test`
- [x] 5.2 Run `openspec validate fix-assassin-endgame` and confirm it passes

## Workflow follow-up

- Bump the `avalon-spring` submodule pointer in the parent repo once the submodule branch is merged upstream.
- Mobile: a "play again" action that re-calls `/lobby/{code}/start`, so Arnold's ability is reachable.
- Device E2E (roadmap M1-8) covers the assassin flow against prod.
- Archive the change after review and merge.
