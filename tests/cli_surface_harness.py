#!/usr/bin/env python3
"""Deterministic checks for plan mode and JSON stdout surfaces."""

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


class _PlanHandler(BaseHTTPRequestHandler):
	server_version = "TotalRecallCliSurfaceHarness/1.0"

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
		if path_only == "/external/v1/meetings":
			self._json(200, {"meetings": [{"id": "rec_plan_1", "title": "Plan A", "created_at": "2026-06-01"}, {"id": "rec_plan_2", "title": "Plan B", "created_at": "2026-06-01"}]})
			return
		if path_only == "/external/v1/recordings/rec_plan_1/transcript":
			self._json(200, {"text": "Transcript A"})
			return
		if path_only == "/external/v1/recordings/rec_plan_2/transcript":
			self._json(200, {"text": "Transcript B"})
			return
		self._json(404, {"error": "not found"})


class PlanServer:
	def __init__(self, port: int):
		self._server = ThreadingHTTPServer(("127.0.0.1", port), _PlanHandler)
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

	version_result = subprocess.run(
		[kujo_bin, "run", str(REPO_ROOT / "src/main.kujo"), "--", "--version"],
		cwd=str(REPO_ROOT),
		capture_output=True,
		text=True,
	)
	if version_result.returncode != 0 or version_result.stdout.strip() != "TotalRecall 0.1.0":
		raise AssertionError(f"--version failed.\nSTDOUT:\n{version_result.stdout}\nSTDERR:\n{version_result.stderr}")

	with tempfile.TemporaryDirectory(prefix="totalrecall-cli-surface-") as tmp:
		tmp_path = Path(tmp)
		config_path = tmp_path / ".totalrecall.local"
		state_path = tmp_path / "state.json"
		port = find_free_port()
		write_config(config_path, state_path, port)

		server = PlanServer(port)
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
				"2",
				"--plan",
				"--output",
				"json",
			]
			result = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)
		finally:
			server.stop()

		if result.returncode != 0:
			raise AssertionError(f"CLI surface scenario failed.\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}")
		payload = json.loads(result.stdout)
		if payload.get("dry_run") is not True:
			raise AssertionError(f"Expected dry_run=true for --plan payload: {payload}")
		would_import = payload.get("plan", {}).get("would_import", [])
		if not isinstance(would_import, list) or len(would_import) != 2:
			raise AssertionError(f"Expected two planned imports for --plan payload: {payload}")
		print("[PASS] CLI surface plan/json scenario")
		return 0


if __name__ == "__main__":
	raise SystemExit(main())
