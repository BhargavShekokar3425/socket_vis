#!/usr/bin/env python3
"""
===============================================================================
  Event Logger — Records and replays server events for visualization
===============================================================================
  This module provides a thread-safe event logging system that captures
  all server events (connections, messages, disconnections, system calls)
  and makes them available for the GUI visualizer.

  Features:
    - Thread-safe append/read via Lock
    - Timestamped events
    - Event filtering by type
    - Export to JSON
    - Callback registration for live updates
===============================================================================
"""

import time
import threading
import json
from collections import deque


class EventLogger:
    """
    Thread-safe event logger for server visualization.

    Records events emitted by the server implementations and provides
    them to the GUI for display and animation.
    """

    def __init__(self, max_events=10000):
        """
        Initialize the event logger.

        Args:
            max_events: Maximum events to keep in memory (older events
                        are discarded when this limit is reached).
        """
        self._events = deque(maxlen=max_events)
        self._lock = threading.Lock()
        self._callbacks = []  # List of functions to call on new events
        self._start_time = time.time()
        self._event_counter = 0

    def log(self, event: dict):
        """
        Log a new event.

        This is the callback function that gets registered with the servers
        via set_event_callback(). It is called from the server's thread(s).

        Args:
            event: Dictionary with event data. Must contain 'type' key.
                   Timestamp is added if not present.
        """
        with self._lock:
            self._event_counter += 1
            event["event_id"] = self._event_counter
            if "timestamp" not in event:
                event["timestamp"] = time.time()
            # Calculate relative time from server start
            event["relative_time"] = round(event["timestamp"] - self._start_time, 3)
            self._events.append(event)

        # Notify all registered callbacks (e.g., GUI update functions)
        for cb in self._callbacks:
            try:
                cb(event)
            except Exception as e:
                print(f"[EventLogger] Callback error: {e}")

    def register_callback(self, callback):
        """
        Register a callback function to be called on every new event.

        The callback receives the event dict as its only argument.
        Used by the GUI to update displays in real time.

        Args:
            callback: Function that takes a single dict argument.
        """
        self._callbacks.append(callback)

    def unregister_callback(self, callback):
        """Remove a previously registered callback."""
        if callback in self._callbacks:
            self._callbacks.remove(callback)

    def get_all_events(self):
        """Return a list of all logged events (thread-safe copy)."""
        with self._lock:
            return list(self._events)

    def get_events_by_type(self, event_type: str):
        """Return events filtered by type."""
        with self._lock:
            return [e for e in self._events if e.get("type") == event_type]

    def get_events_since(self, event_id: int):
        """Return all events with event_id greater than the given id."""
        with self._lock:
            return [e for e in self._events if e.get("event_id", 0) > event_id]

    def get_latest(self, n=10):
        """Return the n most recent events."""
        with self._lock:
            events = list(self._events)
            return events[-n:] if len(events) >= n else events

    def get_timeline(self):
        """
        Return a formatted timeline of events.

        Returns a list of strings like:
          "t0.000 : server started"
          "t1.234 : client 192.168.1.10 connected"
        """
        timeline = []
        with self._lock:
            for event in self._events:
                t = event.get("relative_time", 0)
                etype = event.get("type", "unknown")
                addr = event.get("addr", "")
                msg = event.get("message", "")

                if etype == "server_start":
                    desc = f"server started on port {event.get('port', '?')}"
                elif etype == "accept":
                    desc = f"client {addr} connected"
                elif etype == "recv":
                    desc = f"client {addr} sent: {msg[:50]}"
                elif etype == "broadcast":
                    desc = f"broadcast from {event.get('from_addr', '?')} to {event.get('to_count', 0)} clients"
                elif etype == "disconnect":
                    desc = f"client {addr} disconnected"
                elif etype == "server_stop":
                    desc = "server stopped"
                elif etype == "poll_wait":
                    desc = f"poll() waiting on {len(event.get('monitored_fds', []))} fds"
                elif etype == "poll_return":
                    desc = f"poll() returned {event.get('ready_count', 0)} ready fds"
                elif etype == "select_wait":
                    desc = f"select() waiting on {len(event.get('readfds', []))} readfds"
                elif etype == "select_return":
                    desc = f"select() returned {event.get('readable_count', 0)} readable"
                elif etype == "thread_start":
                    desc = f"thread {event.get('thread', '?')} started for {addr}"
                elif etype == "thread_exit":
                    desc = f"thread {event.get('thread', '?')} exited"
                elif etype == "thread_create":
                    desc = f"thread {event.get('thread', '?')} created for {addr}"
                elif etype == "send":
                    desc = f"sent {event.get('bytes', 0)} bytes to {event.get('to_addr', '?')}"
                else:
                    desc = f"{etype} {addr} {msg}".strip()

                timeline.append(f"t{t:.3f} : {desc}")

        return timeline

    def get_stats(self):
        """
        Return aggregate statistics about logged events.

        Returns:
            Dict with counts of different event types and summary stats.
        """
        with self._lock:
            events = list(self._events)

        stats = {
            "total_events": len(events),
            "connections": sum(1 for e in events if e.get("type") == "accept"),
            "disconnections": sum(1 for e in events if e.get("type") == "disconnect"),
            "messages_received": sum(1 for e in events if e.get("type") == "recv"),
            "broadcasts": sum(1 for e in events if e.get("type") == "broadcast"),
            "bytes_received": sum(e.get("bytes", 0) for e in events if e.get("type") == "recv"),
            "bytes_sent": sum(e.get("bytes", 0) for e in events if e.get("type") == "send"),
            "errors": sum(1 for e in events if e.get("type") in ("error", "send_error")),
        }
        return stats

    def export_json(self, filepath="events.json"):
        """Export all events to a JSON file."""
        with self._lock:
            events = list(self._events)
        with open(filepath, "w") as f:
            json.dump(events, f, indent=2, default=str)
        print(f"[EventLogger] Exported {len(events)} events to {filepath}")

    def clear(self):
        """Clear all logged events."""
        with self._lock:
            self._events.clear()
            self._event_counter = 0
            self._start_time = time.time()

    def reset_start_time(self):
        """Reset the start time for relative timestamps."""
        self._start_time = time.time()
