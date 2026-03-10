#!/usr/bin/env python3
"""
Socket Programming Visualizer — Main Entry Point
Pick a server type, click Start Demo, watch the flow.

Usage:
  python main.py              Launch the GUI
  python main.py --demo       Auto-start demo on launch
"""

import sys
import os
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    parser = argparse.ArgumentParser(
        description="Socket Programming Visualizer")
    parser.add_argument("--demo", action="store_true",
                        help="Auto-start demo mode on launch")
    parser.add_argument("--server", choices=["poll", "select", "threaded"],
                        default=None, help="Pre-select server type")
    parser.add_argument("--port", type=int, default=None,
                        help="Server port (default: 5000)")
    args = parser.parse_args()

    import tkinter as tk
    from visualizer.network_visualizer import NetworkVisualizerGUI

    root = tk.Tk()
    app = NetworkVisualizerGUI(root)

    if args.server:
        app.server_type.set(args.server)
    if args.port:
        app.port_var.set(str(args.port))
    if args.demo:
        root.after(500, app._toggle_demo)

    root.protocol("WM_DELETE_WINDOW", lambda: _on_close(root, app))
    root.mainloop()


def _on_close(root, app):
    try:
        app._stop_all()
    except Exception:
        pass
    root.destroy()


if __name__ == "__main__":
    main()
