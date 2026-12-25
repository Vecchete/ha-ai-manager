#!/usr/bin/env bash
# The door to the Supervisor (aim_door.py) in a built image, with the image's own s6 and nginx, against a stand-in for
# the Supervisor. Only the door and the boot's place in the order run: the boot is a script that notes what it finds.
# Needs Docker, takes well under a minute.
#
#   tests/smoke_door.sh IMAGE
#
# Every container, network and volume it makes starts with "aim-smoke-door" (or DOOR_NAME) and is removed at the end.
set -euo pipefail

image=$1
name=${DOOR_NAME:-aim-smoke-door}
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
socket=/run/supervisor/api/supervisor.sock
key=$(python3 -c 'import secrets; print(secrets.token_hex(56))')

clean() {
    docker rm -f "$name" "$name-supervisor" >/dev/null 2>&1 || true
    docker network rm "$name" >/dev/null 2>&1 || true
    docker volume rm "$name" >/dev/null 2>&1 || true
}
finish() {
    status=$?
    [ "$status" -eq 0 ] || docker logs "$name" 2>&1 | tail -40
    clean
    rm -rf "$work"
    exit "$status"
}
trap finish EXIT
clean

fail() {
    echo "smoke door: $*" >&2
    exit 1
}
step() { echo "smoke door: $*"; }

# Waits up to $1 seconds for the rest of the line to succeed.
until_true() {
    local end=$((SECONDS + $1))
    shift
    until "$@"; do
        [ "$SECONDS" -lt "$end" ] || fail "gave up waiting for: $*"
        sleep 0.2
    done
}
inside() { docker exec "$name" "$@"; }

mkdir "$work/contents.d"
touch "$work/contents.d/init-ai-manager" "$work/contents.d/supervisor-door"
# In the boot's place: where the name leads and which key there is, as the boot gets them.
# shellcheck disable=SC2016 # the shell inside the container expands these
printf '%s\n' '#!/command/with-contenv bash' \
    'getent hosts supervisor | cut -d" " -f1 >/tmp/at-boot' \
    'printf %s "${SUPERVISOR_TOKEN:-}" >/tmp/key-at-boot' >"$work/boot"
chmod 755 "$work/boot"

docker network create --subnet 172.30.32.0/23 "$name" >/dev/null
docker volume create "$name" >/dev/null
docker run -d --name "$name-supervisor" --network "$name" --ip 172.30.32.2 -v "$name:/run/supervisor/api" \
    -v "$here/door_supervisor.py:/door_supervisor.py:ro" --entrypoint python3 "$image" \
    /door_supervisor.py "$socket" "$key" >/dev/null
until_true 20 docker exec "$name-supervisor" test -S "$socket"

# Starts the app with the options of `docker run` on the line, and waits until the boot's place has run.
start() {
    docker rm -f "$name" >/dev/null 2>&1 || true
    docker run -d --name "$name" --network "$name" --add-host supervisor:172.30.32.2 --add-host hassio:172.30.32.2 \
        -v "$name:/run/supervisor/api:ro" -v "$work/contents.d:/etc/s6-overlay/s6-rc.d/user/contents.d:ro" \
        -v "$work/boot:/etc/s6-overlay/s6-rc.d/init-ai-manager/run:ro" "$@" "$image" sleep infinity >/dev/null
    until_true 25 inside test -e /tmp/key-at-boot
}
logged() { grep -qF "$1" <<<"$(docker logs "$name" 2>&1)"; }
lines() { grep -c '\[ai-manager door\]' <<<"$(docker logs "$name" 2>&1)" || true; }
leads() { [ "$(inside getent hosts "${1:-supervisor}" | cut -d' ' -f1)" = "$2" ]; }
# The way a call to http://supervisor took, with the headers on the line.
way() {
    inside python3 -c 'import sys, urllib.request, urllib.error
asked = urllib.request.Request("http://supervisor/addons/self/info", headers=dict(h.split(": ", 1) for h in sys.argv[1:]))
try:
    with urllib.request.urlopen(asked, timeout=5) as answer:
        print(answer.status, answer.headers["X-Way"])
except urllib.error.HTTPError as refused:
    print(refused.code, refused.headers["X-Way"])
except urllib.error.URLError as broken:
    print("failed", broken.reason)' "$@"
}
is() { [ "$1" = "$2" ] || fail "$3: '$1', not '$2'"; }
# The app did not get a door: the name is Docker's, the log says why in one line, and the calls go as before.
as_before() {
    is "$(inside cat /tmp/at-boot)" 172.30.32.2 "where the name led at the boot ($1)"
    is "$(lines)" 1 "lines of the door ($1)"
    logged "as before: $1" || fail "the log does not say: $1"
    leads supervisor 172.30.32.2 || fail "the name was moved ($1)"
    is "$(way "Authorization: Bearer $key")" "200 network" "a call ($1)"
}

step "a call with the key goes over the socket, any other over the network"
start -e "SUPERVISOR_TOKEN=$key" -e "SUPERVISOR_SOCKET=$socket"
is "$(inside cat /tmp/at-boot)" 127.30.32.2 "where the name led when the boot started"
leads hassio 127.30.32.2 || fail "the name hassio does not lead to the door"
is "$(way "Authorization: Bearer $key")" "200 socket" "a call with the key"
is "$(way)" "401 network" "a call without a key"
is "$(way "Authorization: Bearer ${key^^}")" "401 network" "a call with another key"
upgrade=$(inside curl -s -i --max-time 3 -H "Authorization: Bearer $key" -H "Connection: Upgrade" \
    -H "Upgrade: websocket" http://supervisor/core/websocket || true)
[[ $upgrade == *" 101 "*"X-Way: socket"* ]] || fail "a WebSocket did not go over the socket: $upgrade"
! logged "$key" || fail "the log holds the key"
# Searched out here, so that the search itself does not put the key on a command line in there.
commands=$(inside sh -c 'cat /proc/[0-9]*/cmdline 2>/dev/null | tr "\0" " "' || true)
[[ $commands == *supervisor-door.conf* ]] || fail "the command lines were not read"
[[ $commands != *"$key"* ]] || fail "a command line holds the key"
is "$(inside stat -c %a /run/ai-manager-door /run/ai-manager-door/ways.conf | tr '\n' ' ')" "700 600 " "who reads the key"

step "after a crash of nginx everything goes to the Supervisor, then the door is back"
# Run inside, to see the second between the two without missing it.
# shellcheck disable=SC2016 # the shell inside the container expands these
old=$(inside bash -c 'master=$(cat /run/ai-manager-door/nginx.pid); old=$(pgrep -P "$master" -x nginx)
kill -9 "$master"
for _ in $(seq 100); do grep -q "^172.30.32.2[[:space:]]*supervisor" /etc/hosts && break; sleep 0.01; done
grep -q "^172.30.32.2[[:space:]]*supervisor" /etc/hosts && echo "$master $old"') ||
    fail "a second after the crash the name still leads to the door"
until_true 10 leads supervisor 127.30.32.2
for pid in $old; do
    inside test ! -e "/proc/$pid" || fail "a process of the old door is left"
done
is "$(way "Authorization: Bearer $key")" "200 socket" "a call after the crash"

step "with the address taken the name stays"
inside /command/s6-svc -wD -T 5000 -d /run/service/supervisor-door
leads supervisor 172.30.32.2 || fail "a stopped door keeps the name"
docker exec -d "$name" python3 -c 'import socket, time
held = socket.socket()
# The door has just listened there, and its closed connections are still on the address.
held.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
held.bind(("127.30.32.2", 80))
held.listen()
time.sleep(600)'
sleep 0.5
inside /command/s6-svc -u /run/service/supervisor-door
until_true 15 logged "port 80 of 127.30.32.2 is taken"
leads supervisor 172.30.32.2 || fail "the name leads to what took the address"

step "it stops at once"
started=$SECONDS
docker stop -t 30 "$name" >/dev/null
[ $((SECONDS - started)) -lt 8 ] || fail "stopping took $((SECONDS - started)) seconds"

step "without a key from the Supervisor the door makes one"
start -e "SUPERVISOR_SOCKET=$socket"
own=$(inside cat /tmp/key-at-boot)
[ ${#own} -eq 112 ] && [ "$own" != "$key" ] || fail "the boot did not get a key of the door's own"
is "$(way "Authorization: Bearer $own")" "200 socket" "a call with the door's key"
is "$(way)" "401 network" "a call without a key"

step "when the door can't open, everything is as before"
start -e "SUPERVISOR_TOKEN=$key" -e "SUPERVISOR_SOCKET=/run/nothing.sock"
as_before "the Supervisor's socket does not answer"
start -e "SUPERVISOR_TOKEN=$key"
as_before "this system gives apps no socket"
start -e "SUPERVISOR_TOKEN=$key" -e "SUPERVISOR_SOCKET=$socket" -v /dev/null:/usr/sbin/nginx:ro
as_before "nginx does not run"

step "passed"
