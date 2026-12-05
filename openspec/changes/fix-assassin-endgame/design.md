# fix-assassin-endgame — design (draft)

Goal: the game ends correctly — after the 3rd successful quest the assassin guesses Merlin before good is declared the winner.

## Decisions from the board

- Decision: Minden, Arnolddal együtt (v1 ships every role: Merlin, Assassin, Percival, Morgana, Mordred, Oberon, Arnold) — Matyi, 2026-12-05, project-board #32

## What this means for the plan

- `checkWinGood()` (AdventureVote.kt) must move the game to an assassin phase instead of ending it; set `assassinHasGuessed` and decide the winner from the guess.
- `/assassin` must check the caller is the assassin (from the identity header, not the body) and that the game is in the assassin phase.
- All roles are in scope, so role visibility rules (Percival sees Merlin+Morgana, Mordred hidden from Merlin, Oberon hidden from evil) need a test each. Arnold has no ability in code today — confirm what Arnold does before release.
- Also from the exploration: `/vote` and `/adventureVote` trust the username in the body; fix together.
