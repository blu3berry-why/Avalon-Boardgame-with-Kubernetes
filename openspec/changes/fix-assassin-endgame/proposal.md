# Proposal

## Why

Nobody can finish a real game yet: after the 3rd successful quest `checkWinGood()` declares good the winner on the spot. The assassin never gets to guess, and `/assassin` accepts a guess from anyone at any time. `/vote` and `/adventureVote` also trust a username in the request body, so any player can vote as someone else. M1's "done" bar is a full round played to the end, including the assassin guess (roadmap M1-2), with every role shipped (board #32, roadmap M1-3/M1-4). So the endgame, caller identity and role rules have to be right before the game night.

## What Changes

- After the 3rd successful quest the game enters an **assassin phase** instead of ending: `winner` stays `NOT_DECIDED` and `assassinHasGuessed` stays `false`. If no player holds the Assassin role, good wins straight away.
- `/game/{code}/assassin` takes the caller from the `Avalon-Header-Logged-In-User-Username` header and accepts the guess only when the caller is the Assassin and the game is in the assassin phase. The guess sets `assassinHasGuessed = true` and decides the winner: Merlin guessed → evil, anyone else → good. An unknown player name is rejected with 409 instead of a 500.
- Team select, team vote and quest vote are rejected (409) while the game is in the assassin phase or already has a winner.
- `/game/{code}/vote` and `/game/{code}/adventureVote` take the voter from the identity header. The body's `username` field is still accepted (the mobile client sends it today) but ignored. Not breaking: the JSON shape is unchanged.
- Role visibility is fixed and pinned by tests: Percival sees Merlin and Morgana and can't tell them apart; Merlin doesn't see Mordred; Oberon is hidden from the other evil players and **no longer sees them** (behavior fix: today Oberon sees the other evil players).
- **Arnold**: a loyal servant during the game (no knowledge, no power). A lobby whose game has ended can be started again; in that next game the player who was Arnold is the first king.

## Capabilities

### New Capabilities
- `game/assassin-endgame`: how a game ends after three successful quests: the assassin phase, who may guess, and how the guess decides the winner.
- `game/action-identity`: game actions (select, vote, quest vote, assassin guess) act as the authenticated caller from the identity header, never as a name in the body.
- `game/role-visibility`: what each role sees about the others at the start of a game.
- `lobby/next-game`: starting another game in a lobby whose game has ended, including Arnold's first-king ability.

### Modified Capabilities
- None (no main specs exist yet).

## Impact

- Code: `avalon-spring` (submodule `Avalon-3-Spring`): `model/db/lobby/extensions/{AdventureVote,Vote,Select,Sees,StartLobby}.kt`, a new assassin-guess extension, `GameService`, `IGameService`, `GameController`, and a new vote request DTO.
- API: `/vote`, `/adventureVote`, `/assassin` now require the identity header (the gateway sets it, roadmap M1-1). `/lobby/{code}/start` now also works on a finished lobby. No response-shape changes, and `Info` gains no fields.
- Mobile client: no change required. It already works out the assassin phase from `scores` + `assassinHasGuessed` + `winner`, and ignores unknown keys. A "play again" button that re-calls `/start` is a follow-up on the mobile side.
- Trust: the header is only trustworthy once the gateway strips client-supplied identity headers (roadmap M1-1).
