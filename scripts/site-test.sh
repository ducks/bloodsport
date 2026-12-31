#!/bin/bash
set -eu
mkdir -p .work
python3 -m http.server 18765 --bind 127.0.0.1 -d preview > .work/server.log 2>&1 &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
sleep .3
kill -0 "$server"
URL=http://127.0.0.1:18765 node site/test.cjs "$1"
