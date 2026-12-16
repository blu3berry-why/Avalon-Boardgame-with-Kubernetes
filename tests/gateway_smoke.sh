#!/usr/bin/env bash
# Black-box check of the api-gateway spec (openspec/specs/api-gateway) against a
# running stack. Registers a throwaway user on each run.
#
#   tests/gateway_smoke.sh https://avalon.blu3berry.com
#   HOST_HEADER=avalon.blu3berry.com tests/gateway_smoke.sh http://<pi-or-traefik-address>
#
# HOST_HEADER is for hitting Traefik directly: the IngressRoute only matches
# Host(`avalon.blu3berry.com`).
set -u
BASE="${1:?usage: [HOST_HEADER=<host>] $0 <base-url>}"
BASE="${BASE%/}"
CURL_ARGS=(-s)
[ -n "${HOST_HEADER:-}" ] && CURL_ARGS+=(-H "Host: $HOST_HEADER")
HDR="Avalon-Header-Logged-In-User-Username"
USER_NAME="smoke-$(date +%s)-$RANDOM"
PASSWORD="smoke-pw-$RANDOM"
FAILED=0

check() { # check <name> <expected> <actual>
  if [ "$2" = "$3" ]; then echo "PASS  $1"; else echo "FAIL  $1 (expected $2, got $3)"; FAILED=1; fi
}
status() { curl "${CURL_ARGS[@]}" -o /dev/null -w '%{http_code}' "$@"; }
body() { curl "${CURL_ARGS[@]}" "$@"; }

check "health without a token"            200 "$(status "$BASE/")"
check "register through the gateway"      200 "$(status -X POST -H 'Content-Type: application/json' \
  -d "{\"username\":\"$USER_NAME\",\"password\":\"$PASSWORD\"}" "$BASE/register")"

LOGIN=$(body -X POST -H 'Content-Type: application/json' \
  -d "{\"username\":\"$USER_NAME\",\"password\":\"$PASSWORD\"}" "$BASE/login")
TOKEN=$(printf '%s' "$LOGIN" | sed -n 's/.*"token": *"\([^"]*\)".*/\1/p')
check "login returns a token"             yes "$([ -n "$TOKEN" ] && echo yes || echo no)"

GUEST=$(body -X POST -H 'Content-Type: application/json' -d '{"nickname":"smoke guest"}' "$BASE/guest")
GUEST_TOKEN=$(printf '%s' "$GUEST" | sed -n 's/.*"token": *"\([^"]*\)".*/\1/p')
check "guest login returns a token"       yes "$([ -n "$GUEST_TOKEN" ] && echo yes || echo no)"
check "guest login with a bad nickname"   400 "$(status -X POST -H 'Content-Type: application/json' -d '{"nickname":"a#b"}' "$BASE/guest")"

check "protected route without a token"   401 "$(status -X POST "$BASE/lobby/create")"
check "protected route with garbage token" 401 "$(status -X POST -H 'Authorization: Bearer not-a-jwt' "$BASE/lobby/create")"
check "unknown route without a token"     401 "$(status "$BASE/game/ABCD")"
check "login with a wrong password"       403 "$(status -X POST -H 'Content-Type: application/json'   -d "{\"username\":\"$USER_NAME\",\"password\":\"wrong\"}" "$BASE/login")"
check "forged identity without a token"   401 "$(status -H "$HDR: bob" "$BASE/tryheader")"
check "protected route with a token"      200 "$(status -X POST -H "Authorization: Bearer $TOKEN" "$BASE/lobby/create")"
check "protected route with a guest token" 200 "$(status -X POST -H "Authorization: Bearer $GUEST_TOKEN" "$BASE/lobby/create")"

# /tryheader echoes the identity the game service received.
ECHO=$(body -H "Authorization: Bearer $TOKEN" -H "$HDR: bob" "$BASE/tryheader")
check "identity comes from the token, not the client" yes \
  "$(printf '%s' "$ECHO" | grep -q "\"$USER_NAME\"" && ! printf '%s' "$ECHO" | grep -q '"bob"' && echo yes || echo no)"

[ "$FAILED" = 0 ] && echo "ALL PASS" || { echo "SOME CHECKS FAILED"; exit 1; }
