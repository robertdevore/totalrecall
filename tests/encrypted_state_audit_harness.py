#!/usr/bin/env python3
"""Deterministic checks for encrypted state mode, audit logging, and state commands."""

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


class _ImportHandler(BaseHTTPRequestHandler):
	server_version = "TotalRecallEncryptedStateHarness/1.0"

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
			self._json(200, {"meetings": [{"id": "rec_secret_1", "title": "Encrypted Sync", "created_at": "2026-06-01"}]})
			return
		if path_only == "/external/v1/recordings/rec_secret_1/transcript":
			self._json(200, {"text": "Sensitive transcript payload"})
			return
		self._json(404, {"error": "not found"})

	def do_POST(self) -> None:
		path_only = self.path.split("?", 1)[0]
		if path_only == "/notes":
			self._json(201, {"note": {"id": "note_secret_1"}})
			return
		self._json(404, {"error": "not found"})


class ImportServer:
	def __init__(self, port: int):
		self._server = ThreadingHTTPServer(("127.0.0.1", port), _ImportHandler)
		self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

	def start(self) -> None:
		self._thread.start()

	def stop(self) -> None:
		self._server.shutdown()
		self._server.server_close()
		self._thread.join(timeout=2.0)


def write_config(path: Path, state_path: Path, audit_path: Path, port: int) -> None:
	path.write_text(
		"\n".join(
			[
				"FATHOM_API_KEY=test-key",
				f"FATHOM_API_BASE=http://127.0.0.1:{port}/external/v1",
				f"STRATA_API_BASE_URL=http://127.0.0.1:{port}",
				f"TOTALRECALL_STATE_PATH={state_path}",
				"TOTALRECALL_STATE_ENCRYPT=1",
				"TOTALRECALL_STATE_ENCRYPTION_KEY=super-secret-state-key",
				f"TOTALRECALL_AUDIT_LOG_PATH={audit_path}",
			]
		)
		+ "\n",
		encoding="utf-8",
	)


def run_command(kujo_bin: str, *args: str) -> subprocess.CompletedProcess[str]:
	cmd = [kujo_bin, "run", str(REPO_ROOT / "src/main.kujo"), "--", *args]
	return subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)


def parse_json_stdout(result: subprocess.CompletedProcess[str]) -> dict:
	try:
		payload = json.loads(result.stdout)
	except Exception as exc:
		raise AssertionError(f"Expected JSON stdout.\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}") from exc
	if not isinstance(payload, dict):
		raise AssertionError(f"Expected top-level JSON object. Payload={payload}")
	return payload


def main() -> int:
	kujo_bin = os.environ.get("KUJO_BIN", str(DEFAULT_KUJO_BIN))
	if not Path(kujo_bin).exists():
		print(f"[FAIL] Kujo runtime not found: {kujo_bin}")
		return 1

	with tempfile.TemporaryDirectory(prefix="totalrecall-encrypted-state-") as tmp:
		tmp_path = Path(tmp)
		config_path = tmp_path / ".totalrecall.local"
		state_path = tmp_path / "state.json"
		audit_path = tmp_path / "audit.jsonl"
		port = find_free_port()
		write_config(config_path, state_path, audit_path, port)

		server = ImportServer(port)
		server.start()
		try:
			pull_result = run_command(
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
			inspect_result = run_command(
				kujo_bin,
				"state",
				"inspect",
				"--config",
				str(config_path),
				"--output",
				"json",
			)
			prune_result = run_command(
				kujo_bin,
				"state",
				"prune",
				"--config",
				str(config_path),
				"--before",
				"2026-12-31",
				"--dry-run",
				"--output",
				"json",
			)
		finally:
			server.stop()

		if pull_result.returncode != 0:
			raise AssertionError(f"encrypted-state import failed.\nSTDOUT:\n{pull_result.stdout}\nSTDERR:\n{pull_result.stderr}")
		if inspect_result.returncode != 0:
			raise AssertionError(f"state inspect failed.\nSTDOUT:\n{inspect_result.stdout}\nSTDERR:\n{inspect_result.stderr}")
		if prune_result.returncode != 0:
			raise AssertionError(f"state prune dry-run failed.\nSTDOUT:\n{prune_result.stdout}\nSTDERR:\n{prune_result.stderr}")

		pull_payload = parse_json_stdout(pull_result)
		inspect_payload = parse_json_stdout(inspect_result)
		prune_payload = parse_json_stdout(prune_result)

		counts = pull_payload.get("counts", {})
		if int(counts.get("imported", -1)) != 1:
			raise AssertionError(f"Expected imported=1 for pull payload: {pull_payload}")

		raw_state = state_path.read_text(encoding="utf-8")
		if '"encrypted":true' not in raw_state:
			raise AssertionError(f"Expected encrypted state envelope. Raw state:\n{raw_state}")
		if "Encrypted Sync" in raw_state or "Sensitive transcript payload" in raw_state:
			raise AssertionError(f"Encrypted state should not contain plaintext payload. Raw state:\n{raw_state}")

		if int(inspect_payload.get("import_count", -1)) != 1:
			raise AssertionError(f"Expected one tracked import in state inspect payload: {inspect_payload}")
		entries = inspect_payload.get("entries", [])
		if not isinstance(entries, list) or len(entries) != 1:
			raise AssertionError(f"Expected one state inspect entry: {inspect_payload}")

		if prune_payload.get("dry_run") is not True or int(prune_payload.get("pruned_count", -1)) != 1:
			raise AssertionError(f"Expected prune dry-run to report one pruned entry: {prune_payload}")

		audit_lines = [json.loads(line) for line in audit_path.read_text(encoding="utf-8").splitlines() if line.strip()]
		event_types = {str(line.get("event_type")) for line in audit_lines}
		for expected in {"run_started", "destination_preflight_ok", "artifact_imported", "run_completed"}:
			if expected not in event_types:
				raise AssertionError(f"Expected audit event {expected}. Events={audit_lines}")

		print("[PASS] encrypted state + audit logging scenario")
		return 0


if __name__ == "__main__":
	raise SystemExit(main())
