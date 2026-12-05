# fix-assassin-endgame — design (draft)

Goal: the game ends correctly — after the 3rd successful quest the assassin guesses Merlin before good is declared the winner.

## Decisions from the board

- Decision: Minden, Arnolddal együtt (v1 ships every role: Merlin, Assassin, Percival, Morgana, Mordred, Oberon, Arnold) — Matyi, 2026-12-05, project-board #32
- Arnold, owner's words (2026-12-05): "Arnold's ability is that he starts the next game as king. Otherwise he is just a servant of Arthur."

## What this means for the plan

- `checkWinGood()` (AdventureVote.kt) must move the game to an assassin phase instead of ending it; set `assassinHasGuessed` and decide the winner from the guess.
- `/assassin` must check the caller is the assassin (from the identity header, not the body) and that the game is in the assassin phase.
- All roles are in scope, so role visibility rules (Percival sees Merlin+Morgana, Mordred hidden from Merlin, Oberon hidden from evil) need a test each. Arnold has no ability in code today — confirm what Arnold does before release.
- Also from the exploration: `/vote` and `/adventureVote` trust the username in the body; fix together.

(The Arnold question above is answered by the owner's quote under the board decisions.)

## Context

Code lives in the `avalon-spring` submodule (`Avalon-3-Spring`). Game rules are Kotlin extension functions on the `Lobby` Mongo document (`model/db/lobby/extensions/*`). `GameService` loads a lobby, calls one extension, and saves it. A lobby holds exactly one game: `start_impl` rejects a lobby whose `info.started` is true, and nothing resets a lobby. So there is no "next game" today.

The current mobile client (`Avalon-mobile`, `GameViewModel`) already works out the assassin phase on its own: `scores.count(GOOD) >= 3 && !assassinHasGuessed && winner == NOT_DECIDED`. Its JSON config sets `ignoreUnknownKeys = true`, and it still sends `SingleVote(username, uservote)` to `/vote` and `/adventureVote`.

## Goals / Non-Goals

**Goals:**
- Server behaviour that matches what the mobile client already expects for the endgame, so the client needs no change for M1.
- Each role-visibility rule pinned by its own test.
- The smallest "next game in the same lobby" that lets Arnold's ability exist.

**Non-Goals:**
- Making the identity header trustworthy (gateway header stripping is roadmap M1-1).
- A "play again" button on mobile.
- Fixing the other routes that trust a client-supplied identity (`/lobby/{code}/start`, `/user/{username}` GET). Out of this change.

## Decisions

1. **The assassin phase is derived, not stored.** `inAssassinPhase = winner == NOT_DECIDED && goodScores >= 3 && !assassinHasGuessed`. *Alternative:* a new `Info.assassinPhase` field. Rejected: it duplicates state the client already derives the same way, adds a Mongo field, and can drift out of sync.
2. **No assassin in the game → good wins immediately.** The Assassin is an optional setting today (`settings.assassin`). Without one, nobody could ever guess and the game would hang. *Alternative:* let any evil player guess. Rejected: it isn't in the rules and the board didn't ask for it.
3. **Game actions are closed once good has three successes or there is a winner.** `select`, `vote` and `voteOnAdventure` throw `ConflictException` when the game is over or in the assassin phase. This stops late votes from moving the king or adding rounds after the game has been decided.
4. **The guess rule moves into a `Lobby` extension** (`assassinGuess_impl(guess, username)`), next to the other rules, and `GameService.guess` just loads, calls and saves it, like the other actions. An unknown guessed name becomes a 409 instead of the current `NoSuchElementException` (500).
5. **Vote endpoints read the header and take a request DTO** `VoteRequest(uservote: Boolean, username: String? = null)`. `username` is accepted only so the current mobile client keeps working, and it is ignored. The controller builds `SingleVote(headerUser, uservote)` at the HTTP boundary, so the service signatures and the stored shape are unchanged. *Alternative:* keep `SingleVote` as the body type. Rejected: it requires `username`, which would keep the body field mandatory.
6. **Next game = `start` on a finished lobby.** `start_impl` now allows a lobby whose `winner != NOT_DECIDED`. Before resetting, it reads the previous game's Arnold from `userRoles`. It then resets the game state (fresh `Info` keeping `playersName`, cleared votes, adventure votes and roles, `selectionRound = 1`) and deals roles as usual. If the previous Arnold is still in `playersName`, they become king; otherwise `playersName[0]`, as today. *Alternative:* store `nextGameKing` on the lobby when a game ends. Rejected: games end on four different paths (3 fails, 5 rejected teams, the guess, good without an assassin). Reading the old `userRoles` at restart needs no new field and no hook on any of them.
7. **Oberon sees no one** (was: the other evil players). The board rule says Oberon "does not see them"; the old code had it backwards.

## Risks / Trade-offs

- [The identity header can be spoofed until M1-1 strips client-supplied headers] → Already tracked as roadmap M1-1. This change is correct behind the gateway.
- [Restarting resets `Info` in place: a client still polling the old game sees round 1 again] → Acceptable for M1. The mobile client re-reads the full state on every poll.
- [Arnold's next-game ability only works if the group re-uses the lobby, and mobile has no "play again" button yet] → Arnold's ability is invisible until mobile adds that button. Listed as follow-up.

## Migration Plan

No data migration. Existing lobby documents load unchanged (no new fields). Rollback is a redeploy of the previous image.
