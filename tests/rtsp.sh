#!/usr/bin/env bash
# Optional integration test using MediaMTX 1.22.1 and FFmpeg with RTSP support.
set -euo pipefail
cd "$(dirname "$0")/.."
export REDBOX_CLOUD=0
tmp=$(mktemp -d)
relay=''
publisher=''
cleanup() {
    if [[ -n "$publisher" ]]; then kill "$publisher" 2>/dev/null || true; fi
    if [[ -n "$relay" ]]; then kill "$relay" 2>/dev/null || true; fi
    wait || true
    rm -rf "$tmp"
}
trap cleanup EXIT
export STREAM='rtsp://127.0.0.1:18554/exam'
publisher_url=$STREAM
config=tests/mediamtx.yml
if [[ ${1:-} == --tls ]]; then
    openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=localhost \
        -addext subjectAltName=IP:127.0.0.1 \
        -keyout "$tmp/server.key" -out "$tmp/server.crt" 2>/dev/null
    export REDBOX_CAMERA_CA="$tmp/server.crt"
    cp "$config" "$tmp/relay.yml"
    config="$tmp/relay.yml"
    cat >>"$config" <<EOF
rtspEncryption: optional
rtspsAddress: 127.0.0.1:18322
rtspServerKey: $tmp/server.key
rtspServerCert: $tmp/server.crt
EOF
    STREAM='rtsps://127.0.0.1:18322/exam'
fi
"${MEDIAMTX:-mediamtx}" "$config" &
relay=$!
sleep 1
kill -0 "$relay"
"${FFMPEG:-ffmpeg}" -v error -stream_loop -1 -re -i demo/Redbox.mp4 -c copy \
    -f rtsp -rtsp_transport tcp "$publisher_url" &
publisher=$!
sleep 2
kill -0 "$publisher"
PUBLISHER="$publisher" .venv/bin/python - <<'PY'
import os
import signal
import time
from fastapi.testclient import TestClient
import app

with TestClient(app.app, headers={'X-Redbox':'1'}) as api:
    api.post('/source', json={'mode':'rtsp','url':os.environ['STREAM']}).raise_for_status()
    for _ in range(35):
        time.sleep(1)
        state = api.get('/state').json()
        kinds = {e['kind'] for e in state['events'] if e['mode']=='rtsp'}
        print(state['status'],state['t'],sorted(kinds),flush=True)
        if len(kinds)==3 or state['status']=='Offline':
            break
    assert state['status']=='Live' and kinds=={'phone','turn','pair'}
    os.kill(int(os.environ['PUBLISHER']), signal.SIGTERM)
    app.desk.worker.join(12)
    state = api.get('/state').json()
    assert state['status']=='Offline' and not state['seq']
    print('RTSP detection and disconnection passed')
PY
