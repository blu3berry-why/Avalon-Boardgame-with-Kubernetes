# Spec Delta

## Purpose

Lets a group play another game in the same lobby once a game has ended, and carries Arnold's one ability, being the first king of that next game, from one game to the next.

## ADDED Requirements

### Requirement: A finished lobby can start its next game
Starting a lobby whose game has a winner SHALL begin a new game with the same players and settings: fresh scores, rounds, votes and newly dealt roles. Starting a lobby whose game is still in progress SHALL still be rejected with a conflict error.

#### Scenario: Start after a game has ended
- **WHEN** the lobby's game has a winner and the lobby is started again
- **THEN** a new game begins with `winner` `NOT_DECIDED`, all scores `UNDECIDED`, `assassinHasGuessed` false, round 1, and every player dealt a role

#### Scenario: Start while a game is in progress
- **WHEN** the lobby's game is started and has no winner, and the lobby is started again
- **THEN** the request is rejected with 409

### Requirement: Arnold is the first king of the next game
When a lobby starts its next game, the player who was Arnold in the game that just ended SHALL be the first king, if that player is still in the lobby. Otherwise the usual first king SHALL be used.

#### Scenario: Arnold stays for the next game
- **WHEN** a game where `dave` was Arnold ends and the lobby starts its next game with `dave` still in it
- **THEN** `dave` is the king of the first round

#### Scenario: Arnold left the lobby
- **WHEN** a game where `dave` was Arnold ends, `dave` leaves, and the lobby starts its next game
- **THEN** the first player in the lobby is the king of the first round

#### Scenario: No Arnold in the previous game
- **WHEN** a game without Arnold ends and the lobby starts its next game
- **THEN** the first player in the lobby is the king of the first round

### Requirement: Arnold has no power during the game
Arnold SHALL be on the good side and SHALL play exactly like a loyal servant of Arthur during the game in which they hold the role.

#### Scenario: Arnold during a first game
- **WHEN** a lobby starts its first game and a player is dealt Arnold
- **THEN** the first king is chosen the usual way and Arnold's team is good
