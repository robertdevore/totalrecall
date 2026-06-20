#!/usr/bin/env python3
"""Deterministic checks for Fathom request pacing."""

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


class _PacingHandler(BaseHTTPRequestHandler):
	server_version = "TotalRecallPacingHarness/1.0"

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
		state["request_times"].append(time.monotonic())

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
			self._json(200, {"text": f"Transcript for {recording_id}"})
			return

		self._json(404, {"error": "not found", "path": path_only})


class PacingServer:
	def __init__(self, port: int):
		self._server = ThreadingHTTPServer(("127.0.0.1", port), _PacingHandler)
		self._server.state = {  # type: ignore[attr-defined]
			"request_times": [],
		}
		self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

	def start(self) -> None:
		self._thread.start()

	def stop(self) -> None:
		self._server.shutdown()
		self._server.server_close()
		self._thread.join(timeout=2.0)

	@property
	def request_times(self) -> list[float]:
		return list(self._server.state["request_times"])  # type: ignore[attr-defined]


def write_config(config_path: Path, state_path: Path, port: int) -> None:
	config_path.write_text(
		"\n".join(
			[
				"FATHOM_API_KEY=test-fathom-key",
				f"FATHOM_API_BASE=http://127.0.0.1:{port}/external/v1",
				"STRATA_API_BASE_URL=http://127.0.0.1:3999",
				f"TOTALRECALL_STATE_PATH={state_path}",
				"TOTALRECALL_FATHOM_REQUESTS_PER_SECOND=2",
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
	]
	return subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)


def main() -> int:
	kujo_bin = os.environ.get("KUJO_BIN", str(DEFAULT_KUJO_BIN))
	if not Path(kujo_bin).exists():
		print(f"[FAIL] Kujo runtime not found: {kujo_bin}")
		return 1

	with tempfile.TemporaryDirectory(prefix="totalrecall-pacing-") as tmp:
		tmp_path = Path(tmp)
		config_path = tmp_path / ".totalrecall.local"
		state_path = tmp_path / "state.json"
		port = find_free_port()

		write_config(config_path, state_path, port)
		server = PacingServer(port=port)
		server.start()
		try:
			result = run_totalrecall(config_path, kujo_bin)
		finally:
			server.stop()

		if result.returncode != 0:
			raise AssertionError(f"Pacing scenario failed with exit code {result.returncode}.\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}")

		request_times = server.request_times
		if len(request_times) != 4:
			raise AssertionError(f"Expected 4 paced Fathom requests, got {len(request_times)}. Times={request_times}")

		min_delta = min(later - earlier for earlier, later in zip(request_times, request_times[1:]))
		if min_delta < 0.40:
			raise AssertionError(
				f"Expected paced requests to be spaced by at least 0.40s, got min delta {min_delta:.3f}s. Times={request_times}"
			)

	print("[PASS] Fathom request pacing scenario")
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
