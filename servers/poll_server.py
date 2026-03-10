"""
===============================================================================
  TCP Chat Server using poll() — I/O Multiplexing
===============================================================================
  This server uses the poll() system call to handle multiple clients
  concurrently WITHOUT threads or processes. poll() monitors a set of file
  descriptors and returns when one or more are ready for I/O.

  How poll() works:
    1. Register the listening socket with poll().
    2. Call poll() — it blocks until at least one socket has activity.
    3. If the listening socket is ready → accept() a new client.
    4. If a client socket is ready → recv() data, then broadcast to others.
    5. If a client disconnects → remove from poll set and close socket.

  Advantages over select():
    - No FD_SETSIZE limit (select is typically limited to 1024).
    - More efficient for large numbers of connections.
    - Does not modify the input set — no need to rebuild every iteration.

  Usage:
    python poll_server.py [--host HOST] [--port PORT]
===============================================================================
"""

import socket
import select
import sys
import argparse
import json
import time


# ─── Event callback hook (used by the visualizer) ───────────────────────────
# When the visualizer is attached, it sets this to a function that receives
# event dictionaries like {"type": "accept", "fd": 5, "addr": "192.168.1.10"}
_event_callback = None
_stop_flag = False
_server_socket = None


def set_event_callback(cb):
    """Register an external callback to receive server events (for visualizer)."""
    global _event_callback
    _event_callback = cb


def stop_server():
    """Gracefully stop the poll server by setting the stop flag and closing the socket."""
    global _stop_flag, _server_socket
    _stop_flag = True
    if _server_socket:
        try:
            _server_socket.close()
        except OSError:
            pass


def _emit(event: dict):
    """Emit an event to the visualizer callback if one is registered."""
    event["timestamp"] = time.time()
    event["server_type"] = "poll"
    if _event_callback:
        _event_callback(event)
    # Also print to console for debugging
    print(f"[EVENT] {event}")


def broadcast(sender_fd, message, clients):
    """
    Broadcast a message to all connected clients except the sender.

    How it works internally:
      - Iterate over all connected client file descriptors.
      - For each client that is NOT the sender, call send().
      - send() copies data into the kernel's send buffer for that socket.
      - The kernel then transmits the data via TCP to the remote client.

    Args:
        sender_fd: File descriptor of the client who sent the message.
        message:   Raw bytes to broadcast.
        clients:   Dict mapping fd -> (socket_object, address_tuple).
    """
    for fd, (client_sock, client_addr) in list(clients.items()):
        if fd != sender_fd:
            try:
                # send() queues data in the kernel TCP send buffer
                client_sock.sendall(message)
                _emit({
                    "type": "send",
                    "from_fd": sender_fd,
                    "to_fd": fd,
                    "to_addr": f"{client_addr[0]}:{client_addr[1]}",
                    "bytes": len(message),
                })
            except (BrokenPipeError, ConnectionResetError, OSError):
                # Client disconnected before we could send — clean up
                _emit({
                    "type": "send_error",
                    "fd": fd,
                    "addr": f"{client_addr[0]}:{client_addr[1]}",
                })


def run_server(host="0.0.0.0", port=5000):
    """
    Main server loop using poll() for I/O multiplexing.

    Steps:
      1. Create a TCP socket (AF_INET = IPv4, SOCK_STREAM = TCP).
      2. Set SO_REUSEADDR so we can restart quickly after a crash.
      3. Bind to (host, port) and start listening.
      4. Create a poll object, register the listening socket.
      5. Enter the event loop:
         - poll() blocks until a socket is ready.
         - Handle new connections (accept) or incoming data (recv).
         - Remove disconnected clients.
    """

    global _stop_flag, _server_socket
    _stop_flag = False

    # ── Step 1: Create the TCP listening socket ──────────────────────────────
    # socket(AF_INET, SOCK_STREAM) creates a TCP/IPv4 socket.
    # AF_INET  = Address Family Internet (IPv4)
    # SOCK_STREAM = Reliable, connection-oriented byte stream (TCP)
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    _server_socket = server_socket

    # ── Step 2: Set socket options ───────────────────────────────────────────
    # SO_REUSEADDR allows the server to bind to an address that is in
    # TIME_WAIT state (e.g., after a recent restart). Without this, you'd
    # get "Address already in use" errors for ~60 seconds after stopping.
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    # ── Step 3: Bind and listen ──────────────────────────────────────────────
    # bind() assigns the address (host, port) to the socket.
    # "0.0.0.0" means accept connections on ALL network interfaces.
    server_socket.bind((host, port))

    # listen(5) marks the socket as passive — it will accept connections.
    # The argument (5) is the backlog: max queued connections waiting
    # for accept(). Once the backlog is full, the kernel rejects new SYNs.
    server_socket.listen(5)
    print(f"[POLL SERVER] Listening on {host}:{port}")
    _emit({
        "type": "server_start",
        "host": host,
        "port": port,
        "fd": server_socket.fileno(),
    })

    # ── Step 4: Create the poll object ───────────────────────────────────────
    # poll() is a system call for I/O multiplexing. It monitors multiple
    # file descriptors to see if any are ready for reading, writing, or
    # have error conditions.
    #
    # Unlike select(), poll() does NOT have the FD_SETSIZE limit, and
    # it does NOT modify the input arrays — so you don't rebuild them.
    poller = select.poll()

    # Register the listening socket for POLLIN events.
    # POLLIN means "data is available to read" — for the listening socket,
    # this means a new client is trying to connect (ready for accept()).
    poller.register(server_socket.fileno(), select.POLLIN)

    # Dictionary to track connected clients: fd -> (socket_obj, address)
    clients = {}

    # Also track the server socket fd for quick lookup
    server_fd = server_socket.fileno()

    _emit({
        "type": "poll_register",
        "fd": server_fd,
        "description": "listening socket registered with poll()",
    })

    print(f"[POLL SERVER] Server socket fd={server_fd} registered with poll()")
    print("[POLL SERVER] Waiting for connections...\n")

    try:
        # ── Step 5: Main event loop ──────────────────────────────────────────
        while not _stop_flag:
            # poll() blocks until at least one registered fd has an event.
            # Returns a list of (fd, event_mask) tuples.
            #
            # Internally, the kernel checks each registered fd:
            #   - Is there data in the receive buffer? → POLLIN
            #   - Is the send buffer available?        → POLLOUT
            #   - Has the connection been closed?      → POLLHUP
            #   - Is there an error?                   → POLLERR
            _emit({"type": "poll_wait", "monitored_fds": [server_fd] + list(clients.keys())})

            events = poller.poll()  # Blocking call

            _emit({
                "type": "poll_return",
                "ready_count": len(events),
                "ready_fds": [fd for fd, _ in events],
            })

            for fd, event_mask in events:

                # ── Case A: New client connecting ────────────────────────────
                if fd == server_fd:
                    # The listening socket is ready → accept() a new connection.
                    #
                    # accept() does the following internally:
                    #   1. Dequeues a completed TCP connection from the backlog.
                    #   2. Creates a NEW socket for this specific client.
                    #   3. Returns (new_socket, client_address).
                    #
                    # The original listening socket continues to accept others.
                    client_sock, client_addr = server_socket.accept()
                    client_fd = client_sock.fileno()

                    # Register the new client socket with poll for reading.
                    poller.register(client_fd, select.POLLIN)
                    clients[client_fd] = (client_sock, client_addr)

                    print(f"[+] Client connected: {client_addr[0]}:{client_addr[1]} (fd={client_fd})")
                    _emit({
                        "type": "accept",
                        "fd": client_fd,
                        "addr": f"{client_addr[0]}:{client_addr[1]}",
                        "total_clients": len(clients),
                    })

                    # Send welcome message to the new client
                    welcome = f"[SERVER] Welcome! You are {client_addr[0]}:{client_addr[1]}\n"
                    client_sock.sendall(welcome.encode())

                    # Notify other clients
                    join_msg = f"[SERVER] {client_addr[0]}:{client_addr[1]} joined the chat\n"
                    broadcast(client_fd, join_msg.encode(), clients)

                # ── Case B: Data from an existing client ─────────────────────
                elif event_mask & select.POLLIN:
                    client_sock, client_addr = clients[fd]

                    try:
                        # recv(4096) reads up to 4096 bytes from the socket's
                        # kernel receive buffer. If the client sent more, the
                        # remaining data stays in the buffer for the next recv().
                        #
                        # Returns b"" (empty bytes) if the client has closed
                        # the connection (sent FIN).
                        data = client_sock.recv(4096)
                    except (ConnectionResetError, OSError):
                        data = b""

                    if data:
                        # We received a message — broadcast to all other clients
                        msg_text = data.decode(errors="replace").strip()
                        print(f"[MSG] {client_addr[0]}:{client_addr[1]}: {msg_text}")
                        _emit({
                            "type": "recv",
                            "fd": fd,
                            "addr": f"{client_addr[0]}:{client_addr[1]}",
                            "bytes": len(data),
                            "message": msg_text,
                        })

                        # Prepend sender info and broadcast
                        broadcast_msg = f"[{client_addr[0]}:{client_addr[1]}] {msg_text}\n"
                        broadcast(fd, broadcast_msg.encode(), clients)
                        _emit({
                            "type": "broadcast",
                            "from_fd": fd,
                            "from_addr": f"{client_addr[0]}:{client_addr[1]}",
                            "to_count": len(clients) - 1,
                        })
                    else:
                        # Empty data means client disconnected (TCP FIN received)
                        print(f"[-] Client disconnected: {client_addr[0]}:{client_addr[1]} (fd={fd})")
                        _emit({
                            "type": "disconnect",
                            "fd": fd,
                            "addr": f"{client_addr[0]}:{client_addr[1]}",
                            "total_clients": len(clients) - 1,
                        })

                        # Unregister from poll, close socket, remove from dict
                        poller.unregister(fd)
                        client_sock.close()
                        del clients[fd]

                        # Notify remaining clients
                        leave_msg = f"[SERVER] {client_addr[0]}:{client_addr[1]} left the chat\n"
                        broadcast(-1, leave_msg.encode(), clients)

                # ── Case C: Error or hangup on a client socket ───────────────
                elif event_mask & (select.POLLERR | select.POLLHUP | select.POLLNVAL):
                    if fd in clients:
                        client_sock, client_addr = clients[fd]
                        print(f"[!] Error on client {client_addr[0]}:{client_addr[1]} (fd={fd})")
                        _emit({
                            "type": "error",
                            "fd": fd,
                            "addr": f"{client_addr[0]}:{client_addr[1]}",
                        })
                        poller.unregister(fd)
                        client_sock.close()
                        del clients[fd]

    except (KeyboardInterrupt, OSError):
        if not _stop_flag:
            print("\n[POLL SERVER] Shutting down...")
        _emit({"type": "server_stop"})
    finally:
        _server_socket = None
        # Clean up all client connections
        for fd, (client_sock, _) in clients.items():
            poller.unregister(fd)
            client_sock.close()
        server_socket.close()
        print("[POLL SERVER] Server closed.")


# ─── Entry point ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="TCP Chat Server using poll()")
    parser.add_argument("--host", default="0.0.0.0",
                        help="Host address to bind (default: 0.0.0.0 = all interfaces)")
    parser.add_argument("--port", type=int, default=5000,
                        help="Port number to listen on (default: 5000)")
    args = parser.parse_args()
    run_server(args.host, args.port)
