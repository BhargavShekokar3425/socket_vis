"""
===============================================================================
  TCP Chat Server using Multithreading
===============================================================================
  This server uses Python's threading module to handle multiple clients
  concurrently. Each client gets its own dedicated thread.

  How multithreading works here:
    1. The main thread runs an accept() loop, waiting for new connections.
    2. For each new client, a new thread is spawned.
    3. Each client thread runs a recv() loop, blocking on its own socket.
    4. When a message arrives, the thread broadcasts it to all other clients.
    5. When a client disconnects, the thread cleans up and exits.

  Advantages:
    - Simple, intuitive code — each client has isolated logic.
    - Blocking recv() is fine because each thread has its own stack.

  Disadvantages:
    - Thread creation overhead for each client.
    - Shared state (client list) requires locking (mutex).
    - Python's GIL limits true parallelism for CPU-bound work
      (but I/O-bound work like networking works well with threads).

  Usage:
    python threaded_server.py [--host HOST] [--port PORT]
===============================================================================
"""

import socket
import threading
import sys
import argparse
import time


# ─── Event callback hook (used by the visualizer) ───────────────────────────
_event_callback = None
_stop_flag = False
_server_socket = None


def set_event_callback(cb):
    """Register an external callback to receive server events (for visualizer)."""
    global _event_callback
    _event_callback = cb


def stop_server():
    """Gracefully stop the threaded server."""
    global _stop_flag, _server_socket
    _stop_flag = True
    if _server_socket:
        try:
            _server_socket.close()
        except OSError:
            pass
    # Close all client connections to unblock recv() in threads
    with clients_lock:
        for client_sock, (addr, _) in list(clients.items()):
            try:
                client_sock.close()
            except OSError:
                pass


def _emit(event: dict):
    """Emit an event to the visualizer callback if one is registered."""
    event["timestamp"] = time.time()
    event["server_type"] = "threaded"
    if _event_callback:
        _event_callback(event)
    print(f"[EVENT] {event}")


# ─── Shared state with thread-safe locking ───────────────────────────────────
# A Lock (mutex) prevents race conditions when multiple threads
# modify the clients dictionary simultaneously.
#
# Without a lock:
#   Thread 1 reads clients → Thread 2 deletes a client → Thread 1
#   tries to send to the deleted client → CRASH
#
# With a lock:
#   Only one thread can modify/read the dict at a time.
clients_lock = threading.Lock()
clients = {}  # socket_obj -> (address, thread_obj)


def broadcast(sender_sock, message):
    """
    Broadcast a message to all connected clients except the sender.

    Thread safety:
      We acquire the lock before iterating over the clients dict.
      This prevents another thread from modifying the dict while
      we're reading it (which would cause RuntimeError: dict changed
      size during iteration).

    Args:
        sender_sock: Socket of the client who sent the message.
        message:     Raw bytes to broadcast.
    """
    with clients_lock:
        for client_sock, (client_addr, _) in list(clients.items()):
            if client_sock != sender_sock:
                try:
                    client_sock.sendall(message)
                    _emit({
                        "type": "send",
                        "to_fd": client_sock.fileno(),
                        "to_addr": f"{client_addr[0]}:{client_addr[1]}",
                        "bytes": len(message),
                        "thread": threading.current_thread().name,
                    })
                except (BrokenPipeError, ConnectionResetError, OSError):
                    _emit({
                        "type": "send_error",
                        "addr": f"{client_addr[0]}:{client_addr[1]}",
                        "thread": threading.current_thread().name,
                    })


def handle_client(client_sock, client_addr):
    """
    Handle a single client connection in a dedicated thread.

    This function runs in its own thread. It:
      1. Sends a welcome message.
      2. Loops calling recv() — blocking until data arrives.
      3. Broadcasts received messages to all other clients.
      4. Cleans up when the client disconnects.

    Args:
        client_sock: The socket connected to this client.
        client_addr: Tuple of (ip, port) for this client.
    """
    thread_name = threading.current_thread().name
    addr_str = f"{client_addr[0]}:{client_addr[1]}"

    _emit({
        "type": "thread_start",
        "thread": thread_name,
        "fd": client_sock.fileno(),
        "addr": addr_str,
    })

    try:
        # Send welcome message
        welcome = f"[SERVER] Welcome! You are {addr_str}\n"
        client_sock.sendall(welcome.encode())

        # Notify others about the new connection
        join_msg = f"[SERVER] {addr_str} joined the chat\n"
        broadcast(client_sock, join_msg.encode())

        # ── Client message loop ──────────────────────────────────────────
        while not _stop_flag:
            # recv() blocks this thread until data arrives from this client.
            # This is okay because each client has its own thread —
            # blocking here doesn't affect other clients.
            #
            # Internally:
            #   1. The thread is put to sleep by the kernel.
            #   2. When TCP data arrives for this socket, the kernel wakes
            #      the thread and copies data from the socket buffer.
            #   3. recv() returns the data to user space.
            try:
                data = client_sock.recv(4096)
            except (ConnectionResetError, OSError):
                data = b""

            if not data:
                # Empty data = client disconnected (TCP FIN received)
                break

            msg_text = data.decode(errors="replace").strip()
            print(f"[MSG] [{thread_name}] {addr_str}: {msg_text}")

            _emit({
                "type": "recv",
                "fd": client_sock.fileno(),
                "addr": addr_str,
                "bytes": len(data),
                "message": msg_text,
                "thread": thread_name,
            })

            # Broadcast to all other clients
            broadcast_msg = f"[{addr_str}] {msg_text}\n"
            broadcast(client_sock, broadcast_msg.encode())

            _emit({
                "type": "broadcast",
                "from_addr": addr_str,
                "to_count": len(clients) - 1,
                "thread": thread_name,
            })

    except Exception as e:
        print(f"[!] [{thread_name}] Error with {addr_str}: {e}")
        _emit({
            "type": "error",
            "addr": addr_str,
            "error": str(e),
            "thread": thread_name,
        })

    finally:
        # ── Cleanup ──────────────────────────────────────────────────────
        # Remove from the shared client dictionary (thread-safe)
        with clients_lock:
            if client_sock in clients:
                del clients[client_sock]

        print(f"[-] [{thread_name}] Client disconnected: {addr_str}")
        _emit({
            "type": "disconnect",
            "addr": addr_str,
            "total_clients": len(clients),
            "thread": thread_name,
        })

        # Close the socket — releases the file descriptor back to the OS
        client_sock.close()

        # Notify remaining clients
        leave_msg = f"[SERVER] {addr_str} left the chat\n"
        broadcast(None, leave_msg.encode())

        _emit({
            "type": "thread_exit",
            "thread": thread_name,
            "addr": addr_str,
        })


def run_server(host="0.0.0.0", port=5002):
    """
    Main server function — accepts connections and spawns threads.

    The main thread's only job is:
      1. Set up the listening socket.
      2. Loop: accept() → create thread → go back to accept().

    Each client thread handles its own communication independently.
    """

    # ── Create and configure the listening socket ────────────────────────────
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_socket.bind((host, port))
    server_socket.listen(5)

    print(f"[THREADED SERVER] Listening on {host}:{port}")
    _emit({
        "type": "server_start",
        "host": host,
        "port": port,
        "fd": server_socket.fileno(),
    })

    thread_counter = 0

    try:
        while not _stop_flag:
            # accept() blocks the main thread until a new client connects.
            #
            # Under the hood:
            #   - The kernel's TCP stack completes the 3-way handshake.
            #   - The established connection is placed in the backlog queue.
            #   - accept() dequeues it and returns a new socket + address.
            client_sock, client_addr = server_socket.accept()
            thread_counter += 1
            addr_str = f"{client_addr[0]}:{client_addr[1]}"

            print(f"[+] Client connected: {addr_str} (fd={client_sock.fileno()})")
            _emit({
                "type": "accept",
                "fd": client_sock.fileno(),
                "addr": addr_str,
                "total_clients": len(clients) + 1,
            })

            # Create a new thread for this client.
            # daemon=True means the thread will be killed when the main
            # thread exits (useful for clean shutdown on Ctrl+C).
            thread_name = f"ClientThread-{thread_counter}"
            client_thread = threading.Thread(
                target=handle_client,
                args=(client_sock, client_addr),
                name=thread_name,
                daemon=True,
            )

            # Register the client in the shared dictionary (thread-safe)
            with clients_lock:
                clients[client_sock] = (client_addr, client_thread)

            # Start the thread — it will run handle_client() independently
            client_thread.start()

            _emit({
                "type": "thread_create",
                "thread": thread_name,
                "fd": client_sock.fileno(),
                "addr": addr_str,
                "active_threads": threading.active_count(),
            })

    except (KeyboardInterrupt, OSError):
        if not _stop_flag:
            print("\n[THREADED SERVER] Shutting down...")
        _emit({"type": "server_stop"})
    finally:
        _server_socket = None
        # Close all client connections
        with clients_lock:
            for client_sock, (addr, _) in clients.items():
                client_sock.close()
            clients.clear()
        server_socket.close()
        print("[THREADED SERVER] Server closed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="TCP Chat Server using Multithreading")
    parser.add_argument("--host", default="0.0.0.0",
                        help="Host address to bind (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=5002,
                        help="Port number (default: 5002)")
    args = parser.parse_args()
    run_server(args.host, args.port)
