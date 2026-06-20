#!/usr/bin/env python3
"""Deterministic check for --log-format json structured logs."""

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


class _LoggingHandler(BaseHTTPRequestHandler):
	server_version = "TotalRecallLoggingHarness/1.0"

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
		path_only = self.path.split("?", 1)[0]
		if path_only == "/health":
			self._json(200, {"ok": True})
			return
		if path_only == "/external/v1/meetings":
			self._json(200, {"meetings": [{"id": "rec_log_1", "title": "Structured Logs", "created_at": "2026-06-01"}]})
			return
		if path_only == "/external/v1/recordings/rec_log_1/transcript":
			self._json(200, {"text": "Transcript"})
			return
		self._json(404, {"error": "not found"})

	def do_POST(self) -> None:
		path_only = self.path.split("?", 1)[0]
		if path_only == "/notes":
			self._json(201, {"note": {"id": "note_log_1"}})
			return
		self._json(404, {"error": "not found"})


class LoggingServer:
	def __init__(self, port: int):
		self._server = ThreadingHTTPServer(("127.0.0.1", port), _LoggingHandler)
		self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

	def start(self) -> None:
		self._thread.start()

	def stop(self) -> None:
		self._server.shutdown()
		self._server.server_close()
		self._thread.join(timeout=2.0)


def write_config(path: Path, state_path: Path, port: int) -> None:
	path.write_text(
		"\n".join(
			[
				"FATHOM_API_KEY=test-key",
				f"FATHOM_API_BASE=http://127.0.0.1:{port}/external/v1",
				f"STRATA_API_BASE_URL=http://127.0.0.1:{port}",
				f"TOTALRECALL_STATE_PATH={state_path}",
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

	with tempfile.TemporaryDirectory(prefix="totalrecall-logging-") as tmp:
		tmp_path = Path(tmp)
		config_path = tmp_path / ".totalrecall.local"
		state_path = tmp_path / "state.json"
		port = find_free_port()
		write_config(config_path, state_path, port)

		server = LoggingServer(port=port)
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
				"1",
				"--verbose",
				"--log-format",
				"json",
			]
			result = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)
		finally:
			server.stop()

		if result.returncode != 0:
			raise AssertionError(f"structured logging run failed.\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}")

		events: list[dict] = []
		for line in result.stdout.splitlines():
			line = line.strip()
			if not line.startswith("{"):
				continue
			try:
				payload = json.loads(line)
			except Exception:
				continue
			if not isinstance(payload, dict):
				continue
			required = {"run_id", "source_id", "step", "duration_ms"}
			if required.issubset(payload.keys()):
				events.append(payload)

		if len(events) == 0:
			raise AssertionError(f"No structured log events found.\nSTDOUT:\n{result.stdout}")

		for event in events:
			if not isinstance(event.get("run_id"), str) or event.get("run_id") == "":
				raise AssertionError(f"Invalid run_id in event: {event}")
			if not isinstance(event.get("step"), str) or event.get("step") == "":
				raise AssertionError(f"Invalid step in event: {event}")
			if not isinstance(event.get("duration_ms"), (int, float)):
				raise AssertionError(f"Invalid duration_ms type in event: {event}")

		source_events = [e for e in events if e.get("source_id") == "rec_log_1"]
		if len(source_events) == 0:
			raise AssertionError(f"Expected at least one event with source_id=rec_log_1. Events={events}")

		steps = {str(e.get("step")) for e in events}
		for expected in {"run_start", "fathom_pull", "artifact_upsert", "run_complete"}:
			if expected not in steps:
				raise AssertionError(f"Missing structured log step '{expected}'. Steps={steps}")

		print("[PASS] structured logging scenario")
		return 0


if __name__ == "__main__":
	raise SystemExit(main())
