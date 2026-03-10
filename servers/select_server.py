"""
===============================================================================
  TCP Chat Server using select() — I/O Multiplexing
===============================================================================
  This server uses the select() system call to handle multiple clients
  concurrently WITHOUT threads or processes. select() monitors three sets
  of file descriptors: readable, writable, and exceptional.

  How select() works:
    1. Build three fd_sets: readfds, writefds, exceptfds.
    2. Call select() — it blocks until at least one fd in any set is ready.
    3. select() MODIFIES the sets to contain ONLY the ready fds.
    4. Iterate over ready fds and handle them (accept, recv, or error).
    5. Rebuild the sets and repeat.

  Key difference from poll():
    - select() has a hard limit: FD_SETSIZE (typically 1024 on Linux).
    - select() modifies the input sets, so they must be rebuilt each loop.
    - poll() uses a flat array and doesn't have the FD_SETSIZE limit.

  Usage:
    python select_server.py [--host HOST] [--port PORT]
===============================================================================
"""

import socket
import select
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
    """Gracefully stop the select server."""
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
    event["server_type"] = "select"
    if _event_callback:
        _event_callback(event)
    print(f"[EVENT] {event}")


def broadcast(sender_sock, message, client_list):
    """
    Broadcast a message to all connected clients except the sender.

    Internally:
      - sendall() ensures ALL bytes are sent. Unlike send(), which may
        send fewer bytes than requested, sendall() retries until the
        entire buffer is transmitted or an error occurs.

    Args:
        sender_sock: The socket object of the sender (to exclude).
        message:     Raw bytes to send.
        client_list: List of (socket, address) tuples for all clients.
    """
    for client_sock, client_addr in list(client_list):
        if client_sock != sender_sock:
            try:
                client_sock.sendall(message)
                _emit({
                    "type": "send",
                    "to_fd": client_sock.fileno(),
                    "to_addr": f"{client_addr[0]}:{client_addr[1]}",
                    "bytes": len(message),
                })
            except (BrokenPipeError, ConnectionResetError, OSError):
                _emit({
                    "type": "send_error",
                    "fd": client_sock.fileno(),
                    "addr": f"{client_addr[0]}:{client_addr[1]}",
                })


def run_server(host="0.0.0.0", port=5001):
    """
    Main server loop using select() for I/O multiplexing.

    The select() system call monitors three categories of file descriptors:
      - readfds:   Sockets ready for reading (data available or new connection).
      - writefds:  Sockets ready for writing (send buffer has space).
      - exceptfds: Sockets with exceptional conditions (e.g., OOB data).

    For a chat server, we primarily use readfds.
    """

    global _stop_flag, _server_socket
    _stop_flag = False

    # ── Step 1: Create the TCP listening socket ──────────────────────────────
    # AF_INET  = IPv4 addressing
    # SOCK_STREAM = TCP (reliable, ordered, connection-oriented)
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    _server_socket = server_socket

    # SO_REUSEADDR: Allow binding to a port in TIME_WAIT state.
    # This is critical during development — without it, restarting the
    # server immediately after stopping would fail for ~60 seconds.
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    # ── Step 2: Bind and listen ──────────────────────────────────────────────
    server_socket.bind((host, port))
    server_socket.listen(5)  # Backlog of 5 pending connections
    print(f"[SELECT SERVER] Listening on {host}:{port}")
    _emit({
        "type": "server_start",
        "host": host,
        "port": port,
        "fd": server_socket.fileno(),
    })

    # ── Step 3: Initialize the socket lists ──────────────────────────────────
    # We maintain a list of all sockets to monitor.
    # Initially, only the server (listening) socket is in the list.
    sockets_list = [server_socket]

    # Dictionary mapping socket objects to their (ip, port) address
    clients = {}  # socket_obj -> (ip, port)

    print(f"[SELECT SERVER] Server socket fd={server_socket.fileno()}")
    print("[SELECT SERVER] Waiting for connections...\n")

    try:
        # ── Step 4: Main event loop ──────────────────────────────────────────
        while not _stop_flag:
            # select(readfds, writefds, exceptfds, [timeout])
            #
            # We pass our sockets_list as readfds. We don't need writefds
            # or exceptfds for this simple chat server, so we pass empty lists.
            #
            # select() blocks until at least one socket in readfds is ready.
            #
            # IMPORTANT: select() returns NEW lists containing only the
            # ready sockets. The original sockets_list is NOT modified.
            # However, the C-level fd_sets ARE modified — Python's wrapper
            # abstracts this away by returning new lists.

            _emit({
                "type": "select_wait",
                "readfds": [s.fileno() for s in sockets_list],
                "writefds": [],
                "exceptfds": [],
            })

            readable, writable, exceptional = select.select(
                sockets_list,  # readfds: check these for incoming data
                [],            # writefds: not used here
                sockets_list,  # exceptfds: check for errors
            )

            _emit({
                "type": "select_return",
                "readable_count": len(readable),
                "readable_fds": [s.fileno() for s in readable],
                "exceptional_count": len(exceptional),
            })

            # ── Handle readable sockets ──────────────────────────────────────
            for sock in readable:

                # ── Case A: New client connecting ────────────────────────────
                if sock is server_socket:
                    # accept() extracts the first pending connection from
                    # the backlog queue and creates a new socket for it.
                    #
                    # Under the hood:
                    #   - The kernel completed the TCP 3-way handshake
                    #     (SYN → SYN-ACK → ACK) already.
                    #   - accept() just picks up the established connection.
                    client_sock, client_addr = server_socket.accept()

                    # Add to our monitoring list so select() watches it
                    sockets_list.append(client_sock)
                    clients[client_sock] = client_addr

                    print(f"[+] Client connected: {client_addr[0]}:{client_addr[1]} "
                          f"(fd={client_sock.fileno()})")
                    _emit({
                        "type": "accept",
                        "fd": client_sock.fileno(),
                        "addr": f"{client_addr[0]}:{client_addr[1]}",
                        "total_clients": len(clients),
                    })

                    # Welcome the new client
                    welcome = f"[SERVER] Welcome! You are {client_addr[0]}:{client_addr[1]}\n"
                    client_sock.sendall(welcome.encode())

                    # Notify others
                    join_msg = f"[SERVER] {client_addr[0]}:{client_addr[1]} joined the chat\n"
                    broadcast(client_sock, join_msg.encode(),
                              [(s, a) for s, a in clients.items()])

                # ── Case B: Data from an existing client ─────────────────────
                else:
                    client_addr = clients.get(sock, ("unknown", 0))

                    try:
                        # recv(4096): Read up to 4096 bytes from the socket.
                        #
                        # The kernel maintains a per-socket receive buffer
                        # (typically 87380 bytes on Linux). When TCP segments
                        # arrive, the kernel reassembles them in order and
                        # places the data in this buffer. recv() copies data
                        # from this kernel buffer to our user-space buffer.
                        data = sock.recv(4096)
                    except (ConnectionResetError, OSError):
                        data = b""

                    if data:
                        msg_text = data.decode(errors="replace").strip()
                        print(f"[MSG] {client_addr[0]}:{client_addr[1]}: {msg_text}")
                        _emit({
                            "type": "recv",
                            "fd": sock.fileno(),
                            "addr": f"{client_addr[0]}:{client_addr[1]}",
                            "bytes": len(data),
                            "message": msg_text,
                        })

                        broadcast_msg = f"[{client_addr[0]}:{client_addr[1]}] {msg_text}\n"
                        broadcast(sock, broadcast_msg.encode(),
                                  [(s, a) for s, a in clients.items()])
                        _emit({
                            "type": "broadcast",
                            "from_fd": sock.fileno(),
                            "from_addr": f"{client_addr[0]}:{client_addr[1]}",
                            "to_count": len(clients) - 1,
                        })
                    else:
                        # Client disconnected — recv() returned empty bytes
                        # This happens when the client sends a TCP FIN.
                        print(f"[-] Client disconnected: {client_addr[0]}:{client_addr[1]}")
                        _emit({
                            "type": "disconnect",
                            "fd": sock.fileno(),
                            "addr": f"{client_addr[0]}:{client_addr[1]}",
                            "total_clients": len(clients) - 1,
                        })

                        sockets_list.remove(sock)
                        del clients[sock]
                        sock.close()

                        leave_msg = f"[SERVER] {client_addr[0]}:{client_addr[1]} left the chat\n"
                        broadcast(None, leave_msg.encode(),
                                  [(s, a) for s, a in clients.items()])

            # ── Handle exceptional sockets ───────────────────────────────────
            for sock in exceptional:
                if sock in clients:
                    client_addr = clients[sock]
                    print(f"[!] Exception on {client_addr[0]}:{client_addr[1]}")
                    _emit({
                        "type": "error",
                        "fd": sock.fileno(),
                        "addr": f"{client_addr[0]}:{client_addr[1]}",
                    })
                    sockets_list.remove(sock)
                    del clients[sock]
                    sock.close()

    except (KeyboardInterrupt, OSError):
        if not _stop_flag:
            print("\n[SELECT SERVER] Shutting down...")
        _emit({"type": "server_stop"})
    finally:
        _server_socket = None
        for sock in sockets_list:
            sock.close()
        print("[SELECT SERVER] Server closed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="TCP Chat Server using select()")
    parser.add_argument("--host", default="0.0.0.0",
                        help="Host address to bind (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=5001,
                        help="Port number (default: 5001)")
    args = parser.parse_args()
    run_server(args.host, args.port)
