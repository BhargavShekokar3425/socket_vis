#!/usr/bin/env python3
"""
===============================================================================
  TCP Chat Client — GUI (Tkinter)
===============================================================================
  A graphical chat client built with Tkinter. Connects to any of the three
  TCP chat servers (poll, select, or threaded).

  Features:
    - Visual message display with scrollback
    - Connection settings (host, port)
    - Send/receive messages in real time
    - Connection status indicator

  Usage:
    python client_gui.py
===============================================================================
"""

import socket
import threading
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import sys
import time


class ChatClientGUI:
    """Tkinter-based GUI chat client for TCP chat servers."""

    def __init__(self, root):
        self.root = root
        self.root.title("TCP Chat Client")
        self.root.geometry("700x550")
        self.root.minsize(500, 400)

        self.socket = None
        self.connected = False
        self.recv_thread = None

        self._build_ui()

    def _build_ui(self):
        """Construct the GUI layout."""

        # ── Connection Frame ─────────────────────────────────────────────────
        conn_frame = ttk.LabelFrame(self.root, text="Connection", padding=5)
        conn_frame.pack(fill=tk.X, padx=10, pady=(10, 5))

        ttk.Label(conn_frame, text="Host:").pack(side=tk.LEFT, padx=(0, 5))
        self.host_entry = ttk.Entry(conn_frame, width=18)
        self.host_entry.insert(0, "127.0.0.1")
        self.host_entry.pack(side=tk.LEFT, padx=(0, 10))

        ttk.Label(conn_frame, text="Port:").pack(side=tk.LEFT, padx=(0, 5))
        self.port_entry = ttk.Entry(conn_frame, width=8)
        self.port_entry.insert(0, "5000")
        self.port_entry.pack(side=tk.LEFT, padx=(0, 10))

        self.connect_btn = ttk.Button(conn_frame, text="Connect", command=self._connect)
        self.connect_btn.pack(side=tk.LEFT, padx=(0, 5))

        self.disconnect_btn = ttk.Button(conn_frame, text="Disconnect",
                                         command=self._disconnect, state=tk.DISABLED)
        self.disconnect_btn.pack(side=tk.LEFT)

        # Status indicator
        self.status_label = ttk.Label(conn_frame, text="● Disconnected", foreground="red")
        self.status_label.pack(side=tk.RIGHT, padx=10)

        # ── Chat Display ─────────────────────────────────────────────────────
        chat_frame = ttk.LabelFrame(self.root, text="Chat", padding=5)
        chat_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        self.chat_display = scrolledtext.ScrolledText(
            chat_frame, wrap=tk.WORD, state=tk.DISABLED,
            font=("Consolas", 11), bg="#1e1e2e", fg="#cdd6f4",
            insertbackground="white"
        )
        self.chat_display.pack(fill=tk.BOTH, expand=True)

        # Configure tags for colored messages
        self.chat_display.tag_configure("server", foreground="#a6e3a1")
        self.chat_display.tag_configure("self", foreground="#89b4fa")
        self.chat_display.tag_configure("other", foreground="#f5c2e7")
        self.chat_display.tag_configure("error", foreground="#f38ba8")
        self.chat_display.tag_configure("info", foreground="#94e2d5")

        # ── Message Input ────────────────────────────────────────────────────
        input_frame = ttk.Frame(self.root, padding=5)
        input_frame.pack(fill=tk.X, padx=10, pady=(0, 10))

        self.msg_entry = ttk.Entry(input_frame, font=("Consolas", 11))
        self.msg_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        self.msg_entry.bind("<Return>", lambda e: self._send_message())

        self.send_btn = ttk.Button(input_frame, text="Send",
                                   command=self._send_message, state=tk.DISABLED)
        self.send_btn.pack(side=tk.RIGHT)

    def _append_message(self, text, tag="info"):
        """Append a message to the chat display with the given tag/color."""
        self.chat_display.config(state=tk.NORMAL)
        timestamp = time.strftime("%H:%M:%S")
        self.chat_display.insert(tk.END, f"[{timestamp}] {text}\n", tag)
        self.chat_display.see(tk.END)
        self.chat_display.config(state=tk.DISABLED)

    def _connect(self):
        """Establish a TCP connection to the server."""
        host = self.host_entry.get().strip()
        try:
            port = int(self.port_entry.get().strip())
        except ValueError:
            messagebox.showerror("Error", "Port must be a number.")
            return

        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect((host, port))
            self.connected = True

            # Update UI state
            self.connect_btn.config(state=tk.DISABLED)
            self.disconnect_btn.config(state=tk.NORMAL)
            self.send_btn.config(state=tk.NORMAL)
            self.host_entry.config(state=tk.DISABLED)
            self.port_entry.config(state=tk.DISABLED)
            self.status_label.config(text="● Connected", foreground="green")

            self._append_message(f"Connected to {host}:{port}", "info")

            # Start receiver thread
            self.recv_thread = threading.Thread(target=self._receive_loop, daemon=True)
            self.recv_thread.start()

        except ConnectionRefusedError:
            messagebox.showerror("Connection Failed",
                                 f"Cannot connect to {host}:{port}\nIs the server running?")
            self.socket = None
        except Exception as e:
            messagebox.showerror("Connection Failed", str(e))
            self.socket = None

    def _disconnect(self):
        """Gracefully close the connection."""
        self.connected = False
        if self.socket:
            try:
                self.socket.close()
            except OSError:
                pass
            self.socket = None

        # Update UI
        self.connect_btn.config(state=tk.NORMAL)
        self.disconnect_btn.config(state=tk.DISABLED)
        self.send_btn.config(state=tk.DISABLED)
        self.host_entry.config(state=tk.NORMAL)
        self.port_entry.config(state=tk.NORMAL)
        self.status_label.config(text="● Disconnected", foreground="red")
        self._append_message("Disconnected.", "error")

    def _send_message(self):
        """Send a message to the server."""
        if not self.connected or not self.socket:
            return

        message = self.msg_entry.get().strip()
        if not message:
            return

        try:
            self.socket.sendall(message.encode())
            self._append_message(f"You: {message}", "self")
            self.msg_entry.delete(0, tk.END)
        except (BrokenPipeError, ConnectionResetError, OSError):
            self._append_message("Failed to send — connection lost.", "error")
            self._disconnect()

    def _receive_loop(self):
        """Continuously receive messages from the server (runs in a thread)."""
        while self.connected:
            try:
                data = self.socket.recv(4096)
                if not data:
                    self.root.after(0, lambda: self._append_message(
                        "Server closed the connection.", "error"))
                    self.root.after(0, self._disconnect)
                    break

                message = data.decode(errors="replace").strip()
                # Determine tag based on message content
                if message.startswith("[SERVER]"):
                    tag = "server"
                else:
                    tag = "other"

                self.root.after(0, lambda m=message, t=tag: self._append_message(m, t))

            except (ConnectionResetError, ConnectionAbortedError, OSError):
                if self.connected:
                    self.root.after(0, lambda: self._append_message(
                        "Connection lost.", "error"))
                    self.root.after(0, self._disconnect)
                break


def main():
    root = tk.Tk()
    app = ChatClientGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
