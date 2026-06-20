#!/usr/bin/env python3
"""Deterministic integration checks for TotalRecall retry behavior.

This harness validates two scenarios end-to-end:
1) Retry on transient HTTP status failures (429/503).
2) Retry on transport failures (connection refused) by delaying server startup.
"""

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


class _ScenarioHandler(BaseHTTPRequestHandler):
	server_version = "TotalRecallRetryHarness/1.0"

	def log_message(self, _format: str, *_args: object) -> None:
		return

	def _json(self, status_code: int, payload: dict) -> None:
		data = json.dumps(payload).encode("utf-8")
		self.send_response(status_code)
		self.send_header("Content-Type", "application/json")
		self.send_header("Content-Length", str(len(data)))
		self.end_headers()
		self.wfile.write(data)

	def _record(self, path: str) -> int:
		state = self.server.state  # type: ignore[attr-defined]
		counts = state["counts"]
		counts[path] = counts.get(path, 0) + 1
		return int(counts[path])

	def do_GET(self) -> None:
		state = self.server.state  # type: ignore[attr-defined]
		mode = state["mode"]
		path_only = self.path.split("?", 1)[0]
		hit = self._record(path_only)

		if path_only == "/health":
			if mode == "status" and hit == 1:
				self._json(503, {"error": "temporary health failure"})
				return
			self._json(200, {"ok": True})
			return

		if path_only == "/external/v1/meetings":
			if mode == "status" and hit == 1:
				self._json(429, {"error": "retry later"})
				return
			self._json(
				200,
				{
					"meetings": [
						{
							"id": "rec_retry_1",
							"title": "Retry Harness Meeting",
							"created_at": "2026-06-01",
							"recorded_at": "2026-06-01",
						}
					]
				},
			)
			return

		if path_only == "/external/v1/recordings/rec_retry_1/transcript":
			if mode == "status" and hit == 1:
				self._json(503, {"error": "upstream busy"})
				return
			self._json(200, {"text": "Hello from retry harness transcript."})
			return

		self._json(404, {"error": "not found", "path": path_only})

	def do_POST(self) -> None:
		state = self.server.state  # type: ignore[attr-defined]
		mode = state["mode"]
		path_only = self.path.split("?", 1)[0]
		hit = self._record(path_only)

		length = int(self.headers.get("Content-Length", "0"))
		_ = self.rfile.read(length) if length > 0 else b""

		if path_only == "/notes":
			if mode == "status" and hit == 1:
				self._json(503, {"error": "temporary write failure"})
				return
			self._json(201, {"note": {"id": "note_retry_ok"}})
			return

		self._json(404, {"error": "not found", "path": path_only})


class ScenarioServer:
	def __init__(self, port: int, mode: str):
		self._server = ThreadingHTTPServer(("127.0.0.1", port), _ScenarioHandler)
		self._server.state = {"mode": mode, "counts": {}}  # type: ignore[attr-defined]
		self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

	def start(self) -> None:
		self._thread.start()

	def stop(self) -> None:
		self._server.shutdown()
		self._server.server_close()
		self._thread.join(timeout=2.0)

	@property
	def counts(self) -> dict:
		return dict(self._server.state["counts"])  # type: ignore[attr-defined]


def write_config(config_path: Path, state_path: Path, port: int, retries: int, backoff_ms: int) -> None:
	config_path.write_text(
		"\n".join(
			[
				"FATHOM_API_KEY=test-fathom-key",
				f"FATHOM_API_BASE=http://127.0.0.1:{port}/external/v1",
				f"STRATA_API_BASE_URL=http://127.0.0.1:{port}",
				f"TOTALRECALL_STATE_PATH={state_path}",
				f"TOTALRECALL_RETRY_MAX_ATTEMPTS={retries}",
				f"TOTALRECALL_RETRY_BACKOFF_MS={backoff_ms}",
			],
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
		"--limit",
		"1",
		"--verbose",
	]
	return subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)


def assert_contains(text: str, needle: str, context: str) -> None:
	if needle not in text:
		raise AssertionError(f"Expected '{needle}' in {context}.\nOutput:\n{text}")


def case_status_retry(kujo_bin: str) -> None:
	with tempfile.TemporaryDirectory(prefix="totalrecall-retry-status-") as tmp:
		tmp_path = Path(tmp)
		config_path = tmp_path / ".totalrecall.local"
		state_path = tmp_path / "state.json"
		port = find_free_port()

		write_config(config_path, state_path, port, retries=3, backoff_ms=100)
		server = ScenarioServer(port=port, mode="status")
		server.start()
		try:
			result = run_totalrecall(config_path, kujo_bin)
		finally:
			server.stop()

		if result.returncode != 0:
			raise AssertionError(f"Status retry scenario failed with exit code {result.returncode}.\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}")

		assert_contains(result.stdout, "Imported: 1", "status retry scenario output")

		counts = server.counts
		for endpoint in [
			"/health",
			"/external/v1/meetings",
			"/external/v1/recordings/rec_retry_1/transcript",
			"/notes",
		]:
			hits = int(counts.get(endpoint, 0))
			if hits < 2:
				raise AssertionError(f"Expected >=2 hits for {endpoint} in status retry scenario, got {hits}. Counts={counts}")



def case_transport_retry(kujo_bin: str) -> None:
	with tempfile.TemporaryDirectory(prefix="totalrecall-retry-transport-") as tmp:
		tmp_path = Path(tmp)
		config_path = tmp_path / ".totalrecall.local"
		state_path = tmp_path / "state.json"
		port = find_free_port()

		write_config(config_path, state_path, port, retries=5, backoff_ms=100)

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
		]

		proc = subprocess.Popen(cmd, cwd=str(REPO_ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
		time.sleep(0.45)

		server = ScenarioServer(port=port, mode="success")
		server.start()
		try:
			stdout, stderr = proc.communicate(timeout=20)
		finally:
			server.stop()

		if proc.returncode != 0:
			raise AssertionError(f"Transport retry scenario failed with exit code {proc.returncode}.\nSTDOUT:\n{stdout}\nSTDERR:\n{stderr}")

		assert_contains(stdout, "Imported: 1", "transport retry scenario output")

		counts = server.counts
		if int(counts.get("/health", 0)) < 1:
			raise AssertionError(f"Expected at least one /health request in transport retry scenario. Counts={counts}")


def main() -> int:
	kujo_bin = os.environ.get("KUJO_BIN", str(DEFAULT_KUJO_BIN))
	if not Path(kujo_bin).exists():
		print(f"[FAIL] Kujo runtime not found: {kujo_bin}")
		return 1

	print("[RUN] status retry scenario (429/503)")
	case_status_retry(kujo_bin)
	print("[PASS] status retry scenario")

	print("[RUN] transport retry scenario (delayed server startup)")
	case_transport_retry(kujo_bin)
	print("[PASS] transport retry scenario")

	print("[PASS] All retry integration scenarios")
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
