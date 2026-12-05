# Spec Delta

## Purpose

Makes every in-game action act as the authenticated caller named by the gateway's identity header, so one player cannot vote, select or guess as another.

## ADDED Requirements

### Requirement: Team votes are cast as the header identity
A team vote SHALL be recorded for the user named in the `Avalon-Header-Logged-In-User-Username` header. Any `username` in the request body SHALL be ignored.

#### Scenario: Body names a different player
- **WHEN** caller `alice` posts a team vote whose body says `username: "bob"`
- **THEN** the vote is recorded for `alice` and `bob` has not voted

#### Scenario: Body omits the username
- **WHEN** caller `alice` posts a team vote whose body contains only `uservote`
- **THEN** the vote is recorded for `alice`

### Requirement: Quest votes are cast as the header identity
A quest vote SHALL be recorded for the user named in the identity header. Any `username` in the request body SHALL be ignored, so a player who is not on the quest cannot vote by naming a chosen player.

#### Scenario: Unchosen caller names a chosen player
- **WHEN** caller `carol`, who is not on the quest, posts a quest vote whose body says `username: "alice"` and `alice` is on the quest
- **THEN** the request is rejected with 409 and no vote is recorded for `alice`

### Requirement: Game actions require the identity header
Team vote, quest vote and assassin guess requests without the identity header SHALL be rejected without changing game state.

#### Scenario: Vote without the header
- **WHEN** a team vote is posted with no `Avalon-Header-Logged-In-User-Username` header
- **THEN** the request is rejected with a 4xx status and no vote is recorded
