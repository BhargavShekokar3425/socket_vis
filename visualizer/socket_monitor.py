#!/usr/bin/env python3
"""
===============================================================================
  Socket Monitor — Tracks socket states and active file descriptors
===============================================================================
  Maintains a live table of all active sockets, their file descriptors,
  client addresses, connection status, and last event. This data is
  displayed in the GUI's Socket Activity Panel.

  The monitor is updated by events from the EventLogger.
===============================================================================
"""

import time
import threading
from enum import Enum


class SocketState(Enum):
    """Possible states for a tracked socket."""
    LISTENING = "LISTENING"
    CONNECTED = "CONNECTED"
    RECEIVING = "RECEIVING"
    SENDING = "SENDING"
    IDLE = "IDLE"
    CLOSED = "CLOSED"
    ERROR = "ERROR"


class SocketInfo:
    """Information about a single tracked socket."""

    def __init__(self, fd, addr, state=SocketState.CONNECTED):
        self.fd = fd                      # File descriptor number
        self.addr = addr                  # "ip:port" string
        self.state = state                # Current state
        self.last_event = "CONNECTED"     # Description of last event
        self.last_event_time = time.time()
        self.bytes_received = 0           # Total bytes received
        self.bytes_sent = 0               # Total bytes sent
        self.message_count = 0            # Messages received
        self.connect_time = time.time()   # When the socket was created
        self.thread_name = None           # For threaded server

    def to_dict(self):
        """Convert to dictionary for display."""
        return {
            "FD": self.fd,
            "Client IP": self.addr,
            "Status": self.state.value,
            "Last Event": self.last_event,
            "Bytes Recv": self.bytes_received,
            "Bytes Sent": self.bytes_sent,
            "Messages": self.message_count,
            "Thread": self.thread_name or "—",
            "Uptime": f"{time.time() - self.connect_time:.1f}s",
        }


class SocketMonitor:
    """
    Monitors and tracks state of all active sockets.

    Updated by processing events from the event logger.
    Provides data for the GUI's Active Socket Table.
    """

    def __init__(self):
        self._sockets = {}  # fd -> SocketInfo
        self._lock = threading.Lock()
        self._server_fd = None
        self._server_addr = None
        self._callbacks = []  # Notified on any change

    def register_callback(self, callback):
        """Register a callback to be notified on socket state changes."""
        self._callbacks.append(callback)

    def _notify(self):
        """Notify all registered callbacks that state has changed."""
        for cb in self._callbacks:
            try:
                cb()
            except Exception:
                pass

    def process_event(self, event: dict):
        """
        Process a server event and update socket tracking state.

        This is registered as a callback on the EventLogger.

        Args:
            event: Event dictionary from the server.
        """
        etype = event.get("type", "")

        with self._lock:
            if etype == "server_start":
                fd = event.get("fd", -1)
                host = event.get("host", "0.0.0.0")
                port = event.get("port", 0)
                self._server_fd = fd
                self._server_addr = f"{host}:{port}"
                info = SocketInfo(fd, self._server_addr, SocketState.LISTENING)
                info.last_event = "SERVER_START"
                self._sockets[fd] = info

            elif etype == "accept":
                fd = event.get("fd", -1)
                addr = event.get("addr", "unknown")
                info = SocketInfo(fd, addr, SocketState.CONNECTED)
                info.last_event = "CONNECTED"
                self._sockets[fd] = info

            elif etype == "recv":
                fd = event.get("fd", -1)
                if fd in self._sockets:
                    self._sockets[fd].state = SocketState.RECEIVING
                    self._sockets[fd].last_event = "MESSAGE"
                    self._sockets[fd].last_event_time = time.time()
                    self._sockets[fd].bytes_received += event.get("bytes", 0)
                    self._sockets[fd].message_count += 1

            elif etype == "send":
                to_fd = event.get("to_fd", -1)
                if to_fd in self._sockets:
                    self._sockets[to_fd].state = SocketState.SENDING
                    self._sockets[to_fd].last_event = "RECEIVING_BROADCAST"
                    self._sockets[to_fd].last_event_time = time.time()
                    self._sockets[to_fd].bytes_sent += event.get("bytes", 0)

            elif etype == "disconnect":
                fd = event.get("fd", -1)
                if fd in self._sockets:
                    self._sockets[fd].state = SocketState.CLOSED
                    self._sockets[fd].last_event = "DISCONNECTED"
                    self._sockets[fd].last_event_time = time.time()

            elif etype == "error":
                fd = event.get("fd", -1)
                if fd in self._sockets:
                    self._sockets[fd].state = SocketState.ERROR
                    self._sockets[fd].last_event = "ERROR"

            elif etype == "thread_start":
                fd = event.get("fd", -1)
                if fd in self._sockets:
                    self._sockets[fd].thread_name = event.get("thread", "")

            elif etype == "poll_wait" or etype == "select_wait":
                # Mark all connected sockets as IDLE during wait
                for fd, info in self._sockets.items():
                    if info.state in (SocketState.RECEIVING, SocketState.SENDING):
                        info.state = SocketState.IDLE
                        info.last_event = "IDLE"

            elif etype == "server_stop":
                for fd, info in self._sockets.items():
                    info.state = SocketState.CLOSED
                    info.last_event = "SERVER_STOP"

        self._notify()

    def get_active_sockets(self):
        """Return list of dictionaries for all active (non-closed) sockets."""
        with self._lock:
            return [
                info.to_dict()
                for info in self._sockets.values()
                if info.state != SocketState.CLOSED
            ]

    def get_all_sockets(self):
        """Return list of dictionaries for ALL tracked sockets."""
        with self._lock:
            return [info.to_dict() for info in self._sockets.values()]

    def get_socket_info(self, fd):
        """Return SocketInfo for a specific fd, or None."""
        with self._lock:
            info = self._sockets.get(fd)
            return info.to_dict() if info else None

    def get_connected_clients(self):
        """Return list of (fd, addr) tuples for connected clients."""
        with self._lock:
            return [
                (info.fd, info.addr)
                for info in self._sockets.values()
                if info.state not in (SocketState.CLOSED, SocketState.LISTENING)
            ]

    def get_client_count(self):
        """Return number of currently connected clients."""
        with self._lock:
            return sum(
                1 for info in self._sockets.values()
                if info.state not in (SocketState.CLOSED, SocketState.LISTENING)
            )

    def clear(self):
        """Clear all tracked sockets."""
        with self._lock:
            self._sockets.clear()
        self._notify()
