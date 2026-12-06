# Spec Delta

## Purpose

Defines how a game ends once good has completed three quests: the assassin phase, who may make the guess, and how the guess decides the winner.

## ADDED Requirements

### Requirement: Third successful quest opens the assassin phase
When a quest result brings good to three successful quests and a player holds the Assassin role, the game SHALL enter the assassin phase: the winner stays undecided and `assassinHasGuessed` stays false.

#### Scenario: Third success with an assassin in the game
- **WHEN** the last chosen player votes on a quest that succeeds, two quests have already succeeded, and one player is the Assassin
- **THEN** the quest is scored GOOD, `winner` is `NOT_DECIDED` and `assassinHasGuessed` is false

#### Scenario: Third success with no assassin in the game
- **WHEN** good reaches three successful quests and no player holds the Assassin role
- **THEN** `winner` is `GOOD` immediately

### Requirement: Game actions are closed after good's third success
While the game is in the assassin phase or has a winner, team selection, team votes and quest votes SHALL be rejected with a conflict error.

#### Scenario: Team vote during the assassin phase
- **WHEN** a player votes on a team while the game is in the assassin phase
- **THEN** the request is rejected with 409 and the game state is unchanged

#### Scenario: Team selection during the assassin phase
- **WHEN** the king selects a team while the game is in the assassin phase
- **THEN** the request is rejected with 409

### Requirement: Only the assassin may guess, and only in the assassin phase
An assassin guess SHALL be accepted only when the caller (from the identity header) holds the Assassin role and the game is in the assassin phase; otherwise it SHALL be rejected with a conflict error and the game state left unchanged.

#### Scenario: A non-assassin guesses
- **WHEN** a player who is not the Assassin submits a guess during the assassin phase
- **THEN** the request is rejected with 409 and `winner` stays `NOT_DECIDED`

#### Scenario: The assassin guesses before the assassin phase
- **WHEN** the Assassin submits a guess while good has fewer than three successful quests
- **THEN** the request is rejected with 409

#### Scenario: The assassin guesses a second time
- **WHEN** the Assassin submits a guess after already having guessed
- **THEN** the request is rejected with 409 and the winner does not change

#### Scenario: The guess names a player who is not in the game
- **WHEN** the Assassin guesses a name that no player in the game has
- **THEN** the request is rejected with 409 and the assassin may guess again

### Requirement: The assassin's guess decides the winner
An accepted guess SHALL set `assassinHasGuessed` to true and set the winner: `EVIL` if the guessed player is Merlin, `GOOD` otherwise.

#### Scenario: The assassin finds Merlin
- **WHEN** the Assassin guesses the player who is Merlin
- **THEN** `winner` is `EVIL` and `assassinHasGuessed` is true

#### Scenario: The assassin misses Merlin
- **WHEN** the Assassin guesses a player who is not Merlin
- **THEN** `winner` is `GOOD` and `assassinHasGuessed` is true
