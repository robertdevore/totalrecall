#!/usr/bin/env python3
"""Bounded parallel transcript fetcher for Fathom imports."""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import random
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


RETRYABLE_STATUSES = {408, 425, 429}


def is_retryable_status(status: int) -> bool:
	return status in RETRYABLE_STATUSES or 500 <= status <= 599


def is_retryable_error(error_text: str) -> bool:
	text = error_text.lower()
	return (
		"timed out" in text
		or "timeout" in text
		or "connection refused" in text
		or "connection reset" in text
		or "temporarily unavailable" in text
		or "temporary failure" in text
		or "dns" in text
		or "tls handshake" in text
	)


def retry_backoff_ms(base_delay_ms: int, attempt_number: int) -> int:
	delay = max(base_delay_ms, 1)
	for _ in range(1, attempt_number):
		delay *= 2
	return min(delay, 2000)


class RateLimiter:
	def __init__(self, requests_per_second: int) -> None:
		self._interval = 0.0 if requests_per_second <= 0 else 1.0 / float(requests_per_second)
		self._lock = threading.Lock()
		self._next_allowed = time.monotonic()

	def wait(self) -> None:
		if self._interval <= 0:
			return
		with self._lock:
			now = time.monotonic()
			slot = self._next_allowed if self._next_allowed > now else now
			self._next_allowed = slot + self._interval
		delay = slot - now
		if delay > 0:
			time.sleep(delay)


def load_meetings(path: Path) -> list[dict]:
	data = json.loads(path.read_text(encoding="utf-8"))
	if not isinstance(data, list):
		raise ValueError("meetings file must contain a JSON array")
	return [item for item in data if isinstance(item, dict)]


def build_transcript_url(api_base_url: str, recording_id: str) -> str:
	base = api_base_url.rstrip("/")
	recording = urllib.parse.quote(recording_id, safe="")
	return f"{base}/recordings/{recording}/transcript"


def meeting_recording_id(meeting: dict) -> str:
	recording_id = str(meeting.get("recording_id", "")).strip()
	if recording_id:
		return recording_id
	return str(meeting.get("id", "")).strip()


def fetch_transcript_for_meeting(
	meeting: dict,
	api_base_url: str,
	api_key: str,
	max_attempts: int,
	base_delay_ms: int,
	jitter_ms: int,
	timeout_ms: int,
	rate_limiter: RateLimiter,
) -> tuple[str, bool, object | None]:
	recording_id = str(meeting.get("id", "")).strip()
	recording_id = meeting_recording_id(meeting)
	if not recording_id:
		return "", False, None
	if meeting.get("transcript") is not None:
		return recording_id, True, meeting.get("transcript")

	url = build_transcript_url(api_base_url, recording_id)
	headers = {
		"X-Api-Key": api_key,
		"Accept": "application/json",
		"Content-Type": "application/json",
	}

	for attempt in range(1, max_attempts + 1):
		rate_limiter.wait()
		request = urllib.request.Request(url, headers=headers, method="GET")
		try:
			with urllib.request.urlopen(request, timeout=timeout_ms / 1000.0) as response:
				body = response.read().decode("utf-8")
				if not body:
					return recording_id, False, None
				try:
					return recording_id, True, json.loads(body)
				except json.JSONDecodeError:
					return recording_id, False, None
		except urllib.error.HTTPError as exc:
			body = exc.read().decode("utf-8", errors="replace")
			if is_retryable_status(exc.code) and attempt < max_attempts:
				time.sleep((retry_backoff_ms(base_delay_ms, attempt) + random.randint(0, max(jitter_ms, 0))) / 1000.0)
				continue
			_ = body
			return recording_id, False, None
		except urllib.error.URLError as exc:
			error_text = str(exc.reason)
			if is_retryable_error(error_text) and attempt < max_attempts:
				time.sleep((retry_backoff_ms(base_delay_ms, attempt) + random.randint(0, max(jitter_ms, 0))) / 1000.0)
				continue
			return recording_id, False, None
		except TimeoutError:
			if attempt < max_attempts:
				time.sleep((retry_backoff_ms(base_delay_ms, attempt) + random.randint(0, max(jitter_ms, 0))) / 1000.0)
				continue
			return recording_id, False, None

	return recording_id, False, None


def main() -> int:
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument("--api-base-url", required=True)
	parser.add_argument("--api-key", required=True)
	parser.add_argument("--meetings-file", required=True)
	parser.add_argument("--workers", type=int, default=1)
	parser.add_argument("--max-attempts", type=int, default=3)
	parser.add_argument("--base-delay-ms", type=int, default=100)
	parser.add_argument("--jitter-ms", type=int, default=0)
	parser.add_argument("--timeout-ms", type=int, default=30000)
	parser.add_argument("--requests-per-second", type=int, default=0)
	args = parser.parse_args()

	meetings = load_meetings(Path(args.meetings_file))
	workers = max(1, int(args.workers))
	rate_limiter = RateLimiter(int(args.requests_per_second))

	transcripts: dict[str, object] = {}
	missing_ids: list[str] = []

	with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
		futures = [
			executor.submit(
				fetch_transcript_for_meeting,
				meeting,
				args.api_base_url,
				args.api_key,
				max(1, int(args.max_attempts)),
				max(1, int(args.base_delay_ms)),
				max(0, int(args.jitter_ms)),
				max(1, int(args.timeout_ms)),
				rate_limiter,
			)
			for meeting in meetings
		]
		for future in concurrent.futures.as_completed(futures):
			recording_id, ok, payload = future.result()
			if not recording_id:
				continue
			if ok:
				transcripts[recording_id] = payload
			else:
				missing_ids.append(recording_id)

	print(json.dumps({"ok": True, "transcripts": transcripts, "missing_ids": missing_ids}, sort_keys=True))
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
