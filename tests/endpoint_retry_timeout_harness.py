#!/usr/bin/env python3
"""Deterministic checks for per-endpoint retry caps/timeouts configuration wiring."""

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


class _EndpointConfigHandler(BaseHTTPRequestHandler):
	server_version = "TotalRecallEndpointConfigHarness/1.0"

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
		mode = str(state.get("mode", "meetings_503"))
		path_only = self.path.split("?", 1)[0]

		if path_only == "/health":
			state["health_calls"] = int(state.get("health_calls", 0)) + 1
			self._json(200, {"ok": True})
			return

		if path_only == "/external/v1/meetings":
			state["meetings_calls"] = int(state.get("meetings_calls", 0)) + 1
			if mode == "meetings_503":
				self._json(503, {"error": "meetings unavailable"})
				return
			self._json(200, {"meetings": [{"id": "rec_endpoint_1", "title": "Endpoint Test", "created_at": "2026-06-01"}]})
			return

		if path_only == "/external/v1/recordings/rec_endpoint_1/transcript":
			state["transcript_calls"] = int(state.get("transcript_calls", 0)) + 1
			self._json(200, {"text": "Transcript"})
			return

		self._json(404, {"error": "not found"})

	def do_POST(self) -> None:
		state = self.server.state  # type: ignore[attr-defined]
		mode = str(state.get("mode", "meetings_503"))
		path_only = self.path.split("?", 1)[0]
		if path_only == "/notes":
			state["notes_calls"] = int(state.get("notes_calls", 0)) + 1
			if mode == "notes_503":
				self._json(503, {"error": "notes unavailable"})
				return
			self._json(201, {"note": {"id": "note_ok"}})
			return
		self._json(404, {"error": "not found"})


class HarnessServer:
	def __init__(self, port: int, mode: str):
		self._server = ThreadingHTTPServer(("127.0.0.1", port), _EndpointConfigHandler)
		self._server.state = {  # type: ignore[attr-defined]
			"mode": mode,
			"health_calls": 0,
			"meetings_calls": 0,
			"transcript_calls": 0,
			"notes_calls": 0,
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


def write_config(path: Path, state_path: Path, port: int, extra_lines: list[str]) -> None:
	base_lines = [
		"FATHOM_API_KEY=test-key",
		f"FATHOM_API_BASE=http://127.0.0.1:{port}/external/v1",
		f"STRATA_API_BASE_URL=http://127.0.0.1:{port}",
		f"TOTALRECALL_STATE_PATH={state_path}",
		"TOTALRECALL_RETRY_BACKOFF_MS=5",
	]
	path.write_text("\n".join(base_lines + extra_lines) + "\n", encoding="utf-8")


def run_totalrecall(kujo_bin: str, config_path: Path, dry_run: bool) -> subprocess.CompletedProcess[str]:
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
		"1",
	]
	if dry_run:
		cmd.append("--dry-run")
	return subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)


def main() -> int:
	kujo_bin = os.environ.get("KUJO_BIN", str(DEFAULT_KUJO_BIN))
	if not Path(kujo_bin).exists():
		print(f"[FAIL] Kujo runtime not found: {kujo_bin}")
		return 1

	with tempfile.TemporaryDirectory(prefix="totalrecall-endpoint-config-") as tmp:
		tmp_path = Path(tmp)

		# Scenario 1: meetings endpoint retry cap should be honored.
		port_a = find_free_port()
		config_a = tmp_path / "meetings_retry.local"
		state_a = tmp_path / "meetings_state.json"
		write_config(
			config_a,
			state_a,
			port_a,
			[
				"TOTALRECALL_RETRY_MAX_ATTEMPTS=6",
				"TOTALRECALL_FATHOM_MEETINGS_RETRY_MAX_ATTEMPTS=2",
				"TOTALRECALL_FATHOM_MEETINGS_TIMEOUT_MS=1500",
			],
		)
		server_a = HarnessServer(port_a, mode="meetings_503")
		server_a.start()
		try:
			result_a = run_totalrecall(kujo_bin, config_a, dry_run=True)
		finally:
			server_a.stop()

		if result_a.returncode != 3:
			raise AssertionError(f"Scenario 1 expected exit 3, got {result_a.returncode}.\nSTDOUT:\n{result_a.stdout}\nSTDERR:\n{result_a.stderr}")
		if int(server_a.state.get("meetings_calls", 0)) != 2:
			raise AssertionError(f"Scenario 1 expected exactly 2 meetings retries. State={server_a.state}")

		# Scenario 2: strata note endpoint retry cap should be honored.
		port_b = find_free_port()
		config_b = tmp_path / "note_retry.local"
		state_b = tmp_path / "note_state.json"
		write_config(
			config_b,
			state_b,
			port_b,
			[
				"TOTALRECALL_RETRY_MAX_ATTEMPTS=6",
				"TOTALRECALL_STRATA_NOTE_RETRY_MAX_ATTEMPTS=2",
				"TOTALRECALL_STRATA_NOTE_TIMEOUT_MS=1500",
			],
		)
		server_b = HarnessServer(port_b, mode="notes_503")
		server_b.start()
		try:
			result_b = run_totalrecall(kujo_bin, config_b, dry_run=False)
		finally:
			server_b.stop()

		if result_b.returncode != 3:
			raise AssertionError(f"Scenario 2 expected exit 3, got {result_b.returncode}.\nSTDOUT:\n{result_b.stdout}\nSTDERR:\n{result_b.stderr}")
		if int(server_b.state.get("notes_calls", 0)) != 2:
			raise AssertionError(f"Scenario 2 expected exactly 2 note retries. State={server_b.state}")

		print("[PASS] per-endpoint retry/timeout config scenarios")
		return 0


if __name__ == "__main__":
	raise SystemExit(main())
