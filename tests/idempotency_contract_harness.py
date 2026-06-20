#!/usr/bin/env python3
"""Deterministic idempotency contract check: repeated identical runs must not duplicate writes."""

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


class _IdempotencyHandler(BaseHTTPRequestHandler):
	server_version = "TotalRecallIdempotencyHarness/1.0"

	def log_message(self, _format: str, *_args: object) -> None:
		return

	def _json(self, status_code: int, payload: dict) -> None:
		body = json.dumps(payload).encode("utf-8")
		self.send_response(status_code)
		self.send_header("Content-Type", "application/json")
		self.send_header("Content-Length", str(len(body)))
		self.end_headers()
		self.wfile.write(body)

	def _inc(self, key: str) -> None:
		state = self.server.state  # type: ignore[attr-defined]
		state[key] = int(state.get(key, 0)) + 1

	def do_GET(self) -> None:
		path_only = self.path.split("?", 1)[0]
		if path_only == "/health":
			self._json(200, {"ok": True})
			return
		if path_only == "/external/v1/meetings":
			self._inc("meetings_calls")
			self._json(
				200,
				{
					"meetings": [
						{"id": "rec_idempotent_1", "title": "Idempotent Meeting", "created_at": "2026-06-01"}
					]
				},
			)
			return
		if path_only == "/external/v1/recordings/rec_idempotent_1/transcript":
			self._inc("transcript_calls")
			self._json(200, {"text": "Stable transcript"})
			return

		self._json(404, {"error": "not found"})

	def do_POST(self) -> None:
		path_only = self.path.split("?", 1)[0]
		if path_only == "/notes":
			self._inc("notes_calls")
			self._json(201, {"note": {"id": "note_idempotent_1"}})
			return

		self._json(404, {"error": "not found"})


class IdempotencyServer:
	def __init__(self, port: int):
		self._server = ThreadingHTTPServer(("127.0.0.1", port), _IdempotencyHandler)
		self._server.state = {"meetings_calls": 0, "transcript_calls": 0, "notes_calls": 0}  # type: ignore[attr-defined]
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
			]
		)
		+ "\n",
		encoding="utf-8",
	)


def run_totalrecall(kujo_bin: str, config_path: Path) -> subprocess.CompletedProcess[str]:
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
	return subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)


def main() -> int:
	kujo_bin = os.environ.get("KUJO_BIN", str(DEFAULT_KUJO_BIN))
	if not Path(kujo_bin).exists():
		print(f"[FAIL] Kujo runtime not found: {kujo_bin}")
		return 1

	with tempfile.TemporaryDirectory(prefix="totalrecall-idempotency-") as tmp:
		tmp_path = Path(tmp)
		state_path = tmp_path / "state.json"
		config_path = tmp_path / ".totalrecall.local"
		port = find_free_port()
		write_config(config_path, state_path, port)

		server = IdempotencyServer(port=port)
		server.start()
		try:
			first = run_totalrecall(kujo_bin, config_path)
			second = run_totalrecall(kujo_bin, config_path)
		finally:
			server.stop()

		if first.returncode != 0:
			raise AssertionError(f"First idempotency run failed.\nSTDOUT:\n{first.stdout}\nSTDERR:\n{first.stderr}")
		if second.returncode != 0:
			raise AssertionError(f"Second idempotency run failed.\nSTDOUT:\n{second.stdout}\nSTDERR:\n{second.stderr}")

		if "Imported: 1" not in first.stdout:
			raise AssertionError(f"First run should import one note.\nSTDOUT:\n{first.stdout}")
		if "Imported: 0" not in second.stdout or "Skipped duplicates: 1" not in second.stdout:
			raise AssertionError(f"Second run should be deduplicated.\nSTDOUT:\n{second.stdout}")

		stats = server.state
		if int(stats.get("notes_calls", 0)) != 1:
			raise AssertionError(f"Idempotency contract violated; expected one note write total. Stats={stats}")

		print("[PASS] idempotency contract scenario")
		return 0


if __name__ == "__main__":
	raise SystemExit(main())
