#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TOTALRECALL_DIR="$(dirname "$SCRIPT_DIR")"
KUJO_BIN="${KUJO_BIN:-$HOME/2026/Kujolang/kujo-repos/kujo/target/release/kujo}"

TMP_DIR="$(mktemp -d /tmp/totalrecall_retry_e2e.XXXXXX)"
SERVER_SCRIPT="$TMP_DIR/mock_servers.py"
SERVER_LOG="$TMP_DIR/server.log"
STATS_PATH="$TMP_DIR/stats.json"
CONFIG_PATH="$TMP_DIR/.totalrecall.local"
STATE_PATH="$TMP_DIR/state.json"
RUN_OUTPUT="$TMP_DIR/totalrecall.out"
SERVER_PID=""

cleanup() {
	if [[ -n "$SERVER_PID" ]]; then
		kill "$SERVER_PID" >/dev/null 2>&1 || true
		wait "$SERVER_PID" 2>/dev/null || true
	fi
	rm -rf "$TMP_DIR"
}
trap cleanup EXIT

pick_port() {
	python3 - <<'PY'
import socket
s = socket.socket()
s.bind(("127.0.0.1", 0))
print(s.getsockname()[1])
s.close()
PY
}

FATHOM_PORT="$(pick_port)"
STRATA_PORT="$(pick_port)"
while [[ "$STRATA_PORT" == "$FATHOM_PORT" ]]; do
	STRATA_PORT="$(pick_port)"
done

cat > "$SERVER_SCRIPT" <<'PY'
import argparse
import json
import signal
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

parser = argparse.ArgumentParser()
parser.add_argument("--fathom-port", type=int, required=True)
parser.add_argument("--strata-port", type=int, required=True)
parser.add_argument("--stats-path", required=True)
args = parser.parse_args()

stats = {
    "fathom_meetings": 0,
    "fathom_transcript": 0,
    "strata_health": 0,
    "strata_notes": 0,
}
lock = threading.Lock()
stopping = threading.Event()


def write_stats():
    with open(args.stats_path, "w", encoding="utf-8") as f:
        json.dump(stats, f)


class FathomHandler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        return

    def _send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]

        if path == "/external/v1/meetings":
            with lock:
                stats["fathom_meetings"] += 1
                n = stats["fathom_meetings"]

            if n == 1:
                self._send_json(503, {"error": "temporary upstream outage"})
                return
            if n == 2:
                self._send_json(429, {"error": "rate limit"})
                return

            self._send_json(
                200,
                {
                    "meetings": [
                        {
                            "id": "rec_retry_1",
                            "title": "Retry E2E Meeting",
                            "created_at": "2026-06-01",
                            "recorded_at": "2026-06-01T10:00:00Z",
                            "summary": "Short summary",
                            "action_items": ["Ship retries"],
                        }
                    ]
                },
            )
            return

        if path == "/external/v1/recordings/rec_retry_1/transcript":
            with lock:
                stats["fathom_transcript"] += 1
                n = stats["fathom_transcript"]

            if n == 1:
                self._send_json(503, {"error": "transcript backend warming"})
                return

            self._send_json(200, {"text": "Transcript body from mock Fathom."})
            return

        self._send_json(404, {"error": "not found"})


class StrataHandler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        return

    def _send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path != "/health":
            self._send_json(404, {"error": "not found"})
            return

        with lock:
            stats["strata_health"] += 1
            n = stats["strata_health"]

        if n == 1:
            self._send_json(503, {"status": "starting"})
            return

        self._send_json(200, {"status": "ok"})

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if path != "/notes":
            self._send_json(404, {"error": "not found"})
            return

        _ = self.rfile.read(int(self.headers.get("Content-Length", "0")))

        with lock:
            stats["strata_notes"] += 1
            n = stats["strata_notes"]

        if n == 1:
            self._send_json(503, {"error": "temporary DB lock"})
            return

        self._send_json(201, {"note": {"id": "note_retry_1"}})


fathom_server = ThreadingHTTPServer(("127.0.0.1", args.fathom_port), FathomHandler)
strata_server = ThreadingHTTPServer(("127.0.0.1", args.strata_port), StrataHandler)

f_thread = threading.Thread(target=fathom_server.serve_forever, daemon=True)
s_thread = threading.Thread(target=strata_server.serve_forever, daemon=True)
f_thread.start()
s_thread.start()


def shutdown_and_exit(*_):
    if stopping.is_set():
        return
    stopping.set()
    fathom_server.shutdown()
    strata_server.shutdown()
    fathom_server.server_close()
    strata_server.server_close()
    write_stats()


signal.signal(signal.SIGTERM, shutdown_and_exit)
signal.signal(signal.SIGINT, shutdown_and_exit)

print(f"READY fathom={args.fathom_port} strata={args.strata_port}", flush=True)

while not stopping.is_set():
    signal.pause()

PY

python3 "$SERVER_SCRIPT" \
	--fathom-port "$FATHOM_PORT" \
	--strata-port "$STRATA_PORT" \
	--stats-path "$STATS_PATH" \
	>"$SERVER_LOG" 2>&1 &
SERVER_PID="$!"

for _ in $(seq 1 60); do
	if grep -q "READY" "$SERVER_LOG" 2>/dev/null; then
		break
	fi
	sleep 0.1
done

if ! grep -q "READY" "$SERVER_LOG" 2>/dev/null; then
	echo "Smoke failed: mock servers did not start"
	cat "$SERVER_LOG"
	exit 1
fi

cat > "$CONFIG_PATH" <<EOF
FATHOM_API_KEY=mock-key
FATHOM_API_BASE=http://127.0.0.1:${FATHOM_PORT}/external/v1
STRATA_API_BASE_URL=http://127.0.0.1:${STRATA_PORT}
TOTALRECALL_STATE_PATH=${STATE_PATH}
TOTALRECALL_RETRY_MAX_ATTEMPTS=4
TOTALRECALL_RETRY_BACKOFF_MS=20
EOF

set +e
"$KUJO_BIN" run "$TOTALRECALL_DIR/src/main.kujo" -- fathom pull --config "$CONFIG_PATH" --limit 1 --verbose >"$RUN_OUTPUT" 2>&1
RUN_EXIT="$?"
set -e

kill "$SERVER_PID" >/dev/null 2>&1 || true
wait "$SERVER_PID" 2>/dev/null || true
SERVER_PID=""

if [[ "$RUN_EXIT" -ne 0 ]]; then
	echo "Smoke failed: totalrecall command returned non-zero"
	cat "$RUN_OUTPUT"
	exit 1
fi

if [[ ! -f "$STATS_PATH" ]]; then
	echo "Smoke failed: mock server stats were not recorded"
	cat "$SERVER_LOG"
	cat "$RUN_OUTPUT"
	exit 1
fi

python3 - "$STATS_PATH" <<'PY'
import json
import sys

stats_path = sys.argv[1]
with open(stats_path, "r", encoding="utf-8") as f:
    stats = json.load(f)

required = {
    "fathom_meetings": 3,
    "fathom_transcript": 2,
    "strata_health": 2,
    "strata_notes": 2,
}

errors = []
for key, minimum in required.items():
    value = int(stats.get(key, 0))
    if value < minimum:
        errors.append(f"{key} expected >={minimum}, got {value}")

if errors:
    for err in errors:
        print(err)
    raise SystemExit(1)
PY

if ! grep -q "Imported: 1" "$RUN_OUTPUT"; then
	echo "Smoke failed: expected Imported: 1"
	cat "$RUN_OUTPUT"
	exit 1
fi

if ! grep -q "Failed: 0" "$RUN_OUTPUT"; then
	echo "Smoke failed: expected Failed: 0"
	cat "$RUN_OUTPUT"
	exit 1
fi

if [[ ! -f "$STATE_PATH" ]]; then
	echo "Smoke failed: state file not written"
	cat "$RUN_OUTPUT"
	exit 1
fi

if ! grep -q "fathom:rec_retry_1" "$STATE_PATH"; then
	echo "Smoke failed: imported record key missing from state"
	cat "$STATE_PATH"
	exit 1
fi

echo "Retry E2E smoke passed."
echo "Stats:"
cat "$STATS_PATH"
