#!/usr/bin/env python3
"""Deterministic checks for Strata response variants and health diagnostics."""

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


class _ContractHandler(BaseHTTPRequestHandler):
	server_version = "TotalRecallStrataContractHarness/1.0"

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
		mode = str(state.get("mode", "top_level_id"))
		path_only = self.path.split("?", 1)[0]
		if path_only == "/health":
			if mode == "health_401":
				self._json(401, {"error": {"message": "bad token"}})
				return
			if mode == "health_404":
				self._json(404, {"message": "missing endpoint"})
				return
			self._json(200, {"ok": True})
			return
		if path_only == "/external/v1/meetings":
			self._json(200, {"meetings": [{"id": f"rec_{mode}", "title": f"Contract {mode}", "created_at": "2026-06-01"}]})
			return
		if path_only.startswith("/external/v1/recordings/") and path_only.endswith("/transcript"):
			self._json(200, {"content": f"Transcript for {mode}"})
			return
		self._json(404, {"error": "not found"})

	def do_POST(self) -> None:
		state = self.server.state  # type: ignore[attr-defined]
		mode = str(state.get("mode", "top_level_id"))
		path_only = self.path.split("?", 1)[0]
		if path_only != "/notes":
			self._json(404, {"error": "not found"})
			return
		_ = self.rfile.read(int(self.headers.get("Content-Length", "0")))
		if mode == "top_level_id":
			self._json(201, {"id": "note_top_level"})
			return
		if mode == "nested_note":
			self._json(201, {"data": {"note": {"id": "note_nested"}}})
			return
		self._json(503, {"error": {"message": "temporary outage"}})


class ContractServer:
	def __init__(self, port: int, mode: str):
		self._server = ThreadingHTTPServer(("127.0.0.1", port), _ContractHandler)
		self._server.state = {"mode": mode}  # type: ignore[attr-defined]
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
	path.chmod(0o600)


def run_command(kujo_bin: str, *args: str) -> subprocess.CompletedProcess[str]:
	cmd = [kujo_bin, "run", str(REPO_ROOT / "src/main.kujo"), "--", *args]
	return subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)


def parse_json_stdout(result: subprocess.CompletedProcess[str]) -> dict:
	payload = json.loads(result.stdout)
	if not isinstance(payload, dict):
		raise AssertionError(f"Expected JSON payload, got: {payload}")
	return payload


def run_pull_scenario(kujo_bin: str, mode: str) -> None:
	with tempfile.TemporaryDirectory(prefix=f"totalrecall-strata-{mode}-") as tmp:
		tmp_path = Path(tmp)
		port = find_free_port()
		config_path = tmp_path / ".totalrecall.local"
		state_path = tmp_path / "state.json"
		write_config(config_path, state_path, port)

		server = ContractServer(port, mode)
		server.start()
		try:
			result = run_command(
				kujo_bin,
				"fathom",
				"pull",
				"--config",
				str(config_path),
				"--limit",
				"1",
				"--output",
				"json",
			)
		finally:
			server.stop()

		if result.returncode != 0:
			raise AssertionError(f"Pull scenario {mode} failed.\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}")
		payload = parse_json_stdout(result)
		if int(payload.get("counts", {}).get("imported", -1)) != 1:
			raise AssertionError(f"Expected one imported artifact for {mode}: {payload}")


def run_health_scenario(kujo_bin: str, mode: str, expected_fragment: str) -> None:
	with tempfile.TemporaryDirectory(prefix=f"totalrecall-health-{mode}-") as tmp:
		tmp_path = Path(tmp)
		port = find_free_port()
		config_path = tmp_path / ".totalrecall.local"
		state_path = tmp_path / "state.json"
		write_config(config_path, state_path, port)

		server = ContractServer(port, mode)
		server.start()
		try:
			result = run_command(
				kujo_bin,
				"doctor",
				"--config",
				str(config_path),
				"--output",
				"json",
			)
		finally:
			server.stop()

		if result.returncode != 2:
			raise AssertionError(f"Doctor scenario {mode} expected exit 2.\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}")
		payload = parse_json_stdout(result)
		if payload.get("ok") is not False:
			raise AssertionError(f"Expected ok=false for doctor mode {mode}: {payload}")
		error_blob = "\n".join(str(item) for item in payload.get("errors", []))
		if expected_fragment not in error_blob:
			raise AssertionError(f"Expected fragment {expected_fragment!r} in doctor errors for {mode}: {payload}")


def main() -> int:
	kujo_bin = os.environ.get("KUJO_BIN", str(DEFAULT_KUJO_BIN))
	if not Path(kujo_bin).exists():
		print(f"[FAIL] Kujo runtime not found: {kujo_bin}")
		return 1

	run_pull_scenario(kujo_bin, "top_level_id")
	run_pull_scenario(kujo_bin, "nested_note")
	run_health_scenario(kujo_bin, "health_401", "STRATA_API_TOKEN")
	run_health_scenario(kujo_bin, "health_404", "STRATA_API_BASE_URL")
	print("[PASS] strata response contract scenarios")
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
