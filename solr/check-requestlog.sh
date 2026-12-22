#!/bin/sh
# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

# Manual check of the Solr request log on stdout. Builds this image, starts it on a free localhost port, sends one
# request with an X-Forwarded-For header and one with an Authorization header, then checks the container's stdout:
# the forwarded address must be there, the Authorization value must not. The container is removed at the end.
#
#   sh solr/check-requestlog.sh
#
# Needs docker and python3 on the host. Nothing is pushed.

set -eu

HERE=$(cd "$(dirname "$0")" && pwd)
IMAGE=${SOLR_CHECK_IMAGE:-healthri-solr:requestlog-check}
FORWARDED=198.51.100.77
CANARY=canary-authorization-$$
PORT=$(python3 -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1]); s.close()')
CONTAINER=""

cleanup() {
    if [ -n "$CONTAINER" ]; then
        docker rm -f "$CONTAINER" >/dev/null 2>&1 || true
    fi
}
trap cleanup EXIT INT TERM

docker build -q -t "$IMAGE" "$HERE" >/dev/null
CONTAINER=$(docker run -d -p "127.0.0.1:$PORT:8983" "$IMAGE")

i=0
until curl -fsS -o /dev/null "http://127.0.0.1:$PORT/solr/ckan/admin/ping" 2>/dev/null; do
    i=$((i + 1))
    if [ "$i" -gt 120 ]; then
        echo "FAIL: Solr did not answer on port $PORT within 120 s" >&2
        docker logs "$CONTAINER" 2>&1 | tail -40 >&2
        exit 1
    fi
    sleep 1
done

curl -fsS -o /dev/null -H "X-Forwarded-For: $FORWARDED" "http://127.0.0.1:$PORT/solr/ckan/select?q=*:*&rows=0"
curl -fsS -o /dev/null -H "Authorization: Bearer $CANARY" "http://127.0.0.1:$PORT/solr/ckan/select?q=*:*&rows=0"
sleep 2

LOG=$(docker logs "$CONTAINER" 2>&1)
if printf '%s\n' "$LOG" | grep -q "$FORWARDED"; then
    echo "ok: the forwarded address is in the request log on stdout"
else
    echo "FAIL: the forwarded address is not in the stdout log" >&2
    printf '%s\n' "$LOG" | grep -i "request\|select" | tail -20 >&2 || true
    exit 1
fi
if printf '%s\n' "$LOG" | grep -q "$CANARY"; then
    echo "FAIL: an Authorization value reached the stdout log" >&2
    exit 1
fi
echo "ok: the Authorization value is not in the stdout log"
