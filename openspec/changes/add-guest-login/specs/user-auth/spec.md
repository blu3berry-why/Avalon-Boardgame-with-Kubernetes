# Spec Delta

## ADDED Requirements

### Requirement: Guest login issues a token for a nickname
`POST /guest` with a JSON body `{"nickname": <string>}` SHALL trim the nickname and, when it is valid, return 200 with a JSON body `{"username": <username>, "token": <JWT>, "guest": true}`. The username SHALL be the trimmed nickname followed by `#` and four random zero-padded decimal digits. Guests SHALL NOT be stored as users.

#### Scenario: Valid nickname
- **WHEN** a client posts `{"nickname": "  Ádám  "}` to `/guest`
- **THEN** the response is 200 with `guest` = `true` and a `username` matching `Ádám#` followed by four digits

#### Scenario: Guest is not stored
- **WHEN** a guest logs in with a nickname
- **THEN** no user record is created, and `/login` with the guest's username returns 404

### Requirement: Guest token claims
A guest token SHALL carry the same claims as a `/login` token (`username`, `expire` and `exp`, expiring 24 hours after issue) plus `"guest": true`, and SHALL be signed with the same key.

#### Scenario: Guest token contents
- **WHEN** a guest logs in as `Ádám`
- **THEN** the token decodes with the signing key to the returned username, `guest` = `true`, and `expire`/`exp` about 24 hours after issue

### Requirement: Guest nickname validation
After trimming, a guest nickname SHALL be 1 to 20 characters long, and every character SHALL be a Unicode letter, a decimal digit, a space, `_` or `-`. `POST /guest` SHALL return 400 with a JSON `{"message": <text>}` body when the nickname is invalid, when the field is missing or not a string, or when the body is not a JSON object.

#### Scenario: Invalid nickname
- **WHEN** a client posts a nickname that is empty or only spaces, is longer than 20 characters, or contains `#`, `.`, `@` or a tab
- **THEN** the response is 400 with a JSON body containing `message`

#### Scenario: Missing or non-string nickname
- **WHEN** a client posts `{}`, `{"nickname": 5}`, a JSON array or a non-JSON body to `/guest`
- **THEN** the response is 400 with a JSON body containing `message`

### Requirement: Guest tokens are validated like login tokens
`GET /auth` SHALL accept a valid, unexpired guest token exactly like a login token, returning 200 with the guest's username in `Avalon-Header-Logged-In-User-Username`, and SHALL reject an expired guest token with 401.

#### Scenario: Guest token passes the gateway check
- **WHEN** `/auth` receives a token issued by `/guest` for `Ádám#0042`
- **THEN** the response is 200 with `Avalon-Header-Logged-In-User-Username: Ádám#0042`

#### Scenario: Expired guest token
- **WHEN** `/auth` receives a correctly signed guest token whose expiry has passed
- **THEN** the response is 401

### Requirement: Registered usernames cannot contain `#`
`POST /register` SHALL return 400 with a JSON `message` body when the username contains `#`, so no account can take a guest's username.

#### Scenario: Username with `#`
- **WHEN** a client posts `{"username": "alice#1234", "password": "pw"}` to `/register`
- **THEN** the response is 400 with a JSON body containing `message`, and no user is created
