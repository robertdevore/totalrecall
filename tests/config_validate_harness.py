#!/usr/bin/env python3
"""Deterministic checks for keychain-backed config validation and doctor output."""

from __future__ import annotations

import json
import os
import socket
import stat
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


class _HealthHandler(BaseHTTPRequestHandler):
	server_version = "TotalRecallConfigValidateHarness/1.0"

	def log_message(self, _format: str, *_args: object) -> None:
		return

	def do_GET(self) -> None:
		path_only = self.path.split("?", 1)[0]
		if path_only == "/health":
			body = b'{"ok":true}'
			self.send_response(200)
			self.send_header("Content-Type", "application/json")
			self.send_header("Content-Length", str(len(body)))
			self.end_headers()
			self.wfile.write(body)
			return
		self.send_response(404)
		self.end_headers()


class HealthServer:
	def __init__(self, port: int):
		self._server = ThreadingHTTPServer(("127.0.0.1", port), _HealthHandler)
		self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

	def start(self) -> None:
		self._thread.start()

	def stop(self) -> None:
		self._server.shutdown()
		self._server.server_close()
		self._thread.join(timeout=2.0)


def write_fake_keychain(path: Path) -> None:
	path.write_text(
		"""#!/bin/sh
service=""
account=""
while [ "$#" -gt 0 ]; do
  case "$1" in
    find-generic-password) shift ;;
    -s) service="$2"; shift 2 ;;
    -a) account="$2"; shift 2 ;;
    -w) shift ;;
    *) shift ;;
  esac
done
case "$service" in
  totalrecall.fathom_api_key) printf 'fathom-key-from-keychain\n' ;;
  totalrecall.strata_api_token) printf 'strata-token-from-keychain\n' ;;
  totalrecall.state_encryption_key) printf 'state-key-from-keychain\n' ;;
  *) exit 1 ;;
esac
""",
		encoding="utf-8",
	)
	path.chmod(path.stat().st_mode | stat.S_IXUSR)


def write_config(path: Path, port: int, fake_keychain: Path, audit_path: Path, state_path: Path) -> None:
	path.write_text(
		"\n".join(
			[
				f"STRATA_API_BASE_URL=http://127.0.0.1:{port}",
				"TOTALRECALL_USE_KEYCHAIN=1",
				f"TOTALRECALL_KEYCHAIN_COMMAND={fake_keychain}",
				"TOTALRECALL_STATE_ENCRYPT=1",
				f"TOTALRECALL_AUDIT_LOG_PATH={audit_path}",
				f"TOTALRECALL_STATE_PATH={state_path}",
				"TOTALRECALL_DESTINATON=strata",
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

	with tempfile.TemporaryDirectory(prefix="totalrecall-config-validate-") as tmp:
		tmp_path = Path(tmp)
		port = find_free_port()
		config_path = tmp_path / ".totalrecall.local"
		fake_keychain = tmp_path / "fake-security"
		audit_path = tmp_path / "audit.jsonl"
		state_path = tmp_path / "state.json"
		write_fake_keychain(fake_keychain)
		write_config(config_path, port, fake_keychain, audit_path, state_path)

		server = HealthServer(port)
		server.start()
		try:
			validate_result = run_command(
				kujo_bin,
				"config",
				"validate",
				"--config",
				str(config_path),
				"--output",
				"json",
			)
			doctor_result = run_command(
				kujo_bin,
				"doctor",
				"--config",
				str(config_path),
				"--output",
				"json",
			)
		finally:
			server.stop()

		if validate_result.returncode != 0:
			raise AssertionError(f"config validate failed.\nSTDOUT:\n{validate_result.stdout}\nSTDERR:\n{validate_result.stderr}")
		if doctor_result.returncode != 0:
			raise AssertionError(f"doctor failed.\nSTDOUT:\n{doctor_result.stdout}\nSTDERR:\n{doctor_result.stderr}")

		validate_payload = parse_json_stdout(validate_result)
		doctor_payload = parse_json_stdout(doctor_result)

		for payload, command_name in ((validate_payload, "config validate"), (doctor_payload, "doctor")):
			if payload.get("command") != command_name:
				raise AssertionError(f"Unexpected command payload for {command_name}: {payload}")
			if payload.get("ok") is not True:
				raise AssertionError(f"Expected ok=true for {command_name}: {payload}")
			checks = payload.get("checks", [])
			if not isinstance(checks, list) or len(checks) == 0:
				raise AssertionError(f"Expected diagnostic checks for {command_name}: {payload}")
			statuses = {str(check.get("name")): str(check.get("status")) for check in checks if isinstance(check, dict)}
			for required_name in {"keychain", "strata-health", "audit-log", "state-read"}:
				if statuses.get(required_name) != "ok":
					raise AssertionError(f"Expected {required_name}=ok for {command_name}. Checks={checks}")
			if statuses.get("unknown-config-keys") != "warning":
				raise AssertionError(f"Expected unknown-config-keys warning for {command_name}. Checks={checks}")
			warnings = payload.get("warnings", [])
			if not any("TOTALRECALL_DESTINATON" in str(warning) for warning in warnings):
				raise AssertionError(f"Expected misspelled key warning in {command_name}. Payload={payload}")

		config_payload = validate_payload.get("config", {})
		if config_payload.get("use_keychain") is not True:
			raise AssertionError(f"Expected use_keychain=true in payload: {validate_payload}")
		if config_payload.get("state_encryption_enabled") is not True:
			raise AssertionError(f"Expected state_encryption_enabled=true in payload: {validate_payload}")
		if config_payload.get("fathom_api_key") != "fath...hain":
			raise AssertionError(f"Expected masked keychain-backed Fathom key in payload: {validate_payload}")
		if "TOTALRECALL_DESTINATON" not in config_payload.get("unknown_config_keys", []):
			raise AssertionError(f"Expected unknown config key payload: {validate_payload}")

		print("[PASS] config validate + doctor keychain scenario")
		return 0


if __name__ == "__main__":
	raise SystemExit(main())
