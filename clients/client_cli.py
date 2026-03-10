"""
===============================================================================
  TCP Chat Client — Command-Line Interface
===============================================================================
  A simple CLI client that connects to any of the three TCP chat servers
  (poll, select, or threaded) and allows sending/receiving messages.

  Architecture:
    - Main thread: reads user input from stdin and sends to server.
    - Receiver thread: continuously recv() from server and prints messages.

  Usage:
    python client_cli.py [--host HOST] [--port PORT]

  Example:
    python client_cli.py --host 192.168.1.1 --port 5000
===============================================================================
"""

import socket
import threading
import sys
import argparse


def receive_messages(sock):
    """
    Continuously receive messages from the server and print them.

    This runs in a separate thread so it doesn't block user input.

    How recv() works:
      - Blocks until data arrives in the socket's kernel receive buffer.
      - Returns up to 4096 bytes of data.
      - Returns b"" when the server closes the connection (TCP FIN).

    Args:
        sock: The connected TCP socket.
    """
    while True:
        try:
            data = sock.recv(4096)
            if not data:
                # Server closed the connection
                print("\n[!] Server disconnected.")
                break
            message = data.decode(errors="replace")
            # Print received message (overwrite the input prompt)
            sys.stdout.write(f"\r{message}")
            sys.stdout.write("You: ")
            sys.stdout.flush()
        except (ConnectionResetError, ConnectionAbortedError, OSError):
            print("\n[!] Connection lost.")
            break


def run_client(host="127.0.0.1", port=5000):
    """
    Connect to the chat server and start sending/receiving messages.

    Steps:
      1. Create a TCP socket.
      2. Connect to the server (TCP 3-way handshake).
      3. Start a receiver thread for incoming messages.
      4. Main thread reads user input and sends it.
    """

    # ── Step 1: Create a TCP socket ──────────────────────────────────────────
    # AF_INET = IPv4, SOCK_STREAM = TCP
    client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    # ── Step 2: Connect to the server ────────────────────────────────────────
    # connect() initiates the TCP 3-way handshake:
    #   Client → Server: SYN (synchronize)
    #   Server → Client: SYN-ACK (synchronize-acknowledge)
    #   Client → Server: ACK (acknowledge)
    # After this, the TCP connection is established.
    try:
        client_socket.connect((host, port))
        print(f"[*] Connected to {host}:{port}")
        print("[*] Type messages and press Enter to send. Type 'quit' to exit.\n")
    except ConnectionRefusedError:
        print(f"[!] Cannot connect to {host}:{port} — is the server running?")
        sys.exit(1)
    except socket.timeout:
        print(f"[!] Connection to {host}:{port} timed out.")
        sys.exit(1)

    # ── Step 3: Start receiver thread ────────────────────────────────────────
    # daemon=True: thread dies when main thread exits
    recv_thread = threading.Thread(target=receive_messages, args=(client_socket,), daemon=True)
    recv_thread.start()

    # ── Step 4: Main input loop ──────────────────────────────────────────────
    try:
        while True:
            message = input("You: ")
            if message.lower() == "quit":
                print("[*] Disconnecting...")
                break
            if message:
                # send() queues data in the kernel's TCP send buffer.
                # The kernel then handles segmentation, checksums, and
                # reliable delivery (retransmission if ACK not received).
                client_socket.sendall(message.encode())
    except (KeyboardInterrupt, EOFError):
        print("\n[*] Disconnecting...")
    finally:
        # close() sends a TCP FIN to the server, initiating graceful shutdown.
        # The TCP connection enters TIME_WAIT state on this side.
        client_socket.close()
        print("[*] Disconnected.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="TCP Chat Client (CLI)")
    parser.add_argument("--host", default="127.0.0.1",
                        help="Server host address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=5000,
                        help="Server port number (default: 5000)")
    args = parser.parse_args()
    run_client(args.host, args.port)
