# Spec Delta

## ADDED Requirements

### Requirement: Public guest route
The gateway SHALL forward `POST /guest` to the auth service without requiring a token, exactly like `POST /login` and `POST /register`, and return the auth service's status code and body unchanged.

#### Scenario: Guest login reaches the auth service
- **WHEN** a client sends `POST /guest` with a valid nickname and no `Authorization` header
- **THEN** the client receives the auth service's 200 response containing `username`, `token` and `guest`

#### Scenario: Guest token opens protected routes
- **WHEN** a client sends `POST /lobby/create` with the bearer token returned by `/guest`
- **THEN** the game service receives the request and the client receives the game service's response
