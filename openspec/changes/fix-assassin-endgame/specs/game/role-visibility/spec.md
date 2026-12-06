# Spec Delta

## Purpose

Defines what each role learns about other players when it looks at its character, so hidden information matches the board game's rules for every role shipped in v1.

## ADDED Requirements

### Requirement: Merlin sees evil except Mordred
Merlin SHALL see every evil player except Mordred. Oberon is visible to Merlin.

#### Scenario: Full table with Mordred and Oberon
- **WHEN** Merlin looks at their character in a game with Assassin, Morgana, Mordred, Oberon and a Minion
- **THEN** Merlin sees Assassin, Morgana, Oberon and the Minion, and does not see Mordred

### Requirement: Percival sees Merlin and Morgana without telling them apart
Percival SHALL see exactly the players who are Merlin or Morgana, as a plain list of names that carries no role information.

#### Scenario: Both Merlin and Morgana in the game
- **WHEN** Percival looks at their character in a game with Merlin and Morgana
- **THEN** Percival sees exactly those two names and nothing that says which is which

### Requirement: Oberon is hidden from evil and sees no one
Evil players other than Oberon SHALL see each other but not Oberon. Oberon SHALL see no one.

#### Scenario: Evil player looks at the table
- **WHEN** the Assassin looks at their character in a game with Morgana, Mordred and Oberon
- **THEN** the Assassin sees Morgana and Mordred, not Oberon and not themself

#### Scenario: Oberon looks at the table
- **WHEN** Oberon looks at their character
- **THEN** Oberon sees no one

### Requirement: Loyal servants and Arnold see no one
Servants of Arthur and Arnold SHALL see no one during the game.

#### Scenario: Arnold looks at the table
- **WHEN** Arnold looks at their character
- **THEN** Arnold sees no one
