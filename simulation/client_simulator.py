#!/usr/bin/env python3
"""
===============================================================================
  Client Simulator — Automated virtual clients for demo & testing
===============================================================================
  Spawns virtual TCP clients that connect to the running server, exchange
  messages automatically, and disconnect — perfect for demonstrating the
  visualizer without needing manual client connections.

  Features:
    - Configurable number of clients
    - Randomized message content and timing
    - Graceful shutdown via stop()
    - Thread-safe design
===============================================================================
"""

import socket
import threading
import time
import random


# ─── Demo messages for realistic simulation ──────────────────────────────────
DEMO_MESSAGES = [
    "Hello everyone!",
    "How is the network lab going?",
    "TCP is reliable and ordered",
    "Check out the poll() vs select() differences",
    "Threads make code simpler but need locks",
    "The three-way handshake: SYN → SYN-ACK → ACK",
    "Each socket has a kernel send/recv buffer",
    "FD_SETSIZE limits select() to 1024 descriptors",
    "poll() doesn't modify its input — unlike select()",
    "The GIL limits CPU parallelism but not I/O",
    "SO_REUSEADDR prevents 'Address already in use'",
    "accept() dequeues from the backlog queue",
    "recv() copies from kernel buffer to user space",
    "sendall() retries until all bytes are sent",
    "Broadcast = send to all clients except sender",
    "This is a demo message from the simulator!",
    "Observing socket states in real-time",
    "Watch the topology update as I send this",
    "Network programming is fascinating!",
    "The visualizer shows events as they happen",
]


class ClientSimulator:
    """
    Automated client simulator for demo mode.

    Creates virtual TCP clients that connect, send messages,
    and optionally disconnect — driving the visualizer with
    realistic network activity.
    """

    def __init__(self):
        self._threads = []
        self._clients = []  # (socket, thread) pairs
        self._stop_flag = False
        self._lock = threading.Lock()

    def start_demo(self, n_clients=4, host="127.0.0.1", port=5000,
                   msg_interval=(1.0, 3.0), duration=0):
        """
        Launch a demo with n virtual clients.

        Args:
            n_clients:    Number of simulated clients to spawn.
            host:         Server host to connect to.
            port:         Server port.
            msg_interval: (min, max) seconds between messages per client.
            duration:     Auto-stop after this many seconds (0 = run until stop()).
        """
        self._stop_flag = False

        for i in range(n_clients):
            t = threading.Thread(
                target=self._client_worker,
                args=(i + 1, host, port, msg_interval),
                daemon=True,
                name=f"SimClient-{i+1}",
            )
            self._threads.append(t)
            t.start()
            # Stagger connections for visual effect
            time.sleep(0.4)

        if duration > 0:
            threading.Thread(target=self._auto_stop, args=(duration,),
                             daemon=True).start()

    def _client_worker(self, client_id, host, port, msg_interval):
        """Worker thread for a single simulated client."""
        sock = None
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)
            sock.connect((host, port))

            with self._lock:
                self._clients.append(sock)

            # Read welcome message
            try:
                sock.recv(4096)
            except socket.timeout:
                pass

            # Drain any join notifications
            time.sleep(0.3)
            sock.setblocking(False)
            try:
                while True:
                    sock.recv(4096)
            except (BlockingIOError, OSError):
                pass
            sock.setblocking(True)
            sock.settimeout(5)

            # Send messages at random intervals
            msg_count = 0
            while not self._stop_flag:
                delay = random.uniform(*msg_interval)
                # Sleep in small intervals so we can check _stop_flag
                elapsed = 0
                while elapsed < delay and not self._stop_flag:
                    time.sleep(0.1)
                    elapsed += 0.1

                if self._stop_flag:
                    break

                msg = random.choice(DEMO_MESSAGES)
                try:
                    sock.sendall(f"[Client-{client_id}] {msg}".encode())
                    msg_count += 1
                except (BrokenPipeError, ConnectionResetError, OSError):
                    break

                # Read any incoming broadcasts (non-blocking drain)
                try:
                    sock.setblocking(False)
                    while True:
                        sock.recv(4096)
                except (BlockingIOError, OSError):
                    pass
                sock.setblocking(True)
                sock.settimeout(5)

        except (ConnectionRefusedError, OSError) as e:
            print(f"[SimClient-{client_id}] Connection failed: {e}")
        finally:
            if sock:
                try:
                    sock.close()
                except OSError:
                    pass
                with self._lock:
                    if sock in self._clients:
                        self._clients.remove(sock)

    def _auto_stop(self, duration):
        """Auto-stop after duration seconds."""
        time.sleep(duration)
        self.stop()

    def stop(self):
        """Stop all simulated clients gracefully."""
        self._stop_flag = True

        with self._lock:
            for sock in self._clients:
                try:
                    sock.close()
                except OSError:
                    pass
            self._clients.clear()

        # Wait for threads to finish
        for t in self._threads:
            t.join(timeout=2)
        self._threads.clear()

    @property
    def is_running(self):
        """Check if simulation is active."""
        return not self._stop_flag and len(self._threads) > 0

    @property
    def client_count(self):
        """Number of currently connected simulated clients."""
        with self._lock:
            return len(self._clients)
