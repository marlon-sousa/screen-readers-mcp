# nvdaMcpBridge adapters -- NamedPipeTransport: the Transport leaf over a
# Windows named pipe.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: leaf adapter implementing Transport over one connected named-pipe handle, plus the shared Win32
#       declarations.
# BUILT BY: named_pipe_listener.py for server instances, and dial() for clients.
# USED BY: adapters/json_lines_channel.py, through the Transport seam.
# A handle opened with FILE_FLAG_OVERLAPPED must use an OVERLAPPED structure for every ReadFile and WriteFile.

from __future__ import annotations

import ctypes
import ctypes.wintypes as wintypes
import queue
import threading
import time
from typing import Final

from .ports.transport import LOCAL_PEER, Transport

DEFAULT_POLL_TIMEOUT: Final = 0.05

DEFAULT_DIAL_TIMEOUT: Final = 5.0

_READER_JOIN_TIMEOUT: Final = 2.0

BUFFER_SIZE: Final = 4096

# A mismatched argtypes or restype below is a silent memory-safety bug, not a Python exception.

KERNEL32 = ctypes.WinDLL("kernel32", use_last_error=True)
ADVAPI32 = ctypes.WinDLL("advapi32", use_last_error=True)

#: ctypes unwraps a HANDLE return value to an int, so compare against this value, not -1.
INVALID_HANDLE_VALUE: Final[int] = ctypes.c_void_p(-1).value or 0

ERROR_IO_PENDING: Final = 997
ERROR_PIPE_CONNECTED: Final = 535
ERROR_PIPE_BUSY: Final = 231
ERROR_BROKEN_PIPE: Final = 109
ERROR_PIPE_NOT_CONNECTED: Final = 233
ERROR_NO_DATA: Final = 232
ERROR_OPERATION_ABORTED: Final = 995
ERROR_FILE_NOT_FOUND: Final = 2

WAIT_OBJECT_0: Final = 0
WAIT_TIMEOUT: Final = 258
INFINITE: Final = 0xFFFFFFFF

PIPE_ACCESS_DUPLEX: Final = 0x00000003
FILE_FLAG_OVERLAPPED: Final = 0x40000000
PIPE_TYPE_BYTE: Final = 0x00000000
PIPE_READMODE_BYTE: Final = 0x00000000
PIPE_REJECT_REMOTE_CLIENTS: Final = 0x00000008
PIPE_UNLIMITED_INSTANCES: Final = 255
GENERIC_READ: Final = 0x80000000
GENERIC_WRITE: Final = 0x40000000
OPEN_EXISTING: Final = 3

#: The errors that mean the peer is gone, read as EOF.
_EOF_ERRORS: Final = frozenset(
	{ERROR_BROKEN_PIPE, ERROR_PIPE_NOT_CONNECTED, ERROR_NO_DATA, ERROR_OPERATION_ABORTED}
)


class OVERLAPPED(ctypes.Structure):
	_fields_ = (
		("Internal", ctypes.c_void_p),
		("InternalHigh", ctypes.c_void_p),
		("Offset", wintypes.DWORD),
		("OffsetHigh", wintypes.DWORD),
		("hEvent", wintypes.HANDLE),
	)


class SECURITY_ATTRIBUTES(ctypes.Structure):
	_fields_ = (
		("nLength", wintypes.DWORD),
		("lpSecurityDescriptor", ctypes.c_void_p),
		("bInheritHandle", wintypes.BOOL),
	)


KERNEL32.CreateNamedPipeW.argtypes = [
	wintypes.LPCWSTR,
	wintypes.DWORD,
	wintypes.DWORD,
	wintypes.DWORD,
	wintypes.DWORD,
	wintypes.DWORD,
	wintypes.DWORD,
	ctypes.c_void_p,
]
KERNEL32.CreateNamedPipeW.restype = wintypes.HANDLE

KERNEL32.CreateFileW.argtypes = [
	wintypes.LPCWSTR,
	wintypes.DWORD,
	wintypes.DWORD,
	ctypes.c_void_p,
	wintypes.DWORD,
	wintypes.DWORD,
	wintypes.HANDLE,
]
KERNEL32.CreateFileW.restype = wintypes.HANDLE

KERNEL32.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
KERNEL32.CreateEventW.restype = wintypes.HANDLE

KERNEL32.SetEvent.argtypes = [wintypes.HANDLE]
KERNEL32.SetEvent.restype = wintypes.BOOL

KERNEL32.ConnectNamedPipe.argtypes = [wintypes.HANDLE, ctypes.POINTER(OVERLAPPED)]
KERNEL32.ConnectNamedPipe.restype = wintypes.BOOL

KERNEL32.DisconnectNamedPipe.argtypes = [wintypes.HANDLE]
KERNEL32.DisconnectNamedPipe.restype = wintypes.BOOL

KERNEL32.WaitNamedPipeW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD]
KERNEL32.WaitNamedPipeW.restype = wintypes.BOOL

KERNEL32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
KERNEL32.WaitForSingleObject.restype = wintypes.DWORD

KERNEL32.WaitForMultipleObjects.argtypes = [
	wintypes.DWORD,
	ctypes.POINTER(wintypes.HANDLE),
	wintypes.BOOL,
	wintypes.DWORD,
]
KERNEL32.WaitForMultipleObjects.restype = wintypes.DWORD

KERNEL32.GetOverlappedResult.argtypes = [
	wintypes.HANDLE,
	ctypes.POINTER(OVERLAPPED),
	ctypes.POINTER(wintypes.DWORD),
	wintypes.BOOL,
]
KERNEL32.GetOverlappedResult.restype = wintypes.BOOL

KERNEL32.ReadFile.argtypes = [
	wintypes.HANDLE,
	ctypes.c_void_p,
	wintypes.DWORD,
	ctypes.c_void_p,
	ctypes.POINTER(OVERLAPPED),
]
KERNEL32.ReadFile.restype = wintypes.BOOL

KERNEL32.WriteFile.argtypes = [
	wintypes.HANDLE,
	ctypes.c_void_p,
	wintypes.DWORD,
	ctypes.c_void_p,
	ctypes.POINTER(OVERLAPPED),
]
KERNEL32.WriteFile.restype = wintypes.BOOL

KERNEL32.CancelIoEx.argtypes = [wintypes.HANDLE, ctypes.POINTER(OVERLAPPED)]
KERNEL32.CancelIoEx.restype = wintypes.BOOL

KERNEL32.CloseHandle.argtypes = [wintypes.HANDLE]
KERNEL32.CloseHandle.restype = wintypes.BOOL

ADVAPI32.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [
	wintypes.LPCWSTR,
	wintypes.DWORD,
	ctypes.POINTER(ctypes.c_void_p),
	ctypes.c_void_p,
]
ADVAPI32.ConvertStringSecurityDescriptorToSecurityDescriptorW.restype = wintypes.BOOL

KERNEL32.LocalFree.argtypes = [ctypes.c_void_p]
KERNEL32.LocalFree.restype = ctypes.c_void_p


def create_event() -> int:
	handle = KERNEL32.CreateEventW(None, True, False, None)
	if not handle:
		raise ctypes.WinError(ctypes.get_last_error())
	return handle


def owner_only_security_attributes() -> SECURITY_ATTRIBUTES:
	"""The DACL grants access to the object's owner only (SDDL ``OW``); every other account is denied."""
	descriptor = ctypes.c_void_p()
	ok = ADVAPI32.ConvertStringSecurityDescriptorToSecurityDescriptorW(
		"D:(A;;GA;;;OW)", 1, ctypes.byref(descriptor), None
	)
	if not ok:
		raise ctypes.WinError(ctypes.get_last_error())
	attributes = SECURITY_ATTRIBUTES()
	attributes.nLength = ctypes.sizeof(SECURITY_ATTRIBUTES)
	attributes.lpSecurityDescriptor = descriptor
	attributes.bInheritHandle = False
	return attributes


def free_security_descriptor(attributes: SECURITY_ATTRIBUTES) -> None:
	if attributes.lpSecurityDescriptor:
		KERNEL32.LocalFree(attributes.lpSecurityDescriptor)
		attributes.lpSecurityDescriptor = None


class NamedPipeTransport(Transport):
	"""One reader thread keeps a single read pending and queues what it delivers; ``recv`` reads the queue."""

	def __init__(self, handle: int, *, poll_timeout: float = DEFAULT_POLL_TIMEOUT) -> None:
		self._handle = handle
		self._poll_timeout = poll_timeout
		self._closed = False
		self._ended = False
		self._chunks: queue.Queue[bytes | OSError] = queue.Queue()
		self._stop = create_event()
		self._reader = threading.Thread(
			target=self._read_until_end, name="nvdaMcpBridge-pipe-reader", daemon=True
		)
		self._reader.start()

	@property
	def peer(self) -> str:
		return LOCAL_PEER

	def recv(self) -> bytes:
		"""``b""`` at EOF; TimeoutError when nothing arrived within the poll timeout."""
		if self._closed or self._ended:
			return b""
		try:
			chunk = self._chunks.get(timeout=self._poll_timeout)
		except queue.Empty:
			raise TimeoutError from None
		if isinstance(chunk, OSError):
			self._ended = True
			raise chunk
		if not chunk:
			self._ended = True
		return chunk

	def _read_until_end(self) -> None:
		"""Queues each chunk, then ``b""`` or the error that ended the pipe; returns when close() signals."""
		buf = ctypes.create_string_buffer(BUFFER_SIZE)
		event = create_event()
		waited = (wintypes.HANDLE * 2)(event, self._stop)
		try:
			while True:
				overlapped = OVERLAPPED()
				overlapped.hEvent = event
				ok = KERNEL32.ReadFile(self._handle, buf, BUFFER_SIZE, None, ctypes.byref(overlapped))
				if not ok:
					err = ctypes.get_last_error()
					if err in _EOF_ERRORS:
						self._chunks.put(b"")
						return
					if err != ERROR_IO_PENDING:
						self._chunks.put(ctypes.WinError(err))
						return
					if KERNEL32.WaitForMultipleObjects(2, waited, False, INFINITE) != WAIT_OBJECT_0:
						# Closing: the pending read is cancelled and drained, and nothing more is wanted.
						KERNEL32.CancelIoEx(self._handle, ctypes.byref(overlapped))
						transferred = wintypes.DWORD()
						KERNEL32.GetOverlappedResult(
							self._handle, ctypes.byref(overlapped), ctypes.byref(transferred), True
						)
						return
				transferred = wintypes.DWORD()
				if not KERNEL32.GetOverlappedResult(
					self._handle, ctypes.byref(overlapped), ctypes.byref(transferred), True
				):
					err = ctypes.get_last_error()
					self._chunks.put(b"" if err in _EOF_ERRORS else ctypes.WinError(err))
					return
				if transferred.value:
					self._chunks.put(buf.raw[: transferred.value])
		finally:
			KERNEL32.CloseHandle(event)

	def sendall(self, data: bytes) -> None:
		sent = 0
		while sent < len(data):
			chunk = data[sent:]
			buf = ctypes.create_string_buffer(chunk, len(chunk))
			overlapped = OVERLAPPED()
			event = create_event()
			overlapped.hEvent = event
			try:
				ok = KERNEL32.WriteFile(self._handle, buf, len(chunk), None, ctypes.byref(overlapped))
				if not ok:
					err = ctypes.get_last_error()
					if err != ERROR_IO_PENDING:
						raise ctypes.WinError(err)
				transferred = wintypes.DWORD()
				ok2 = KERNEL32.GetOverlappedResult(
					self._handle, ctypes.byref(overlapped), ctypes.byref(transferred), True
				)
				if not ok2:
					raise ctypes.WinError(ctypes.get_last_error())
				sent += transferred.value
			finally:
				KERNEL32.CloseHandle(event)

	def close(self) -> None:
		if self._closed:
			return
		self._closed = True
		KERNEL32.SetEvent(self._stop)
		if self._reader is not threading.current_thread():
			self._reader.join(_READER_JOIN_TIMEOUT)
		KERNEL32.CancelIoEx(self._handle, None)
		# Fails harmlessly on a client handle.
		KERNEL32.DisconnectNamedPipe(self._handle)
		KERNEL32.CloseHandle(self._handle)
		# A reader still alive could yet wait on the stop event, so it is leaked rather than closed under it.
		if not self._reader.is_alive():
			KERNEL32.CloseHandle(self._stop)


def dial(pipe_name: str, *, timeout: float = DEFAULT_DIAL_TIMEOUT) -> NamedPipeTransport:
	deadline = time.monotonic() + timeout
	while True:
		handle = KERNEL32.CreateFileW(
			pipe_name,
			GENERIC_READ | GENERIC_WRITE,
			0,
			None,
			OPEN_EXISTING,
			FILE_FLAG_OVERLAPPED,
			None,
		)
		if handle != INVALID_HANDLE_VALUE:
			return NamedPipeTransport(handle)
		err = ctypes.get_last_error()
		if err not in (ERROR_PIPE_BUSY, ERROR_FILE_NOT_FOUND):
			raise ctypes.WinError(err)
		remaining = deadline - time.monotonic()
		if remaining <= 0:
			raise TimeoutError(f"no pipe instance of {pipe_name!r} became available within {timeout}s")
		if err == ERROR_PIPE_BUSY:
			KERNEL32.WaitNamedPipeW(pipe_name, int(min(remaining, 2.0) * 1000))
		else:
			# WaitNamedPipeW fails with ERROR_FILE_NOT_FOUND before the pipe exists, so back off and retry.
			time.sleep(min(remaining, 0.05))
