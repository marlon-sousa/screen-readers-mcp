# Integration scenario: every byte written to a real named pipe is read, however the reads time out.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

from support.platforms import skip_module_unless_windows

# Must precede every import below; see tests/support/platforms.py.
skip_module_unless_windows("delivery over a REAL named pipe, which is a Win32 facility")

import random
import threading
import time
import uuid

from nvdaMcpBridge.adapters import named_pipe_transport
from nvdaMcpBridge.adapters.named_pipe_listener import NamedPipeListener
from nvdaMcpBridge.adapters.ports.transport import Transport

# Measured on Windows 11 26H2: a read cancelled on timeout dropped 37 of these 3000 lines.
LINES = 3000
POLL = 0.002


def test_no_line_is_lost_when_it_arrives_as_a_read_times_out() -> None:
	listener = NamedPipeListener(rf"\\.\pipe\nvdaMcpBridge-test-{uuid.uuid4()}", recv_timeout=POLL)
	listener.open()
	received = bytearray()
	sent = threading.Event()

	def serve() -> None:
		transport = listener.accept()
		try:
			while received.count(b"\n") < LINES:
				try:
					chunk = transport.recv()
				except TimeoutError:
					if sent.is_set() and time.monotonic() > sent_at[0] + 2.0:
						return
					continue
				if not chunk:
					return
				received.extend(chunk)
		finally:
			transport.close()

	sent_at = [0.0]
	server = threading.Thread(target=serve)
	server.start()
	client = named_pipe_transport.dial(listener.endpoint)
	try:
		for number in range(LINES):
			time.sleep(random.uniform(0, POLL * 2))
			client.sendall(f"{number}\n".encode())
		sent_at[0] = time.monotonic()
		sent.set()
		server.join(30)
	finally:
		client.close()
		listener.close()

	lines = received.decode().split("\n")[:-1]
	missing = sorted(set(range(LINES)) - {int(line) for line in lines})
	assert missing == [], f"{len(missing)} of {LINES} lines lost, first {missing[:10]}"


def test_close_stops_the_reader_thread() -> None:
	listener = NamedPipeListener(rf"\\.\pipe\nvdaMcpBridge-test-{uuid.uuid4()}")
	listener.open()
	accepted: list[Transport] = []
	server = threading.Thread(target=lambda: accepted.append(listener.accept()))
	server.start()
	client = named_pipe_transport.dial(listener.endpoint)
	server.join(5)
	try:
		before = _readers()
		accepted[0].close()
		# The client's reader may end too, on the EOF the close causes.
		assert _readers() < before
		assert accepted[0].recv() == b""
	finally:
		client.close()
		listener.close()


def _readers() -> int:
	return sum(thread.name == "nvdaMcpBridge-pipe-reader" for thread in threading.enumerate())
