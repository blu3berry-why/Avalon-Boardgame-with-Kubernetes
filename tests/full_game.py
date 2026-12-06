#!/usr/bin/env python3
"""Play full Avalon games against avalon-spring (roadmap M1-8 dry run).

Scenarios, all in one lobby of 5 players, each game started with "play again":
  a) evil wins on 3 failed quests
  b) good reaches 3 successes, the assassin guesses wrong -> good wins
  c) good reaches 3 successes, the assassin guesses Merlin -> evil wins
  d) next game: whoever was Arnold in the game that just ended is the first king

Modes:
  python tests/full_game.py                      # local: Mongo in Docker + the avalon-spring jar
  python tests/full_game.py --base-url URL       # an already running avalon-spring
  python tests/full_game.py --base-url URL --gateway   # through the gateway: /register + /login, Bearer token

Exit code 0 only if every scenario ran and every assertion passed.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

import requests

IDENTITY_HEADER = "Avalon-Header-Logged-In-User-Username"
REPO_ROOT = Path(__file__).resolve().parent.parent
SPRING_DIR = REPO_ROOT / "avalon-spring"
MONGO_IMAGE = "mongo:4.4.18"  # same pin as docker-compose.yml
MONGO_DB = "Archimedes"  # avalon-spring application.properties
PLAYER_COUNT = 5
SETTINGS = {
    "assassin": True,
    "arnold": True,
    "mordred": False,
    "morgana": False,
    "oberon": False,
    "percival": False,
}
EVIL_ROLES = {"ASSASSIN", "MORGANA", "MORDRED", "OBERON", "MINION_OF_MORDRED"}
MAX_EXTRA_GAMES = 8


class ScenarioSkipped(Exception):
    pass


def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


# --------------------------------------------------------------------------- HTTP


class Api:
    def __init__(self, base_url: str, gateway: bool):
        self.base = base_url.rstrip("/")
        self.gateway = gateway
        self.http = requests.Session()
        self.tokens: dict[str, str] = {}

    def _headers(self, user: str | None) -> dict:
        if user is None:
            return {}
        if self.gateway:
            return {"Authorization": f"Bearer {self.tokens[user]}"}
        return {IDENTITY_HEADER: user}

    def call(self, method: str, path: str, user: str | None = None, body=None, expect: int = 200):
        response = self.http.request(
            method, self.base + path, headers=self._headers(user), json=body, timeout=30
        )
        check(
            response.status_code == expect,
            f"{method} {path} as {user}: expected {expect}, got {response.status_code}: {response.text[:300]}",
        )
        try:
            return response.json()
        except ValueError:
            return response.text

    def login(self, user: str, password: str) -> None:
        response = self.http.post(
            self.base + "/register", json={"username": user, "password": password}, timeout=30
        )
        check(response.status_code in (200, 409), f"/register {user}: {response.status_code} {response.text[:200]}")
        data = self.call("POST", "/login", body={"username": user, "password": password})
        check(isinstance(data, dict) and data.get("token"), f"/login {user}: no token in {data!r}")
        self.tokens[user] = data["token"]

    # game endpoints
    def info(self, code: str) -> dict:
        return self.call("GET", f"/game/{code}", self.any_user())

    def role(self, code: str, user: str) -> str:
        return self.call("GET", f"/game/{code}/character", user)["name"]

    def any_user(self) -> str | None:
        # The gateway authenticates every route; local mode doesn't need an identity for reads.
        return next(iter(self.tokens), None) if self.gateway else None


# --------------------------------------------------------------------------- game driving


class Lobby:
    def __init__(self, api: Api, players: list[str], mongo_container: str | None):
        self.api = api
        self.players = players
        self.mongo_container = mongo_container
        creator = players[0] if api.gateway else None
        self.code = api.call("POST", "/lobby/create", creator)["code"]
        for player in players:
            api.call("POST", f"/lobby/{self.code}/join", player)
        names = api.call("GET", f"/lobby/{self.code}/playernames", self.api.any_user())
        check(names == players, f"player names {names} != {players}")
        self.roles: dict[str, str] = {}
        self.settings_source = self._apply_settings()

    def _apply_settings(self) -> str:
        """Turn on Assassin and Arnold. Returns how it was done."""
        response = self.api.http.put(
            f"{self.api.base}/lobby/{self.code}/settings",
            json=SETTINGS,
            headers=self.api._headers(self.api.any_user()),
            timeout=30,
        )
        source = "api"
        if not response.ok:
            # PUT /lobby/{code}/settings is broken in avalon-spring (it recurses into itself and
            # takes no body -> StackOverflowError, HTTP 500). Seed the settings in Mongo instead.
            if not self.mongo_container:
                return f"unavailable (PUT settings -> HTTP {response.status_code}, no --mongo-container)"
            script = (
                f"db.lobby.updateOne({{lobbyCode: {json.dumps(self.code)}}}, "
                f"{{$set: {{settings: {json.dumps(SETTINGS)}}}}})"
            )
            subprocess.run(
                ["docker", "exec", self.mongo_container, "mongo", MONGO_DB, "--quiet", "--eval", script],
                check=True,
                capture_output=True,
            )
            source = f"mongo (PUT settings -> HTTP {response.status_code})"
        stored = self.api.call("GET", f"/lobby/{self.code}/settings", self.api.any_user())
        check(stored == SETTINGS, f"settings not applied via {source}: {stored}")
        return source

    @property
    def settings_ok(self) -> bool:
        return not self.settings_source.startswith("unavailable")

    def start(self) -> dict:
        self.api.call("POST", f"/lobby/{self.code}/start", self.api.any_user())
        info = self.api.info(self.code)
        check(info["started"] is True, "lobby not started")
        check(info["winner"] == "NOT_DECIDED", f"fresh game already has a winner: {info['winner']}")
        check(info["scores"] == ["UNDECIDED"] * 5, f"scores not reset: {info['scores']}")
        check(info["currentAdventure"] == 0 and info["isAdventure"] is False, "adventure state not reset")
        check(info["assassinHasGuessed"] is False, "assassinHasGuessed not reset")
        self.roles = {p: self.api.role(self.code, p) for p in self.players}
        evil = [p for p, r in self.roles.items() if r in EVIL_ROLES]
        check(len(evil) == 2, f"5 players should have 2 evil, got {self.roles}")
        check(list(self.roles.values()).count("MERLIN") == 1, f"no single Merlin: {self.roles}")
        if self.settings_ok:
            check("ASSASSIN" in self.roles.values(), f"assassin enabled but not dealt: {self.roles}")
            check("ARNOLD" in self.roles.values(), f"arnold enabled but not dealt: {self.roles}")
        return info

    def player_with(self, role: str) -> str:
        return next(p for p, r in self.roles.items() if r == role)

    @property
    def evil(self) -> list[str]:
        return [p for p, r in self.roles.items() if r in EVIL_ROLES]

    @property
    def good(self) -> list[str]:
        return [p for p, r in self.roles.items() if r not in EVIL_ROLES]

    def play_quest(self, sabotage: bool) -> dict:
        """King picks a team, everybody approves, the team goes on the quest.

        sabotage=True: one evil player is on the team and votes fail.
        sabotage=False: an all-good team, every vote succeeds.
        """
        api, code = self.api, self.code
        before = api.info(code)
        king, size = before["king"], before["playerSelectNum"]
        quest = before["currentAdventure"]  # 0-based index of the quest about to be played
        team = (self.evil[:1] + self.good)[:size] if sabotage else self.good[:size]
        check(len(team) == size, f"cannot build a team of {size} from {self.roles}")

        api.call("POST", f"/game/{code}/select", king, team)
        check(api.info(code)["selectedForAdventure"] == team, "selection not stored")
        for player in self.players:
            api.call("POST", f"/game/{code}/vote", player, {"uservote": True})
        during = api.info(code)
        check(during["isAdventure"] is True, "team approved by everyone but no adventure started")
        check(during["currentAdventure"] == quest + 1, "adventure counter did not advance")

        for member in team:
            succeed = not (sabotage and member in self.evil)
            api.call("POST", f"/game/{code}/adventureVote", member, {"uservote": succeed})

        after = api.info(code)
        expected = "EVIL" if sabotage else "GOOD"
        check(after["scores"][quest] == expected, f"quest {quest + 1}: score {after['scores'][quest]} != {expected}")
        return after

    def assert_game_closed(self) -> None:
        """Every game action is rejected now."""
        api, code = self.api, self.code
        king = api.info(code)["king"]
        api.call("POST", f"/game/{code}/select", king, self.players[:2], expect=409)
        api.call("POST", f"/game/{code}/vote", self.players[0], {"uservote": True}, expect=409)


# --------------------------------------------------------------------------- scenarios


def scenario_evil_three_fails(lobby: Lobby) -> str:
    lobby.api.call("POST", f"/lobby/{lobby.code}/start", lobby.api.any_user(), expect=409)  # running game
    for n in range(3):
        info = lobby.play_quest(sabotage=True)
        if n < 2:
            check(info["winner"] == "NOT_DECIDED", f"winner decided after {n + 1} fails")
    check(info["winner"] == "EVIL", f"3 failed quests, winner {info['winner']}")
    check(info["scores"].count("EVIL") == 3, f"scores {info['scores']}")
    lobby.assert_game_closed()
    return f"scores {info['scores'][:3]}, winner EVIL"


def reach_assassin_phase(lobby: Lobby) -> dict:
    if not lobby.settings_ok:
        raise ScenarioSkipped(f"assassin cannot be enabled: settings {lobby.settings_source}")
    for _ in range(3):
        info = lobby.play_quest(sabotage=False)
    check(info["scores"].count("GOOD") == 3, f"scores {info['scores']}")
    check(info["winner"] == "NOT_DECIDED", f"3 successes with an assassin must not end the game: {info['winner']}")
    check(info["assassinHasGuessed"] is False, "assassin phase but assassinHasGuessed is true")
    lobby.assert_game_closed()
    # Only the assassin may guess.
    not_assassin = next(p for p in lobby.players if lobby.roles[p] != "ASSASSIN")
    lobby.api.call("POST", f"/game/{lobby.code}/assassin", not_assassin, {"guess": lobby.players[0]}, expect=409)
    return info


def assassin_guesses(lobby: Lobby, target: str) -> dict:
    assassin = lobby.player_with("ASSASSIN")
    lobby.api.call("POST", f"/game/{lobby.code}/assassin", assassin, {"guess": target})
    info = lobby.api.info(lobby.code)
    check(info["assassinHasGuessed"] is True, "assassinHasGuessed not set after the guess")
    # A second guess is not allowed.
    lobby.api.call("POST", f"/game/{lobby.code}/assassin", assassin, {"guess": target}, expect=409)
    return info


def scenario_assassin_misses(lobby: Lobby) -> str:
    reach_assassin_phase(lobby)
    wrong = next(p for p in lobby.good if lobby.roles[p] != "MERLIN")
    info = assassin_guesses(lobby, wrong)
    check(info["winner"] == "GOOD", f"assassin guessed {lobby.roles[wrong]}, winner {info['winner']}")
    lobby.assert_game_closed()
    return f"3 successes, assassin guessed {lobby.roles[wrong]}, winner GOOD"


def scenario_assassin_hits(lobby: Lobby) -> str:
    reach_assassin_phase(lobby)
    info = assassin_guesses(lobby, lobby.player_with("MERLIN"))
    check(info["winner"] == "EVIL", f"assassin guessed Merlin, winner {info['winner']}")
    lobby.assert_game_closed()
    return "3 successes, assassin guessed MERLIN, winner EVIL"


class ArnoldTracker:
    """Checks, on every "play again", that the last game's Arnold is the new first king."""

    def __init__(self) -> None:
        self.checks: list[str] = []
        self.discriminating = 0  # checks where Arnold wasn't players[0], the default first king

    def play_again(self, lobby: Lobby) -> None:
        previous = lobby.player_with("ARNOLD") if "ARNOLD" in lobby.roles.values() else None
        info = lobby.start()
        if previous is None:
            return
        check(info["king"] == previous, f"play again: first king {info['king']}, last game's Arnold {previous}")
        self.checks.append(previous)
        if previous != lobby.players[0]:
            self.discriminating += 1


# --------------------------------------------------------------------------- local avalon-spring


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_until_up(url: str, process: subprocess.Popen | None, seconds: int) -> None:
    deadline = time.time() + seconds
    while time.time() < deadline:
        if process is not None and process.poll() is not None:
            raise RuntimeError(f"avalon-spring exited with code {process.returncode}")
        try:
            if requests.get(url, timeout=2).ok:
                return
        except requests.RequestException:
            pass
        time.sleep(1)
    raise RuntimeError(f"{url} not up after {seconds}s")


class LocalServer:
    """Mongo in Docker plus the avalon-spring boot jar, both torn down on exit."""

    def __init__(self, java: str | None, log_path: Path):
        self.java_home = java or os.environ.get("JAVA_HOME")
        self.log_path = log_path
        self.container = f"avalon-e2e-mongo-{uuid.uuid4().hex[:8]}"
        self.process: subprocess.Popen | None = None
        self.log = None

    def _java(self) -> str:
        if self.java_home:
            exe = Path(self.java_home) / "bin" / ("java.exe" if os.name == "nt" else "java")
            if exe.exists():
                return str(exe)
        found = shutil.which("java")
        if not found:
            raise RuntimeError("no java found: pass --java-home pointing at a JDK 17")
        return found

    def _jar(self) -> Path:
        jars = sorted((SPRING_DIR / "build" / "libs").glob("*.jar"))
        if not jars:
            print("building avalon-spring (gradlew bootJar -x test) ...", flush=True)
            gradlew = SPRING_DIR / ("gradlew.bat" if os.name == "nt" else "gradlew")
            env = dict(os.environ)
            if self.java_home:
                env["JAVA_HOME"] = self.java_home
            subprocess.run([str(gradlew), "bootJar", "-x", "test", "--console=plain"], cwd=SPRING_DIR, env=env, check=True)
            jars = sorted((SPRING_DIR / "build" / "libs").glob("*.jar"))
        if not jars:
            raise RuntimeError(f"no jar in {SPRING_DIR / 'build' / 'libs'}")
        return jars[-1]

    def start(self) -> str:
        if not (SPRING_DIR / "build.gradle.kts").exists():
            raise RuntimeError("avalon-spring submodule is empty: git submodule update --init avalon-spring")
        mongo_port, http_port = free_port(), free_port()
        subprocess.run(
            ["docker", "run", "-d", "--rm", "--name", self.container, "-p", f"127.0.0.1:{mongo_port}:27017", MONGO_IMAGE],
            check=True,
            capture_output=True,
        )
        jar = self._jar()
        self.log = open(self.log_path, "w")
        self.process = subprocess.Popen(
            [self._java(), "-jar", str(jar), f"--server.port={http_port}",
             "--spring.data.mongodb.host=127.0.0.1", f"--spring.data.mongodb.port={mongo_port}"],
            stdout=self.log,
            stderr=subprocess.STDOUT,
        )
        base = f"http://127.0.0.1:{http_port}"
        wait_until_up(base + "/", self.process, 120)
        return base

    def stop(self) -> None:
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                self.process.kill()
        if self.log:
            self.log.close()
        subprocess.run(["docker", "rm", "-f", self.container], capture_output=True)


# --------------------------------------------------------------------------- main


def run(api: Api, mongo_container: str | None, password: str) -> bool:
    run_id = uuid.uuid4().hex[:6]
    players = [f"e2e-{run_id}-p{i}" for i in range(1, PLAYER_COUNT + 1)]
    if api.gateway:
        for player in players:
            api.login(player, password)

    results: list[tuple[str, str, str]] = []
    lobby = Lobby(api, players, mongo_container)
    print(f"lobby {lobby.code}, players {players}, settings via {lobby.settings_source}", flush=True)
    arnold = ArnoldTracker()
    lobby_usable = True

    scenarios = [
        ("a) evil wins on 3 failed quests", scenario_evil_three_fails),
        ("b) assassin misses -> good wins", scenario_assassin_misses),
        ("c) assassin hits Merlin -> evil wins", scenario_assassin_hits),
    ]
    for index, (name, scenario) in enumerate(scenarios):
        try:
            if not lobby_usable:
                lobby = Lobby(api, players, mongo_container)
                lobby_usable = True
                lobby.start()
            elif index == 0:
                lobby.start()
            else:
                arnold.play_again(lobby)
            results.append(("PASS", name, scenario(lobby)))
        except ScenarioSkipped as skipped:
            results.append(("SKIP", name, str(skipped)))
            lobby_usable = False
        except (AssertionError, requests.RequestException) as failure:
            results.append(("FAIL", name, str(failure)))
            lobby_usable = False

    name = "d) play again: last game's Arnold is the first king"
    try:
        if not lobby.settings_ok:
            raise ScenarioSkipped(f"arnold cannot be enabled: settings {lobby.settings_source}")
        if not lobby_usable:
            raise ScenarioSkipped("previous game did not finish cleanly")
        arnold.play_again(lobby)
        # Until a check could tell "Arnold" apart from the default king (players[0]), keep playing
        # quick evil-wins games in the same lobby.
        extra = 0
        while arnold.discriminating == 0 and extra < MAX_EXTRA_GAMES:
            scenario_evil_three_fails(lobby)
            arnold.play_again(lobby)
            extra += 1
        check(arnold.discriminating > 0, f"Arnold was {players[0]} (the default king) in every game")
        results.append(("PASS", name, f"{len(arnold.checks)} restarts checked, {arnold.discriminating} with Arnold != first player, {extra} extra games"))
    except ScenarioSkipped as skipped:
        results.append(("SKIP", name, str(skipped)))
    except (AssertionError, requests.RequestException) as failure:
        results.append(("FAIL", name, str(failure)))

    print("\n=== full game summary ===")
    for status, scenario_name, detail in results:
        print(f"[{status}] {scenario_name}: {detail}")
    passed = all(status == "PASS" for status, _, _ in results)
    print("RESULT:", "PASS" if passed else "FAIL (skipped scenarios count as failures)")
    return passed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base-url", help="avalon-spring (or gateway) URL; omit to start avalon-spring locally")
    parser.add_argument("--gateway", action="store_true", help="authenticate via /register + /login and a Bearer token")
    parser.add_argument("--password", default="e2e-password", help="password for the --gateway test users")
    parser.add_argument("--mongo-container", help="docker container of the server's Mongo, used to seed lobby settings "
                                                  "while PUT /lobby/{code}/settings is broken")
    parser.add_argument("--java-home", help="JDK 17 for local mode (default: JAVA_HOME, then java on PATH)")
    parser.add_argument("--log", default=str(Path(tempfile.gettempdir()) / "avalon-full-game.server.log"),
                        help="avalon-spring log file in local mode")
    args = parser.parse_args()

    server = None
    mongo_container = args.mongo_container
    try:
        if args.base_url:
            base = args.base_url
            wait_until_up(base.rstrip("/") + "/", None, 10)
        else:
            if args.gateway:
                parser.error("--gateway needs --base-url (local mode has no gateway)")
            server = LocalServer(args.java_home, Path(args.log))
            base = server.start()
            mongo_container = server.container
            print(f"avalon-spring up at {base} (log: {args.log})", flush=True)
        return 0 if run(Api(base, args.gateway), mongo_container, args.password) else 1
    except (RuntimeError, subprocess.CalledProcessError, requests.RequestException, AssertionError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    finally:
        if server:
            server.stop()


if __name__ == "__main__":
    sys.exit(main())
