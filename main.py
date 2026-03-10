#!/usr/bin/env python3
"""
===============================================================================
  Socket Programming Visualizer — Main Entry Point
===============================================================================
  Educational network simulator and real-time TCP chat server visualizer.

  Supports three server architectures:
    - poll()    — I/O multiplexing without threads
    - select()  — Classic fd_set-based multiplexing
    - Threaded  — One thread per client

  Features:
    - Live network topology with smooth animated message flow
    - Activity log, socket table, timeline, statistics
    - Code execution tracker with syntax highlighting
    - Packet inspector with hex dump
    - Real-time traffic graph
    - Demo mode with automated virtual clients
    - Architecture comparison dashboard
    - Automated test runner
    - Event export to JSON

  Usage:
    python main.py              # Launch the GUI visualizer
    python main.py --demo       # Launch and auto-start demo mode
    python main.py --help       # Show help

  Requirements:
    Python 3.8+ with Tkinter (stdlib only — no external packages)
===============================================================================
"""

import sys
import os
import argparse

# Ensure the project root is in sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    """Launch the Socket Programming Visualizer."""
    parser = argparse.ArgumentParser(
        description="Socket Programming Visualizer — Educational TCP Server Dashboard",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py                  Launch the visualizer
  python main.py --demo           Launch with demo mode (auto-starts server + clients)
  python main.py --server poll    Launch with poll() server pre-selected
  python main.py --port 6000      Use port 6000 instead of default
        """
    )
    parser.add_argument("--demo", action="store_true",
                        help="Auto-start demo mode on launch")
    parser.add_argument("--server", choices=["poll", "select", "threaded"],
                        default=None,
                        help="Pre-select server type (default: poll)")
    parser.add_argument("--host", default=None,
                        help="Server host address (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=None,
                        help="Server port number (default: 5000)")
    args = parser.parse_args()

    # Import GUI (after path setup)
    import tkinter as tk
    from visualizer.network_visualizer import NetworkVisualizerGUI

    root = tk.Tk()
    app = NetworkVisualizerGUI(root)

    # Apply CLI overrides
    if args.server:
        app.server_type.set(args.server)
    if args.host:
        app.host_var.set(args.host)
    if args.port:
        app.port_var.set(str(args.port))

    # Auto-start demo if requested
    if args.demo:
        root.after(500, app._toggle_demo)

    root.protocol("WM_DELETE_WINDOW", lambda: _on_close(root, app))
    root.mainloop()


def _on_close(root, app):
    """Clean shutdown: stop demo and server before closing."""
    try:
        if app.demo_running:
            app.client_simulator.stop()
        if app.server_running:
            app._stop_server()
    except Exception:
        pass
    root.destroy()


if __name__ == "__main__":
    main()
