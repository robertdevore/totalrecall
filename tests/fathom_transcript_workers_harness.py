#!/usr/bin/env python3
"""Deterministic check for bounded parallel Fathom transcript workers."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_KUJO_BIN = Path.home() / "2026" / "Kujolang" / "kujo-repos" / "kujo" / "target" / "release" / "kujo"


def find_free_port() -> int:
	with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
		sock.bind(("127.0.0.1", 0))
		return int(sock.getsockname()[1])


class _TranscriptWorkerHandler(BaseHTTPRequestHandler):
	server_version = "TotalRecallTranscriptWorkerHarness/1.0"

	def log_message(self, _format: str, *_args: object) -> None:
		return

	def _json(self, status_code: int, payload: dict) -> None:
		data = json.dumps(payload).encode("utf-8")
		self.send_response(status_code)
		self.send_header("Content-Type", "application/json")
		self.send_header("Content-Length", str(len(data)))
		self.end_headers()
		self.wfile.write(data)

	def do_GET(self) -> None:
		state = self.server.state  # type: ignore[attr-defined]
		path_only = self.path.split("?", 1)[0]

		if path_only == "/external/v1/meetings":
			self._json(
				200,
				{
					"meetings": [
						{"id": "rec_1", "title": "Meeting 1", "created_at": "2026-06-01"},
						{"id": "rec_2", "title": "Meeting 2", "created_at": "2026-06-01"},
						{"id": "rec_3", "title": "Meeting 3", "created_at": "2026-06-01"},
					]
				},
			)
			return

		if path_only.startswith("/external/v1/recordings/") and path_only.endswith("/transcript"):
			recording_id = path_only.split("/")[-2]
			with state["lock"]:
				state["active_transcripts"] += 1
				if state["active_transcripts"] > state["max_active_transcripts"]:
					state["max_active_transcripts"] = state["active_transcripts"]
				state["transcript_requests"] += 1
			try:
				time.sleep(0.35)
				self._json(200, {"text": f"Transcript for {recording_id}"})
			finally:
				with state["lock"]:
					state["active_transcripts"] -= 1
			return

		self._json(404, {"error": "not found", "path": path_only})


class TranscriptWorkerServer:
	def __init__(self, port: int):
		self._server = ThreadingHTTPServer(("127.0.0.1", port), _TranscriptWorkerHandler)
		self._server.state = {  # type: ignore[attr-defined]
			"lock": threading.Lock(),
			"active_transcripts": 0,
			"max_active_transcripts": 0,
			"transcript_requests": 0,
		}
		self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

	def start(self) -> None:
		self._thread.start()

	def stop(self) -> None:
		self._server.shutdown()
		self._server.server_close()
		self._thread.join(timeout=2.0)

	@property
	def state(self) -> dict:
		return dict(self._server.state)  # type: ignore[attr-defined]


def write_config(config_path: Path, state_path: Path, port: int) -> None:
	config_path.write_text(
		"\n".join(
			[
				"FATHOM_API_KEY=test-fathom-key",
				f"FATHOM_API_BASE=http://127.0.0.1:{port}/external/v1",
				"STRATA_API_BASE_URL=http://127.0.0.1:3999",
				f"TOTALRECALL_STATE_PATH={state_path}",
				"TOTALRECALL_FATHOM_TRANSCRIPT_WORKERS=3",
				"TOTALRECALL_FATHOM_REQUESTS_PER_SECOND=0",
				"TOTALRECALL_RETRY_JITTER_MS=0",
			]
		)
		+ "\n",
		encoding="utf-8",
	)


def run_totalrecall(config_path: Path, kujo_bin: str) -> subprocess.CompletedProcess[str]:
	cmd = [
		kujo_bin,
		"run",
		str(REPO_ROOT / "src/main.kujo"),
		"--",
		"fathom",
		"pull",
		"--config",
		str(config_path),
		"--dry-run",
		"--limit",
		"3",
		"--output",
		"json",
	]
	return subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)


def main() -> int:
	kujo_bin = os.environ.get("KUJO_BIN", str(DEFAULT_KUJO_BIN))
	if not Path(kujo_bin).exists():
		print(f"[FAIL] Kujo runtime not found: {kujo_bin}")
		return 1

	with tempfile.TemporaryDirectory(prefix="totalrecall-transcript-workers-") as tmp:
		tmp_path = Path(tmp)
		config_path = tmp_path / ".totalrecall.local"
		state_path = tmp_path / "state.json"
		port = find_free_port()

		write_config(config_path, state_path, port)
		server = TranscriptWorkerServer(port=port)
		server.start()
		try:
			result = run_totalrecall(config_path, kujo_bin)
		finally:
			server.stop()

		if result.returncode != 0:
			raise AssertionError(
				f"Transcript worker scenario failed with exit code {result.returncode}.\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
			)

		payload = json.loads(result.stdout)
		if int(payload.get("counts", {}).get("fetched_artifacts", -1)) != 3:
			raise AssertionError(f"Expected fetched_artifacts=3. Payload={payload}")

		state = server.state
		if int(state.get("transcript_requests", 0)) != 3:
			raise AssertionError(f"Expected 3 transcript requests, got {state}")
		if int(state.get("max_active_transcripts", 0)) < 2:
			raise AssertionError(f"Expected at least 2 concurrent transcript requests, got {state}")

	print("[PASS] Fathom transcript worker pool scenario")
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
