# tests

- `full_game.py` plays full Avalon games against **avalon-spring** (roadmap M1-8 dry run).
- `gameLogic/*.py` and `tester.py` target the retired Heroku Ktor server. They are kept for reference only and are not maintained.

## How to run

You need Python 3.10 with `requests` (`pip install requests`). For local mode you also need Docker and a JDK 17.

```sh
git submodule update --init avalon-spring

# Local: starts Mongo (mongo:4.4.18) in Docker and the avalon-spring jar on free ports,
# and tears both down afterwards. Builds the jar with gradlew if build/libs is empty.
JAVA_HOME="C:/Program Files/Java/jdk-17" python tests/full_game.py

# An avalon-spring that is already running (identity via the Avalon-Header-Logged-In-User-Username header):
python tests/full_game.py --base-url http://localhost:8080 --mongo-container <its mongo container>

# Through the gateway: registers and logs in the test users via /register + /login, sends a Bearer token:
python tests/full_game.py --base-url https://avalon.example --gateway
```

One lobby of 5 players, with Assassin and Arnold enabled, plays these games in a row. Each new game is started with "play again" in the same lobby:

| | Scenario | Asserts |
|---|---|---|
| a | Evil wins on 3 failed quests | each quest's score; winner `EVIL`; select/vote rejected (409) afterwards; restarting a running game is rejected |
| b | 3 successes, then the assassin guesses wrong | no winner yet (assassin phase); game actions and non-assassin guesses rejected; winner `GOOD`; a second guess is rejected |
| c | 3 successes, then the assassin guesses Merlin | as b, winner `EVIL` |
| d | Play again | on every restart, last game's Arnold is the first king. If Arnold always happened to be the first player (the default king), extra games are played until the check means something |

The script prints one line per scenario. It exits `0` only if all four scenarios ran and passed. A failure or a skipped scenario exits `1`, and a setup error exits `2`.

### Known server gaps the script works around

- **`PUT /lobby/{code}/settings` is broken.** It calls itself, so the request fails with StackOverflowError and HTTP 500, and it takes no body. The script tries the endpoint first, then writes the settings straight into Mongo with `docker exec <container> mongo`. Local mode knows the container. For `--base-url`, pass `--mongo-container`. Without it, b, c and d are skipped and the run fails.
- **Rejected team votes are not exercised.** After a rejection the server checks the team size against `limits[currentRound]`, but it reports `playerSelectNum` from `limits[selectionRound]`, and the two disagree. With 5 players, after one rejection the king is told to pick 2 but must pick 3. The script always approves, so it plays around this bug.
- **`--gateway` assumes the gateway forwards the caller's identity.** The ForwardAuth `/auth` in this repo only validates the token. It does not set `Avalon-Header-Logged-In-User-Username`, so avalon-spring may answer 400 behind it.
