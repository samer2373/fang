#!/bin/sh
# Starts the app on a free port with empty data and talks to it like a browser would.
set -eu
FANG=${FANG:-fang}
HERE=$(cd "$(dirname "$0")" && pwd)
T=$(mktemp -d)
APP=
trap '[ -z "$APP" ] || kill $APP 2>/dev/null; wait; cd /; rm -rf "$T" || true' EXIT
"$FANG" test "$HERE/main.fang"
"$FANG" build "$HERE/main.fang" -o "$T/app"
cd "$T"
start() {
    PORT=0 ./app > out & APP=$!
    i=0; until grep -q http out; do i=$((i + 1)); [ $i -lt 100 ] || { echo "did not start"; exit 1; }; sleep 0.05; done
    URL=$(sed 's/open //' out)
}
call() { curl -s -b "$1" -c "$1" -X "$2" -H 'Content-Type: application/json' ${4:+-d "$4"} "$URL$3"; }
want() { case "$2" in *"$1"*) ;; *) echo "FAILED: wanted $1, got $2"; exit 1 ;; esac; }
start
want "<title>Tasks" "$(curl -s "$URL/")"
want "does not answer to this name" "$(curl -s -H "Host: page.example" "$URL/")"
want "log in first" "$(call ann GET /api/tasks)"
want "8 to 200" "$(call ann POST /api/signup '{"name":"ann","password":"short"}')"
want '"user":"ann"' "$(call ann POST /api/signup '{"name":"ann","password":"correct horse"}')"
want "taken" "$(call x POST /api/signup '{"name":"ann","password":"another one"}')"
want "missing field" "$(call x POST /api/login '{"name":"ann"}')"
want "wrong name" "$(call x POST /api/login '{"name":"ann","password":"wrong horse"}')"
want '"title":"buy <milk>"' "$(call ann POST /api/tasks '{"title":" buy <milk> "}')"
want '"done":true' "$(call ann POST /api/tasks/1 '{"done":true}')"
want '"user":"bob"' "$(call bob POST /api/signup '{"name":"bob","password":"battery staple"}')"
want "[]" "$(call bob GET /api/tasks)"
want "no such task" "$(call bob DELETE /api/tasks/1)"
want "send application/json" "$(curl -s -b ann -d '{"title":"forged"}' "$URL/api/tasks")"
kill -9 $APP; wait $APP 2>/dev/null || true          # a crash must lose nothing
start
want '"title":"buy <milk>","done":true' "$(call ann GET /api/tasks)"
want '"title":"buy' "$(call ann DELETE /api/tasks/1)"
want "[]" "$(call ann GET /api/tasks)"
call ann POST /api/logout > /dev/null
want "log in first" "$(call ann GET /api/tasks)"
echo "all fine"
