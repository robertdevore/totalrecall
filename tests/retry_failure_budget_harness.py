#!/usr/bin/env python3
"""Deterministic retry failure-budget checks (429/5xx + connection refused)."""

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


class _BudgetHandler(BaseHTTPRequestHandler):
	server_version = "TotalRecallRetryBudgetHarness/1.0"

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
		if path_only == "/external/v1/meetings":
			state["meetings_calls"] = int(state.get("meetings_calls", 0)) + 1
			mode = str(state.get("mode", "503"))
			if mode == "429":
				self._json(429, {"error": "rate limited"})
				return
			self._json(503, {"error": "upstream unavailable"})
			return

		self._json(404, {"error": "not found"})


class BudgetServer:
	def __init__(self, port: int, mode: str):
		self._server = ThreadingHTTPServer(("127.0.0.1", port), _BudgetHandler)
		self._server.state = {"mode": mode, "meetings_calls": 0}  # type: ignore[attr-defined]
		self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

	def start(self) -> None:
		self._thread.start()

	def stop(self) -> None:
		self._server.shutdown()
		self._server.server_close()
		self._thread.join(timeout=2.0)

	@property
	def meetings_calls(self) -> int:
		return int(self._server.state["meetings_calls"])  # type: ignore[attr-defined]


def write_config(path: Path, state_path: Path, fathom_base: str, retry_attempts: int) -> None:
	path.write_text(
		"\n".join(
			[
				"FATHOM_API_KEY=test-key",
				f"FATHOM_API_BASE={fathom_base}",
				"STRATA_API_BASE_URL=http://127.0.0.1:3999",
				f"TOTALRECALL_STATE_PATH={state_path}",
				f"TOTALRECALL_RETRY_MAX_ATTEMPTS={retry_attempts}",
				"TOTALRECALL_RETRY_BACKOFF_MS=10",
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
		"--dry-run",
	]
	return subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)


def assert_exit(actual: int, expected: int, label: str, stdout: str, stderr: str) -> None:
	if actual != expected:
		raise AssertionError(f"{label}: expected exit {expected}, got {actual}.\nSTDOUT:\n{stdout}\nSTDERR:\n{stderr}")


def scenario_status_budget(kujo_bin: str, tmp_path: Path, mode: str, expected_calls: int) -> None:
	port = find_free_port()
	state_path = tmp_path / f"state_{mode}.json"
	config_path = tmp_path / f"config_{mode}.local"
	write_config(config_path, state_path, f"http://127.0.0.1:{port}/external/v1", retry_attempts=expected_calls)

	server = BudgetServer(port=port, mode=mode)
	server.start()
	try:
		result = run_totalrecall(kujo_bin, config_path)
	finally:
		server.stop()

	assert_exit(result.returncode, 3, f"{mode} status failure", result.stdout, result.stderr)
	if server.meetings_calls != expected_calls:
		raise AssertionError(f"{mode} retry budget mismatch: expected {expected_calls} /meetings attempts, got {server.meetings_calls}")


def scenario_connection_refused_budget(kujo_bin: str, tmp_path: Path) -> None:
	unused_port = find_free_port()
	state_path = tmp_path / "state_conn_refused.json"
	config_path = tmp_path / "config_conn_refused.local"
	write_config(config_path, state_path, f"http://127.0.0.1:{unused_port}/external/v1", retry_attempts=3)
	result = run_totalrecall(kujo_bin, config_path)
	assert_exit(result.returncode, 3, "connection refused failure", result.stdout, result.stderr)


def main() -> int:
	kujo_bin = os.environ.get("KUJO_BIN", str(DEFAULT_KUJO_BIN))
	if not Path(kujo_bin).exists():
		print(f"[FAIL] Kujo runtime not found: {kujo_bin}")
		return 1

	with tempfile.TemporaryDirectory(prefix="totalrecall-retry-budget-") as tmp:
		tmp_path = Path(tmp)
		scenario_status_budget(kujo_bin, tmp_path, mode="503", expected_calls=3)
		scenario_status_budget(kujo_bin, tmp_path, mode="429", expected_calls=2)
		scenario_connection_refused_budget(kujo_bin, tmp_path)
		print("[PASS] retry failure budget scenarios")
		return 0


if __name__ == "__main__":
	raise SystemExit(main())
