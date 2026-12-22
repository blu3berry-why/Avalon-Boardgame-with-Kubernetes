from time import time

import jwt
import pytest

from conftest import TEST_SECRET, load_app_module

HEADER = "Avalon-Header-Logged-In-User-Username"


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def token(payload, key=TEST_SECRET):
    return jwt.encode(payload, key, algorithm="HS256")


def register(client, username="alice", password="pw"):
    return client.post("/register", json={"username": username, "password": password})


def login(client, username="alice", password="pw"):
    return client.post("/login", json={"username": username, "password": password})


# --- signing key -------------------------------------------------------------

def test_refuses_to_start_without_signing_key(monkeypatch):
    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(SystemExit) as exc:
        load_app_module("forwardauth_app_nokey")
    assert "JWT_SECRET" in str(exc.value)


def test_token_signed_with_old_hardcoded_key_is_rejected(client):
    old = token({"username": "alice", "expire": time() + 60}, key="secret")
    assert client.get("/auth", headers=bearer(old)).status_code == 401


# --- /auth -------------------------------------------------------------------

def test_valid_token_returns_identity_header(client):
    good = token({"username": "alice", "expire": time() + 60})
    response = client.get("/auth", headers=bearer(good))
    assert response.status_code == 200
    assert response.headers[HEADER] == "alice"


@pytest.mark.parametrize("headers", [
    {},
    {"Authorization": "Basic YWxpY2U6cHc="},
    {"Authorization": "Bearer not-a-jwt"},
    {"Authorization": "Bearer "},
], ids=["missing", "not-bearer", "malformed", "empty"])
def test_bad_header_is_401_json(client, headers):
    response = client.get("/auth", headers=headers)
    assert response.status_code == 401
    assert response.is_json and "message" in response.get_json()


def test_expired_token_is_401(client):
    expired = token({"username": "alice", "expire": time() - 1})
    assert client.get("/auth", headers=bearer(expired)).status_code == 401


@pytest.mark.parametrize("payload", [
    {"username": "alice"},
    {"expire": time() + 60},
    {"username": "alice", "expire": "tomorrow"},
], ids=["no-expire", "no-username", "string-expire"])
def test_token_missing_claims_is_401(client, payload):
    assert client.get("/auth", headers=bearer(token(payload))).status_code == 401


# --- /login ------------------------------------------------------------------

def test_login_issues_token_accepted_by_auth(client):
    register(client)
    response = login(client)
    assert response.status_code == 200
    body = response.get_json()
    assert body["username"] == "alice"
    auth = client.get("/auth", headers=bearer(body["token"]))
    assert auth.status_code == 200 and auth.headers[HEADER] == "alice"


def test_login_token_expires_in_24_hours(client):
    register(client)
    issued = jwt.decode(login(client).get_json()["token"], TEST_SECRET, algorithms=["HS256"])
    assert abs(issued["expire"] - (time() + 24 * 60 * 60)) < 60


def test_login_unknown_user_is_404_json(client):
    response = login(client, username="nobody")
    assert response.status_code == 404
    assert response.is_json and "message" in response.get_json()


def test_login_wrong_password_is_403_json(client):
    register(client)
    response = login(client, password="wrong")
    assert response.status_code == 403
    assert response.is_json and "message" in response.get_json()


# --- /register ---------------------------------------------------------------

def test_register_new_user_then_login(client):
    assert register(client, "bob", "secret-pw").status_code == 200
    assert login(client, "bob", "secret-pw").status_code == 200


def test_register_duplicate_is_409_json(client):
    register(client)
    response = register(client)
    assert response.status_code == 409
    assert response.is_json and "message" in response.get_json()


def test_login_token_carries_standard_exp(client):
    register(client)
    issued = jwt.decode(login(client).get_json()["token"], TEST_SECRET, algorithms=["HS256"])
    assert abs(issued["exp"] - (time() + 24 * 60 * 60)) < 60
    assert abs(issued["exp"] - issued["expire"]) < 1


def test_expired_standard_exp_is_401(client):
    expired = token({"username": "alice", "expire": time() + 60, "exp": int(time()) - 1})
    assert client.get("/auth", headers=bearer(expired)).status_code == 401


# --- malformed credentials ---------------------------------------------------

BAD_BODIES = [
    {"data": "{}", "content_type": "application/json"},
    {"data": '{"username": "alice"}', "content_type": "application/json"},
    {"data": '{"password": "pw"}', "content_type": "application/json"},
    {"data": '{"username": "", "password": "pw"}', "content_type": "application/json"},
    {"data": '{"username": 5, "password": "pw"}', "content_type": "application/json"},
    {"data": '["alice", "pw"]', "content_type": "application/json"},
    {"data": "not json", "content_type": "application/json"},
    {"data": "username=alice&password=pw", "content_type": "application/x-www-form-urlencoded"},
]
BAD_IDS = ["empty", "no-password", "no-username", "blank-username", "non-string",
           "array", "invalid-json", "form-encoded"]


@pytest.mark.parametrize("route", ["/login", "/register"])
@pytest.mark.parametrize("body", BAD_BODIES, ids=BAD_IDS)
def test_malformed_credentials_are_400_json(client, route, body):
    response = client.post(route, **body)
    assert response.status_code == 400
    assert response.is_json and "message" in response.get_json()


# --- /guest ------------------------------------------------------------------

def guest(client, nickname):
    return client.post("/guest", json={"nickname": nickname})


@pytest.mark.parametrize("nickname, expected", [
    ("  Ádám  ", "Ádám"),
    ("Kőműves Űrsula", "Kőműves Űrsula"),
    ("a", "a"),
    ("x" * 20, "x" * 20),
    ("Player_1-2", "Player_1-2"),
    ("A\u0301da\u0301m", "Ádám"),  # decomposed accents are NFC-normalised
], ids=["trimmed-accents", "hungarian-double-acute", "one-char", "twenty-chars",
        "underscore-dash-digits", "decomposed"])
def test_guest_valid_nickname(client, forwardauth, nickname, expected):
    response = guest(client, nickname)
    assert response.status_code == 200
    body = response.get_json()
    assert body["guest"] is True
    name, digits = body["username"].rsplit("#", 1)
    assert name == expected
    assert len(digits) == 4 and digits.isdigit()
    assert forwardauth.db.users.count_documents({}) == 0


def test_guest_digits_are_zero_padded(client, forwardauth, monkeypatch):
    monkeypatch.setattr(forwardauth.secrets, "randbelow", lambda n: 7)
    assert guest(client, "Bob").get_json()["username"] == "Bob#0007"


def test_guest_token_claims(client):
    body = guest(client, "Ádám").get_json()
    claims = jwt.decode(body["token"], TEST_SECRET, algorithms=["HS256"])
    assert claims["username"] == body["username"]
    assert claims["guest"] is True
    assert abs(claims["expire"] - (time() + 24 * 60 * 60)) < 60
    assert abs(claims["exp"] - claims["expire"]) < 1


def test_guest_is_not_a_stored_user(client):
    username = guest(client, "Bob").get_json()["username"]
    assert login(client, username, "anything").status_code == 404


@pytest.mark.parametrize("nickname", [
    "", "   ", "x" * 21, "bob#1234", "bob.smith", "bob@home", "bob\tsmith", "bob\nsmith",
    "bob!", "x²", "😀",
], ids=["empty", "only-spaces", "too-long", "hash", "dot", "at", "tab", "newline",
        "punctuation", "superscript-digit", "emoji"])
def test_guest_invalid_nickname_is_400_json(client, nickname):
    response = guest(client, nickname)
    assert response.status_code == 400
    assert response.is_json and "message" in response.get_json()


@pytest.mark.parametrize("body", [
    {"data": "{}", "content_type": "application/json"},
    {"data": '{"nickname": 5}', "content_type": "application/json"},
    {"data": '{"nickname": null}', "content_type": "application/json"},
    {"data": '["bob"]', "content_type": "application/json"},
    {"data": "not json", "content_type": "application/json"},
    {"data": "nickname=bob", "content_type": "application/x-www-form-urlencoded"},
], ids=["missing", "number", "null", "array", "invalid-json", "form-encoded"])
def test_guest_malformed_body_is_400_json(client, body):
    response = client.post("/guest", **body)
    assert response.status_code == 400
    assert response.is_json and "message" in response.get_json()


def test_register_username_with_hash_is_400_json(client, forwardauth):
    response = register(client, "alice#1234")
    assert response.status_code == 400
    assert response.is_json and "message" in response.get_json()
    assert forwardauth.db.users.count_documents({}) == 0


def test_guest_token_passes_auth_with_username_header(client):
    body = guest(client, "Ádám").get_json()
    response = client.get("/auth", headers=bearer(body["token"]))
    assert response.status_code == 200
    assert response.headers[HEADER] == body["username"]


def test_expired_guest_token_is_401(client):
    expired = token({"username": "Ádám#0042", "guest": True, "expire": time() - 1, "exp": int(time()) - 1})
    assert client.get("/auth", headers=bearer(expired)).status_code == 401


# --- privacy policy ------------------------------------------------------------

@pytest.mark.parametrize("path", ["/privacy", "/adatvedelem"])
def test_privacy_policy_is_public_html(client, path):
    response = client.get(path)
    assert response.status_code == 200
    assert response.mimetype == "text/html"
    page = response.get_data(as_text=True)
    assert "Privacy policy" in page and "Adatvédelmi tájékoztató" in page
    assert 'id="deletion"' in page  # Play's account-deletion link points here
