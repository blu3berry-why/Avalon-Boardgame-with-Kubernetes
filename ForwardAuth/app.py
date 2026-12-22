import hashlib
import json
import os
import secrets
import sys
import unicodedata
from hashlib import pbkdf2_hmac
from time import time

import jwt
from flask import Flask, Response, request
from pymongo import MongoClient

# The gateway copies this header from the /auth response onto the request it forwards
# to avalon-spring, which trusts it as the caller's identity.
USERNAME_HEADER = "Avalon-Header-Logged-In-User-Username"

JWT_SECRET = os.getenv("JWT_SECRET")
if not JWT_SECRET:
    sys.exit("JWT_SECRET is not set: refusing to start without a token signing key.")

# Explicit root_path: the tests load this file by path, so Flask cannot find
# the static folder from the module name.
app = Flask(__name__, root_path=os.path.dirname(os.path.abspath(__file__)))


def get_database():
    connection_string = os.getenv("CONNECTION_STRING")
    client = MongoClient(connection_string)
    return client['Archimedes-Rest']


db = get_database()


def get_user(username):
    return db.users.find_one({"username": username})


def json_message(message, status):
    return Response(json.dumps({"message": message}), status=status, mimetype="application/json")


def read_credentials():
    """The JSON body's username and password, or None when either is missing or not a non-empty string."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None
    username, password = data.get("username"), data.get("password")
    if not isinstance(username, str) or not isinstance(password, str) or not username or not password:
        return None
    return data, username, password


BAD_CREDENTIALS = "username and password are required"

GUEST_TAG = "#"  # separates a guest's nickname from its digits; registered names may not contain it
NICKNAME_MAX_LENGTH = 20
NICKNAME_SYMBOLS = " _-"
BAD_NICKNAME = f"nickname must be 1-{NICKNAME_MAX_LENGTH} letters, digits, spaces, _ or -"
TOKEN_LIFETIME_SECONDS = 60*60*24


def issue_token(username, **extra_claims):
    expire = time() + TOKEN_LIFETIME_SECONDS
    data = {
        "username": username,
        "expire": expire,      # kept for existing clients
        "exp": int(expire),    # standard claim; PyJWT rejects expired tokens on decode
        **extra_claims,
    }
    return jwt.encode(data, JWT_SECRET, algorithm="HS256")


def read_nickname():
    """The JSON body's nickname, trimmed and NFC-normalised, or None when it is missing or invalid."""
    data = request.get_json(silent=True)
    nickname = data.get("nickname") if isinstance(data, dict) else None
    if not isinstance(nickname, str):
        return None
    nickname = unicodedata.normalize("NFC", nickname.strip())
    if not 1 <= len(nickname) <= NICKNAME_MAX_LENGTH:
        return None
    if not all(c.isalpha() or c.isdecimal() or c in NICKNAME_SYMBOLS for c in nickname):
        return None
    return nickname


@app.route('/')
def hello():
    return "im running :)"


@app.route('/privacy')
@app.route('/adatvedelem')
def privacy():
    """Public privacy policy (Hungarian + English); Google Play links to it."""
    return app.send_static_file('privacy.html')


@app.route('/auth')
def auth():
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return json_message("no token or wrong token", 401)

    try:
        data = jwt.decode(jwt=header[len("Bearer "):], key=JWT_SECRET, algorithms=["HS256"])
    except jwt.InvalidTokenError:
        return json_message("no token or wrong token", 401)

    expire = data.get("expire")
    username = data.get("username")
    if not isinstance(expire, (int, float)) or not isinstance(username, str):
        return json_message("no token or wrong token", 401)
    if expire < time():
        return json_message("token expired", 401)

    return Response(status=200, headers={USERNAME_HEADER: username})


@app.route('/login', methods=["POST"])
def login():
    credentials = read_credentials()
    if credentials is None:
        return json_message(BAD_CREDENTIALS, 400)
    _, username, password = credentials
    user = get_user(username)
    if user is None:
        return json_message("No User found with this username!", 404)

    if hashlib.pbkdf2_hmac('sha256', password=bytes(password, 'utf-8'), salt=user['salt'], iterations=1000) != user["password"]:
        return json_message("Wrong password!", 403)

    return {"username": username, "token": issue_token(username)}


@app.route('/guest', methods=["POST"])
def guest():
    nickname = read_nickname()
    if nickname is None:
        return json_message(BAD_NICKNAME, 400)
    username = f"{nickname}{GUEST_TAG}{secrets.randbelow(10000):04d}"
    return {"username": username, "token": issue_token(username, guest=True), "guest": True}


@app.route('/register', methods=["POST"])
def register():
    credentials = read_credentials()
    if credentials is None:
        return json_message(BAD_CREDENTIALS, 400)
    request_data, username, password = credentials
    if GUEST_TAG in username:
        return json_message(f"username must not contain {GUEST_TAG}", 400)
    email = request_data.get("email")
    friends = request_data.get("friends")

    if email is None:
        email = ""

    if friends is None:
        friends = []

    if get_user(username) is not None:
        return json_message("Username already in use!", 409)
    salt = os.urandom(16)
    user = {
        "username": username,
        "password": pbkdf2_hmac('sha256', password=bytes(password, 'utf-8'), salt=salt, iterations=1000),
        "salt": salt,
        "email": email,
        "friends": friends
    }

    db.users.insert_one(user)
    return Response(status=200)


if __name__ == '__main__':
    app.run()
