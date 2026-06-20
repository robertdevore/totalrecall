#!/usr/bin/env python3
"""Deterministic checks for src/main.kujo exit-code classes."""

from __future__ import annotations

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


class _ParseFailureHandler(BaseHTTPRequestHandler):
	def log_message(self, _format: str, *_args: object) -> None:
		return

	def do_GET(self) -> None:
		path_only = self.path.split("?", 1)[0]
		if path_only == "/external/v1/meetings":
			body = b"not-json"
			self.send_response(200)
			self.send_header("Content-Type", "application/json")
			self.send_header("Content-Length", str(len(body)))
			self.end_headers()
			self.wfile.write(body)
			return

		self.send_response(404)
		self.end_headers()


class _WriteFailureHandler(BaseHTTPRequestHandler):
	def log_message(self, _format: str, *_args: object) -> None:
		return

	def _json(self, status_code: int, payload: str) -> None:
		data = payload.encode("utf-8")
		self.send_response(status_code)
		self.send_header("Content-Type", "application/json")
		self.send_header("Content-Length", str(len(data)))
		self.end_headers()
		self.wfile.write(data)

	def do_GET(self) -> None:
		path_only = self.path.split("?", 1)[0]
		if path_only == "/health":
			self._json(200, '{"ok":true}')
			return
		if path_only == "/external/v1/meetings":
			self._json(200, '{"meetings":[{"id":"rec_exit_1","title":"Exit Harness","created_at":"2026-06-01"}]}')
			return
		if path_only == "/external/v1/recordings/rec_exit_1/transcript":
			self._json(200, '{"text":"Transcript"}')
			return
		self.send_response(404)
		self.end_headers()

	def do_POST(self) -> None:
		path_only = self.path.split("?", 1)[0]
		if path_only == "/notes":
			self._json(201, '{"note":{"id":"note_exit_1"}}')
			return
		self.send_response(404)
		self.end_headers()


class Server:
	def __init__(self, port: int, handler_cls: type[BaseHTTPRequestHandler]):
		self._server = ThreadingHTTPServer(("127.0.0.1", port), handler_cls)
		self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

	def start(self) -> None:
		self._thread.start()

	def stop(self) -> None:
		self._server.shutdown()
		self._server.server_close()
		self._thread.join(timeout=2.0)


def run_totalrecall(kujo_bin: str, config_path: Path, extra_args: list[str] | None = None) -> subprocess.CompletedProcess[str]:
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
	if extra_args:
		cmd.extend(extra_args)
	return subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)


def write_config(path: Path, lines: list[str]) -> None:
	path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def assert_exit_code(actual: int, expected: int, label: str, stdout: str, stderr: str) -> None:
	if actual != expected:
		raise AssertionError(f"{label}: expected exit {expected}, got {actual}.\nSTDOUT:\n{stdout}\nSTDERR:\n{stderr}")


def main() -> int:
	kujo_bin = os.environ.get("KUJO_BIN", str(DEFAULT_KUJO_BIN))
	if not Path(kujo_bin).exists():
		print(f"[FAIL] Kujo runtime not found: {kujo_bin}")
		return 1

	with tempfile.TemporaryDirectory(prefix="totalrecall-exit-codes-") as tmp:
		tmp_path = Path(tmp)

		# Config failure -> 2
		config_fail = tmp_path / "config_missing_key.local"
		write_config(config_fail, ["STRATA_API_BASE_URL=http://127.0.0.1:3999"])
		result = run_totalrecall(kujo_bin, config_fail, ["--dry-run"])
		assert_exit_code(result.returncode, 2, "config failure", result.stdout, result.stderr)

		# Network failure (Strata health unreachable) -> 3
		config_network = tmp_path / "config_network.local"
		write_config(
			config_network,
			[
				"FATHOM_API_KEY=test-key",
				"STRATA_API_BASE_URL=http://127.0.0.1:9",
				f"TOTALRECALL_STATE_PATH={tmp_path / 'network_state.json'}",
			],
		)
		result = run_totalrecall(kujo_bin, config_network)
		assert_exit_code(result.returncode, 3, "network failure", result.stdout, result.stderr)

		# Parse failure (invalid Fathom JSON) -> 4
		parse_port = find_free_port()
		parse_server = Server(parse_port, _ParseFailureHandler)
		parse_server.start()
		try:
			config_parse = tmp_path / "config_parse.local"
			write_config(
				config_parse,
				[
					"FATHOM_API_KEY=test-key",
					f"FATHOM_API_BASE=http://127.0.0.1:{parse_port}/external/v1",
					"STRATA_API_BASE_URL=http://127.0.0.1:3999",
					f"TOTALRECALL_STATE_PATH={tmp_path / 'parse_state.json'}",
				],
			)
			result = run_totalrecall(kujo_bin, config_parse, ["--dry-run"])
		finally:
			parse_server.stop()
		assert_exit_code(result.returncode, 4, "parse failure", result.stdout, result.stderr)

		# Write failure (state path is a directory) -> 5
		write_port = find_free_port()
		write_server = Server(write_port, _WriteFailureHandler)
		write_server.start()
		try:
			state_dir = tmp_path / "state_dir"
			state_dir.mkdir(parents=True, exist_ok=True)
			config_write = tmp_path / "config_write.local"
			write_config(
				config_write,
				[
					"FATHOM_API_KEY=test-key",
					f"FATHOM_API_BASE=http://127.0.0.1:{write_port}/external/v1",
					f"STRATA_API_BASE_URL=http://127.0.0.1:{write_port}",
					f"TOTALRECALL_STATE_PATH={state_dir}",
				],
			)
			result = run_totalrecall(kujo_bin, config_write)
		finally:
			write_server.stop()
		assert_exit_code(result.returncode, 5, "write failure", result.stdout, result.stderr)

		print("[PASS] exit code class scenarios")
		return 0


if __name__ == "__main__":
	raise SystemExit(main())
