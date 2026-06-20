#!/usr/bin/env python3
"""Deterministic mixed-failure scenario validating retry chaos handling and max-failures cutoff."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_KUJO_BIN = Path.home() / "2026" / "Kujolang" / "kujo-repos" / "kujo" / "target" / "release" / "kujo"


def find_free_port() -> int:
	with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
		sock.bind(("127.0.0.1", 0))
		return int(sock.getsockname()[1])


class _ChaosHandler(BaseHTTPRequestHandler):
	server_version = "TotalRecallChaosHarness/1.0"

	def log_message(self, _format: str, *_args: object) -> None:
		return

	def _json(self, status_code: int, payload: dict) -> None:
		body = json.dumps(payload).encode("utf-8")
		self.send_response(status_code)
		self.send_header("Content-Type", "application/json")
		self.send_header("Content-Length", str(len(body)))
		self.end_headers()
		self.wfile.write(body)

	def do_GET(self) -> None:
		state = self.server.state  # type: ignore[attr-defined]
		path_only = self.path.split("?", 1)[0]
		if path_only == "/health":
			self._json(200, {"ok": True})
			return
		if path_only == "/external/v1/meetings":
			meetings = [{"id": f"rec_chaos_{i}", "title": f"Chaos Meeting {i}", "created_at": "2026-06-01"} for i in range(1, 5)]
			self._json(200, {"meetings": meetings})
			return
		if path_only.startswith("/external/v1/recordings/") and path_only.endswith("/transcript"):
			state["transcript_calls"] = int(state.get("transcript_calls", 0)) + 1
			if state["transcript_calls"] == 1:
				self._json(429, {"error": "slow down"})
				return
			self._json(200, {"text": "Chaos transcript"})
			return
		self._json(404, {"error": "not found"})

	def do_POST(self) -> None:
		state = self.server.state  # type: ignore[attr-defined]
		path_only = self.path.split("?", 1)[0]
		if path_only != "/notes":
			self._json(404, {"error": "not found"})
			return
		state["note_calls"] = int(state.get("note_calls", 0)) + 1
		_ = self.rfile.read(int(self.headers.get("Content-Length", "0")))
		self._json(500, {"error": {"message": f"note outage #{state['note_calls']}"}})


class ChaosServer:
	def __init__(self, port: int):
		self._server = ThreadingHTTPServer(("127.0.0.1", port), _ChaosHandler)
		self._server.state = {"transcript_calls": 0, "note_calls": 0}  # type: ignore[attr-defined]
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


def write_config(path: Path, state_path: Path, port: int) -> None:
	path.write_text(
		"\n".join(
			[
				"FATHOM_API_KEY=test-key",
				f"FATHOM_API_BASE=http://127.0.0.1:{port}/external/v1",
				f"STRATA_API_BASE_URL=http://127.0.0.1:{port}",
				f"TOTALRECALL_STATE_PATH={state_path}",
				"TOTALRECALL_RETRY_MAX_ATTEMPTS=2",
				"TOTALRECALL_RETRY_BACKOFF_MS=10",
			]
		)
		+ "\n",
		encoding="utf-8",
	)


def main() -> int:
	kujo_bin = os.environ.get("KUJO_BIN", str(DEFAULT_KUJO_BIN))
	if not Path(kujo_bin).exists():
		print(f"[FAIL] Kujo runtime not found: {kujo_bin}")
		return 1

	with tempfile.TemporaryDirectory(prefix="totalrecall-chaos-") as tmp:
		tmp_path = Path(tmp)
		config_path = tmp_path / ".totalrecall.local"
		state_path = tmp_path / "state.json"
		port = find_free_port()
		write_config(config_path, state_path, port)

		server = ChaosServer(port)
		server.start()
		try:
			cmd = [
				kujo_bin,
				"run",
				str(REPO_ROOT / "src/main.kujo"),
				"--",
				"fathom",
				"pull",
				"--config",
				str(config_path),
				"--limit",
				"4",
				"--max-failures",
				"2",
				"--output",
				"json",
			]
			result = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)
		finally:
			server.stop()

		if result.returncode == 0:
			raise AssertionError(f"Chaos scenario should stop early with failures.\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}")
		payload = json.loads(result.stdout)
		if payload.get("stopped_early") is not True:
			raise AssertionError(f"Expected stopped_early=true in chaos payload: {payload}")
		if int(payload.get("counts", {}).get("failed", -1)) != 2:
			raise AssertionError(f"Expected failed=2 in chaos payload: {payload}")
		if int(server.state.get("note_calls", 0)) < 2:
			raise AssertionError(f"Expected at least two note attempts in chaos state: {server.state}")
		print("[PASS] chaos profile + max-failures scenario")
		return 0


if __name__ == "__main__":
	raise SystemExit(main())
