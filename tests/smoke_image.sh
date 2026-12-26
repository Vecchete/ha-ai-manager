#!/usr/bin/env bash
# Starts a built image as a new install, without a Supervisor, and checks it. Needs Docker and internet access, and
# takes some minutes: the first start downloads the agents and their tools. Docker's socket stands for Protection
# mode: the app starts only with it.
#
#   tests/smoke_image.sh IMAGE ENGINE_COMMIT amd64|aarch64
#
# IMAGE has to name ENGINE_COMMIT in its service.commit. The AI Manager key comes from the variable SERVICE_KEY, and
# goes into the app's options. It is never printed.
#
# Every container, network and volume it makes starts with "aim-smoke" and is removed at the end.
set -euo pipefail

image=$1 engine=$2 arch=$3
name=aim-smoke
home=/data/home
log=$home/.local/share/ai-manager/logs/ai-manager-update.log

clean() {
    docker rm -f "$name" "$name-bare" "$name-closed" "$name-wrong" "$name-token" >/dev/null 2>&1 || true
    docker network rm "$name-ingress" >/dev/null 2>&1 || true
    docker volume rm "$name-data" "$name-bare-data" "$name-closed-data" "$name-wrong-data" "$name-token-data" \
        >/dev/null 2>&1 || true
}
finish() {
    status=$?
    [ "$status" -eq 0 ] || docker logs "$name" 2>&1 | tail -80
    clean
    exit "$status"
}
trap finish EXIT
clean

fail() {
    echo "smoke: $*" >&2
    exit 1
}
step() { echo "smoke: $*"; }

# Waits up to $1 seconds for the rest of the line to succeed.
until_true() {
    local end=$((SECONDS + $1))
    shift
    until "$@"; do
        [ "$SECONDS" -lt "$end" ] || fail "gave up waiting for: $*"
        sleep 5
    done
}
# Not through a pipe: grep leaves at the first match, docker logs then fails when it is still writing, and pipefail
# makes a "no" of that.
logged() { grep -qF "$2" <<<"$(docker logs "$1" 2>&1)"; }
# Saves the key $1, and a GitHub token $3 when there is one, in the app's options on the volume $2, as Home Assistant
# does. They go in through standard input, so that no command line holds them.
key_option() {
    SERVICE_KEY=$1 GITHUB_OPTION=${3:-} python3 -c 'import json, os
token = os.environ["GITHUB_OPTION"]
options = {"ai_manager_key": os.environ["SERVICE_KEY"], **({"github_token": token} if token else {})}
print(json.dumps(options))' |
        docker run --rm -i -v "$2:/data" --entrypoint sh "$image" -c 'cat >/data/options.json'
}
inside() { docker exec "$name" "$@"; }
agent() { inside runuser -u agent -- env HOME="$home" PATH="$home/.local/bin:/usr/local/bin:/usr/bin:/bin" "$@"; }
answers() { inside curl -sk -o /dev/null --max-time 5 "$1"; }
# The answer and, after it, its status hold these words.
says() { [[ "$(inside curl -sk --max-time 5 -w ' status %{http_code}' "$1")" == *"$2"* ]]; }

# A key of the right form that GitHub does not know.
wrong=aim_$(head -c 32 /dev/urandom | base64 | tr '+/' '-_' | tr -d '=')
# A start with Protection mode on, whose log has to hold the words $1.
closed() {
    local status=0
    timeout 120 docker run --name "$name-closed" -v "$name-closed-data:/data" "$image" >/dev/null 2>&1 || status=$?
    [ "$status" -eq 1 ] || fail "without Docker's socket it ended with $status, not 1"
    logged "$name-closed" "$1" || fail "the log does not say: $1"
    docker rm "$name-closed" >/dev/null
}

step "with Protection mode on it does not start, and leaves /data alone"
closed "AI Manager needs two things before its first start"
held=$(docker run --rm -v "$name-closed-data:/data" --entrypoint ls "$image" -A /data)
[ -z "$held" ] || fail "a refused start left in /data: $held"
key_option "$wrong" "$name-closed-data"
closed "AI Manager does not start: Protection mode is on."

step "what the image holds"
named=$(docker run --rm --entrypoint cat "$image" /usr/lib/ai-manager/service.commit)
[ "$named" = "$engine" ] || fail "the image names the engine $named, not $engine"
# No bundle, no checkout and no copy of the service's files.
copies=$(docker run --rm --entrypoint find "$image" / -xdev \
    \( -name '*.bundle' -o -name .git -o -name container-contract -o -name mcp-servers \))
[ -z "$copies" ] || fail "the image carries a copy of the service: $copies"
docker run --rm --entrypoint sh "$image" -ec 'ttyd --version; gh --version; systemd-run --version; busctl --version; chromium --version; nginx -v; tshark --version >/dev/null'

step "the door to the Supervisor"
"$(dirname "$0")/smoke_door.sh" "$image"

step "with a key that GitHub does not know it does not start"
key_option "$wrong" "$name-wrong-data"
status=0
timeout 300 docker run --name "$name-wrong" -v "$name-wrong-data:/data" -v /var/run/docker.sock:/run/docker.sock \
    "$image" >/dev/null 2>&1 || status=$?
[ "$status" -eq 1 ] || fail "with a wrong key it ended with $status, not 1"
logged "$name-wrong" "Your AI Manager key does not work." || fail "the log does not say that the key does not work"
docker run --rm -v "$name-wrong-data:/data" --entrypoint test "$image" ! -e /data/app/ai-manager ||
    fail "a refused key left a checkout"

step "with a token that GitHub does not know a new install does not start"
token=$(python3 -c 'import secrets; print("gh" + "p_" + secrets.token_hex(18))')
key_option "$wrong" "$name-token-data" "$token"
status=0
timeout 300 docker run --name "$name-token" -v "$name-token-data:/data" -v /var/run/docker.sock:/run/docker.sock \
    "$image" >/dev/null 2>&1 || status=$?
[ "$status" -eq 1 ] || fail "with a wrong token it ended with $status, not 1"
logged "$name-token" "GitHub does not accept your GitHub token." || fail "the log does not say that the token is refused"
! logged "$name-token" "$token" || fail "the log holds the token"
held=$(docker run --rm -v "$name-token-data:/data" --entrypoint ls "$image" -A /data)
[ "$held" = options.json ] || fail "a refused token left in /data: $held"

step "a first start, on an ordinary network"
key_option "${SERVICE_KEY:-}" "$name-data"
docker run -d -i --name "$name" -e TZ=Pacific/Auckland -v "$name-data:/data" \
    -v /var/run/docker.sock:/run/docker.sock "$image" >/dev/null
until_true 1500 logged "$name" "update ended (rc="
logged "$name" "update ended (rc=0)" || fail "the first update failed"
if inside grep -E 'WARNING:.*(fail|download)|\.\.\. failed' "$log"; then
    fail "the first update reports a failure"
fi

agent git -C /data/app/ai-manager merge-base --is-ancestor "$engine" HEAD || fail "the checkout is older than $engine"

step "the programs of a new install"
for tool in claude codex agy; do
    agent "$home/.local/bin/$tool" --version
done
# A new install runs every server that needs no key, sign-in or subscription of another company, as far as the
# machine's memory allows. This needs a machine with 8 GB or more, which gets them all.
# These are the ports of those that run here: crawl4ai, fetch, memory, sequential-thinking, memory-bank, duckduckgo,
# code-index, paddleocr, playwright, ripgrep, serena, pandoc, echarts, tasks, backup, basic-memory and wireshark.
# Not the Home Assistant server, which has no Home Assistant to talk to.
for port in 8110 8120 8140 8160 8170 8180 8200 8210 8220 8230 8240 8310 8320 8350 8360 8370 8410; do
    until_true 300 answers "http://127.0.0.1:$port/"
done

step "GenieACS, where the processor allows it"
# How often the logs, the app's and AI Manager's own, say why it does not run.
whys() {
    { docker logs "$name" 2>&1; inside sh -c "cat $home/.local/share/ai-manager/logs/*.log" 2>/dev/null; } |
        grep -c "GenieACS stays off" || true
}
if [ "$arch" = amd64 ]; then
    agent "$home/.local/share/ai-manager/runtimes/mongodb/bin/mongod" --version
    # Its database, API, device server, file server and web interface.
    for port in 27017 7557 7547 7567 3001; do
        until_true 600 answers "http://127.0.0.1:$port/"
    done
    until_true 60 answers https://127.0.0.1:3000/
else
    status=$(agent /data/app/ai-manager/ai-manager acs status) || true
    grep -q "GenieACS stays off" <<<"$status" || fail "nothing says why GenieACS does not run"
    said=$(whys)
    # Longer than the pause between two starts of a part that cannot run.
    sleep 330
    [ "$(whys)" = "$said" ] || fail "GenieACS is being started again and again"
    inside test ! -e "$home/.local/share/ai-manager/runtimes/mongodb" || fail "MongoDB was downloaded"
fi

step "the time zone reaches the service"
# shellcheck disable=SC2016 # the shell inside the container expands these
inside sh -c 'for p in /proc/[0-9]*; do grep -q "system.service.run" $p/cmdline 2>/dev/null &&
    tr "\0" "\n" < $p/environ | grep -qx TZ=Pacific/Auckland && exit 0; done; exit 1' || fail "the service has no TZ"

step "the page and Yep Anywhere answer"
until_true 60 says https://127.0.0.1:8443/health "status 200"
until_true 120 says https://127.0.0.1:3400/health "status 200"

step "Home Assistant's address gets into the page and the chat, any other does not"
docker network create --subnet 172.30.32.0/23 "$name-ingress" >/dev/null
docker network connect --ip 172.30.33.10 "$name-ingress" "$name"
# A request from the address $1 of that network. The rest of the line goes to curl.
from() {
    local address=$1
    shift
    docker run --rm --network "$name-ingress" --ip "$address" --entrypoint curl "$image" -s --max-time 10 "$@"
}
page=http://172.30.33.10:8099
from 172.30.32.2 -fS -o /dev/null "$page/health"
from 172.30.32.2 -fS -o /dev/null "$page/chat/health"
# As Home Assistant's ingress asks: the app's path in a header, and cut off the address.
ingress=/api/hassio_ingress/smoke
# Whether the screen is told to open on Admin for the welcome: $1 is true or false.
welcomes() { [[ $(from 172.30.32.2 "$page/busy") == *"\"welcome\": $1"* ]]; }
# Admin as the screen gets it, its redirects followed. They name Home Assistant's path, which the Supervisor cuts off.
admin() {
    local path=/admin/ answer next
    for _ in 1 2 3 4 5; do
        answer=$(from 172.30.32.2 -D - -w ' status %{http_code}' -H "X-Forwarded-Prefix: $ingress" "$page$path")
        next=$(sed -n '1,/^\r$/s/^location: *//Ip' <<<"$answer" | tr -d '\r')
        [ -n "$next" ] || break
        path=${next#"$ingress"}
    done
    printf '%s' "$answer"
}
greets() { [[ $1 == *"Setting up AI Manager"* || $1 == *"Add your AI account"* ]]; }
welcome_shown() { greets "$(admin)"; }
# A page of Admin's own, which answers and greets nobody.
admin_open() {
    local answer
    answer=$(admin)
    [[ $answer == *"status 200" ]] && ! greets "$answer"
}
# A new install has no AI account: the screen opens on Admin, which shows the welcome.
until_true 60 welcomes true
until_true 60 welcome_shown
# And both ways to the chat show the page that says so.
waiting=$(from 172.30.32.2 -w ' status %{http_code}' -H "X-Forwarded-Prefix: $ingress" "$page/chat/")
[[ $waiting == *"Chat needs an AI account"*"status 503" ]] || fail "the chat does not ask for an AI account"
says https://127.0.0.1:3400/ "Chat needs an AI account" || fail "port 3400 does not ask for an AI account"
says https://127.0.0.1:3400/ "status 503" || fail "port 3400 does not answer 503 without an AI account"
# A made-up sign-in of Codex, after which the chat is there.
python3 -c 'import json, secrets; print(json.dumps({"OPENAI_API_KEY": "sk-" + secrets.token_hex(20)}))' |
    docker exec -i "$name" runuser -u agent -- sh -c "umask 077 && mkdir -p $home/.codex && cat >$home/.codex/auth.json"
until_true 120 says https://127.0.0.1:3400/ "status 200"
until_true 120 welcomes false
until_true 60 admin_open
chat=$(from 172.30.32.2 -fS -H "X-Forwarded-Prefix: $ingress" "$page/chat/")
[[ $chat == *"$ingress/chat/assets/"* ]] || fail "the chat's page does not name its files under Home Assistant's path"
[[ $chat != *'src="/assets/'* ]] || fail "the chat's page names a file at the root of Home Assistant's address"
script=$(grep -oE '<script[^>]* src="[^"]*"' <<<"$chat" | sed -n '1s/.* src="\([^"]*\)"/\1/p')
[[ $script == "$ingress/chat/"* ]] || fail "the chat's first script is at '$script'"
code=$(from 172.30.32.2 -o /dev/null -w '%{http_code}' -H "X-Forwarded-Prefix: $ingress" "$page${script#"$ingress"}")
[ "$code" = 200 ] || fail "the chat's first script answers $code"
for path in health chat/; do
    code=$(from 172.30.32.3 -o /dev/null -w '%{http_code}' "$page/$path")
    [ "$code" = 403 ] || fail "another address got $code from the page's $path"
done

if [ "$arch" = amd64 ]; then
    step "GenieACS turned off says so at its address, and turned on it is back"
    agent /data/app/ai-manager/ai-manager system features genieacs off >/dev/null
    until_true 30 says https://127.0.0.1:3000/ "<h1>GenieACS is not running</h1>"
    says https://127.0.0.1:3000/init "status 503" || fail "a stopped GenieACS does not answer 503"
    inside sh -c '! pgrep -x mongod' >/dev/null || fail "the database of a turned off GenieACS still runs"
    agent /data/app/ai-manager/ai-manager system features genieacs on >/dev/null
    until_true 120 says https://127.0.0.1:3000/init "status 200"
fi

step "what is sent to standard input arrives"
printf '\n' | timeout -s KILL 10 docker attach --sig-proxy=false "$name" >/dev/null 2>&1 || true
until_true 30 logged "$name" "[ai-manager ask] dropped an empty line"

step "it stops"
started=$SECONDS
docker stop -t 60 "$name" >/dev/null
[ $((SECONDS - started)) -lt 30 ] || fail "stopping took $((SECONDS - started)) seconds"

step "it starts without any standard input, and stays"
key_option "${SERVICE_KEY:-}" "$name-bare-data"
docker run -d --name "$name-bare" -v "$name-bare-data:/data" -v /var/run/docker.sock:/run/docker.sock "$image" >/dev/null
until_true 900 docker exec "$name-bare" pgrep -f aim_stdin.py
sleep 10
[ "$(docker inspect -f '{{.State.Running}}' "$name-bare")" = true ] || fail "the container stopped by itself"

step "passed ($arch)"
