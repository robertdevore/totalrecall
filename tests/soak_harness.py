#!/usr/bin/env python3
"""Deterministic high-volume dry-run to track latency and memory regressions."""

from __future__ import annotations

import json
import os
import resource
import socket
import subprocess
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_KUJO_BIN = Path.home() / "2026" / "Kujolang" / "kujo-repos" / "kujo" / "target" / "release" / "kujo"
MEETING_COUNT = 120
MAX_SECONDS = float(os.environ.get("TOTALRECALL_SOAK_MAX_SECONDS", "12"))
MAX_RSS_KB = int(os.environ.get("TOTALRECALL_SOAK_MAX_RSS_KB", "512000"))


def find_free_port() -> int:
	with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
		sock.bind(("127.0.0.1", 0))
		return int(sock.getsockname()[1])


class _SoakHandler(BaseHTTPRequestHandler):
	server_version = "TotalRecallSoakHarness/1.0"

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
			meetings = [{"id": f"rec_soak_{i}", "title": f"Soak Meeting {i}", "created_at": "2026-06-01", "transcript": {"text": f"Transcript {i}"}} for i in range(MEETING_COUNT)]
			self._json(200, {"meetings": meetings})
			return
		self._json(404, {"error": "not found"})


class SoakServer:
	def __init__(self, port: int):
		self._server = ThreadingHTTPServer(("127.0.0.1", port), _SoakHandler)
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


def normalize_ru_maxrss_kb(raw_value: int) -> int:
	if raw_value > 10_000_000:
		return int(raw_value / 1024)
	return raw_value


def main() -> int:
	kujo_bin = os.environ.get("KUJO_BIN", str(DEFAULT_KUJO_BIN))
	if not Path(kujo_bin).exists():
		print(f"[FAIL] Kujo runtime not found: {kujo_bin}")
		return 1

	with tempfile.TemporaryDirectory(prefix="totalrecall-soak-") as tmp:
		tmp_path = Path(tmp)
		config_path = tmp_path / ".totalrecall.local"
		state_path = tmp_path / "state.json"
		port = find_free_port()
		write_config(config_path, state_path, port)

		server = SoakServer(port)
		server.start()
		start_usage = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
		started_at = time.perf_counter()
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
				str(MEETING_COUNT),
				"--dry-run",
				"--output",
				"json",
			]
			result = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)
		finally:
			server.stop()
		elapsed = time.perf_counter() - started_at
		end_usage = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss

		if result.returncode != 0:
			raise AssertionError(f"Soak scenario failed.\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}")
		payload = json.loads(result.stdout)
		would_import = payload.get("plan", {}).get("would_import", [])
		if not isinstance(would_import, list) or len(would_import) != MEETING_COUNT:
			raise AssertionError(f"Expected {MEETING_COUNT} planned imports. Payload={payload}")
		if elapsed > MAX_SECONDS:
			raise AssertionError(f"Soak scenario exceeded latency budget: {elapsed:.2f}s > {MAX_SECONDS:.2f}s")

		rss_kb = normalize_ru_maxrss_kb(max(start_usage, end_usage))
		if rss_kb > MAX_RSS_KB:
			raise AssertionError(f"Soak scenario exceeded memory budget: {rss_kb}KB > {MAX_RSS_KB}KB")

		print(f"[PASS] soak scenario ({MEETING_COUNT} meetings, {elapsed:.2f}s, {rss_kb}KB)")
		return 0


if __name__ == "__main__":
	raise SystemExit(main())
