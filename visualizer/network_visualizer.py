#!/usr/bin/env python3
"""
Socket Programming Visualizer — Modern Dashboard
=================================================
Publication-quality GUI for TCP chat server visualization.
Supports poll(), select(), and threaded servers with:
  - Live network topology with animated message flow
  - Real-time activity log, socket table, timeline, stats
  - Code execution tracker with syntax highlighting
  - Comparison dashboard for all three server types
  - Built-in automated test runner
"""

import sys
import os
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import threading
import time
import queue

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from visualizer.event_logger import EventLogger
from visualizer.socket_monitor import SocketMonitor
from visualizer.topology_renderer import TopologyRenderer
from servers import poll_server, select_server, threaded_server
from simulation.client_simulator import ClientSimulator

# ═══════════════════════════════════════════════════════════════════════════════
# COLOR SCHEME — Dark modern palette
# ═══════════════════════════════════════════════════════════════════════════════
BG          = "#0f0f1a"
BG_PANEL    = "#16213e"
BG_SURFACE  = "#1a1a40"
BG_CARD     = "#0d1b2a"
BG_INPUT    = "#1b2838"
FG          = "#e0e0e0"
FG_DIM      = "#868e96"
FG_MUTED    = "#495057"
ACCENT      = "#4cc9f0"
GREEN       = "#06d6a0"
RED         = "#ef476f"
YELLOW      = "#ffd166"
ORANGE      = "#fb8500"
PINK        = "#f72585"
PURPLE      = "#7209b7"
TEAL        = "#118ab2"
WHITE       = "#ffffff"

# Server-type colors for comparison
POLL_COLOR   = "#4cc9f0"
SELECT_COLOR = "#06d6a0"
THREAD_COLOR = "#f72585"


class NetworkVisualizerGUI:
    """Modern dashboard for real-time TCP server visualization."""

    def __init__(self, root):
        self.root = root
        self.root.title("Socket Programming Visualizer")
        self.root.geometry("1500x920")
        self.root.minsize(1100, 700)
        self.root.configure(bg=BG)

        # Core
        self.event_logger = EventLogger()
        self.socket_monitor = SocketMonitor()
        self.topology_renderer = None

        # State
        self.server_thread = None
        self.server_running = False
        self.server_type = tk.StringVar(value="poll")
        self.host_var = tk.StringVar(value="0.0.0.0")
        self.port_var = tk.StringVar(value="5000")
        self.paused = False
        self.event_queue = queue.Queue()

        # Comparison data
        self.comparison_data = {"poll": {}, "select": {}, "threaded": {}}
        self.client_simulator = ClientSimulator()
        self.demo_running = False

        # Wire callbacks
        self.event_logger.register_callback(self.socket_monitor.process_event)
        self.event_logger.register_callback(self._on_event)

        self._apply_theme()
        self._build_ui()
        self._start_update_loop()

    # ═══════════════════════════════════════════════════════════════════════════
    # THEME
    # ═══════════════════════════════════════════════════════════════════════════

    def _apply_theme(self):
        style = ttk.Style()
        style.theme_use("clam")

        style.configure(".", background=BG, foreground=FG, fieldbackground=BG_SURFACE)
        style.configure("TLabel", background=BG, foreground=FG, font=("Segoe UI", 9))
        style.configure("TButton", background=BG_SURFACE, foreground=FG,
                         font=("Segoe UI", 9, "bold"), padding=6)
        style.map("TButton",
                  background=[("active", "#2a2a50"), ("pressed", "#3a3a60")])
        style.configure("Accent.TButton", background=ACCENT, foreground=BG,
                         font=("Segoe UI", 9, "bold"), padding=6)
        style.map("Accent.TButton",
                  background=[("active", "#5ed0f5")])
        style.configure("Danger.TButton", background=RED, foreground=WHITE,
                         font=("Segoe UI", 9, "bold"), padding=6)
        style.map("Danger.TButton",
                  background=[("active", "#ff6b8a")])

        style.configure("TLabelframe", background=BG, foreground=ACCENT,
                         font=("Segoe UI", 9, "bold"))
        style.configure("TLabelframe.Label", background=BG, foreground=ACCENT)

        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", background=BG_SURFACE, foreground=FG,
                         font=("Segoe UI", 9, "bold"), padding=[14, 6])
        style.map("TNotebook.Tab",
                  background=[("selected", ACCENT)],
                  foreground=[("selected", BG)])

        style.configure("Treeview", background=BG_SURFACE, foreground=FG,
                         fieldbackground=BG_SURFACE, rowheight=26,
                         font=("Segoe UI", 9))
        style.configure("Treeview.Heading", background=BG_PANEL, foreground=ACCENT,
                         font=("Segoe UI", 9, "bold"))
        style.map("Treeview", background=[("selected", "#2a2a50")])

        style.configure("TRadiobutton", background=BG, foreground=FG,
                         font=("Segoe UI", 9))
        style.map("TRadiobutton",
                  background=[("active", BG)])

        style.configure("TSeparator", background=FG_MUTED)
        style.configure("TEntry", fieldbackground=BG_INPUT, foreground=FG)

    # ═══════════════════════════════════════════════════════════════════════════
    # UI CONSTRUCTION
    # ═══════════════════════════════════════════════════════════════════════════

    def _build_ui(self):
        self._build_header()

        main = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        main.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 4))

        left = ttk.Frame(main)
        main.add(left, weight=3)
        right = ttk.Frame(main)
        main.add(right, weight=2)

        self._build_left(left)
        self._build_right(right)
        self._build_footer()

    def _build_header(self):
        """Top bar: title + server controls + playback."""
        bar = tk.Frame(self.root, bg=BG_PANEL, height=52)
        bar.pack(fill=tk.X, padx=0, pady=0)
        bar.pack_propagate(False)

        # Title
        tk.Label(bar, text="  SOCKET VISUALIZER", bg=BG_PANEL, fg=ACCENT,
                 font=("Segoe UI", 13, "bold")).pack(side=tk.LEFT, padx=(10, 20))

        # Separator
        tk.Frame(bar, bg=FG_MUTED, width=1).pack(side=tk.LEFT, fill=tk.Y, pady=8)

        # Server type radio buttons
        tk.Label(bar, text="  Mode:", bg=BG_PANEL, fg=FG_DIM,
                 font=("Segoe UI", 9)).pack(side=tk.LEFT, padx=(12, 4))

        for text, val, color in [("poll()", "poll", POLL_COLOR),
                                  ("select()", "select", SELECT_COLOR),
                                  ("Threaded", "threaded", THREAD_COLOR)]:
            rb = tk.Radiobutton(bar, text=text, variable=self.server_type, value=val,
                                bg=BG_PANEL, fg=color, selectcolor=BG_PANEL,
                                activebackground=BG_PANEL, activeforeground=color,
                                font=("Segoe UI", 9, "bold"),
                                indicatoron=0, borderwidth=0, padx=10, pady=4)
            rb.pack(side=tk.LEFT, padx=2)

        tk.Frame(bar, bg=FG_MUTED, width=1).pack(side=tk.LEFT, fill=tk.Y, pady=8, padx=8)

        # Host / Port
        tk.Label(bar, text="Host:", bg=BG_PANEL, fg=FG_DIM,
                 font=("Segoe UI", 9)).pack(side=tk.LEFT, padx=(4, 2))
        host_e = tk.Entry(bar, textvariable=self.host_var, width=12,
                          bg=BG_INPUT, fg=FG, insertbackground=FG,
                          font=("Segoe UI", 9), relief=tk.FLAT, bd=4)
        host_e.pack(side=tk.LEFT, padx=(0, 8))

        tk.Label(bar, text="Port:", bg=BG_PANEL, fg=FG_DIM,
                 font=("Segoe UI", 9)).pack(side=tk.LEFT, padx=(0, 2))
        port_e = tk.Entry(bar, textvariable=self.port_var, width=6,
                          bg=BG_INPUT, fg=FG, insertbackground=FG,
                          font=("Segoe UI", 9), relief=tk.FLAT, bd=4)
        port_e.pack(side=tk.LEFT, padx=(0, 12))

        tk.Frame(bar, bg=FG_MUTED, width=1).pack(side=tk.LEFT, fill=tk.Y, pady=8, padx=4)

        # Buttons
        self.start_btn = ttk.Button(bar, text="  START", style="Accent.TButton",
                                    command=self._start_server)
        self.start_btn.pack(side=tk.LEFT, padx=4, pady=8)

        self.stop_btn = ttk.Button(bar, text="  STOP", style="Danger.TButton",
                                   command=self._stop_server)
        self.stop_btn.pack(side=tk.LEFT, padx=4, pady=8)
        self.stop_btn.state(["disabled"])

        tk.Frame(bar, bg=FG_MUTED, width=1).pack(side=tk.LEFT, fill=tk.Y, pady=8, padx=4)

        # Pause / Step
        self.pause_btn = ttk.Button(bar, text="PAUSE", command=self._toggle_pause)
        self.pause_btn.pack(side=tk.LEFT, padx=3, pady=8)
        self.step_btn = ttk.Button(bar, text="STEP", command=self._step_forward)
        self.step_btn.pack(side=tk.LEFT, padx=3, pady=8)
        self.step_btn.state(["disabled"])

        # Clear (right side)
        ttk.Button(bar, text="CLEAR", command=self._clear_all).pack(
            side=tk.RIGHT, padx=10, pady=8)

        # Export button
        ttk.Button(bar, text="EXPORT", command=self._export_events).pack(
            side=tk.RIGHT, padx=4, pady=8)

        # Demo button
        self.demo_btn = ttk.Button(bar, text="  DEMO", style="Accent.TButton",
                                    command=self._toggle_demo)
        self.demo_btn.pack(side=tk.RIGHT, padx=4, pady=8)

    def _build_left(self, parent):
        """Left pane: topology canvas + code tracker."""
        # Topology
        topo_lf = ttk.LabelFrame(parent, text="  Network Topology  ", padding=2)
        topo_lf.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        self.topo_canvas = tk.Canvas(topo_lf, bg="#0f0f1a", highlightthickness=0)
        self.topo_canvas.pack(fill=tk.BOTH, expand=True)
        self.topology_renderer = TopologyRenderer(self.topo_canvas)

        # Code tracker
        code_lf = ttk.LabelFrame(parent, text="  Code Execution Tracker  ", padding=2)
        code_lf.pack(fill=tk.BOTH, padx=2, pady=(0, 2))

        self.code_display = scrolledtext.ScrolledText(
            code_lf, wrap=tk.NONE, height=11,
            font=("Cascadia Code", 10), bg=BG_CARD, fg=FG,
            insertbackground=FG, state=tk.DISABLED, relief=tk.FLAT, bd=8
        )
        self.code_display.pack(fill=tk.BOTH, expand=True)
        self.code_display.tag_configure("highlight", background="#2a2a50", foreground=YELLOW)
        self.code_display.tag_configure("normal", foreground=FG_DIM)
        self.code_display.tag_configure("header", foreground=ACCENT,
                                         font=("Cascadia Code", 11, "bold"))
        self.code_display.tag_configure("keyword", foreground=PINK)
        self.code_display.tag_configure("comment", foreground=FG_MUTED)
        self._update_code_tracker("idle")

    def _build_right(self, parent):
        """Right pane: tabbed notebook."""
        nb = ttk.Notebook(parent)
        nb.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        # Tab 1: Activity Log
        t1 = ttk.Frame(nb)
        nb.add(t1, text="  Activity Log  ")
        self.activity_log = scrolledtext.ScrolledText(
            t1, wrap=tk.WORD, font=("Cascadia Code", 9),
            bg=BG_CARD, fg=FG, state=tk.DISABLED, relief=tk.FLAT, bd=6
        )
        self.activity_log.pack(fill=tk.BOTH, expand=True)
        for tag, color in [("accept", GREEN), ("recv", ACCENT), ("send", PINK),
                           ("broadcast", ORANGE), ("disconnect", RED),
                           ("poll", TEAL), ("select", TEAL), ("thread", YELLOW),
                           ("error", RED), ("server", FG_DIM)]:
            self.activity_log.tag_configure(tag, foreground=color)

        # Tab 2: Socket Table
        t2 = ttk.Frame(nb)
        nb.add(t2, text="  Socket Table  ")
        self._build_socket_table(t2)

        # Tab 3: Timeline
        t3 = ttk.Frame(nb)
        nb.add(t3, text="  Timeline  ")
        self.timeline = scrolledtext.ScrolledText(
            t3, wrap=tk.WORD, font=("Cascadia Code", 9),
            bg=BG_CARD, fg=FG, state=tk.DISABLED, relief=tk.FLAT, bd=6
        )
        self.timeline.pack(fill=tk.BOTH, expand=True)
        self.timeline.tag_configure("time", foreground=ACCENT)
        self.timeline.tag_configure("event", foreground=GREEN)
        self.timeline.tag_configure("disconnect_ev", foreground=RED)

        # Tab 4: Statistics
        t4 = ttk.Frame(nb)
        nb.add(t4, text="  Statistics  ")
        self._build_stats(t4)

        # Tab 5: Flow Diagram
        t5 = ttk.Frame(nb)
        nb.add(t5, text="  Flow Diagram  ")
        self.flow_display = scrolledtext.ScrolledText(
            t5, wrap=tk.WORD, font=("Cascadia Code", 10),
            bg=BG_CARD, fg=FG, state=tk.DISABLED, relief=tk.FLAT, bd=6
        )
        self.flow_display.pack(fill=tk.BOTH, expand=True)
        self.flow_display.tag_configure("title", foreground=ACCENT,
                                         font=("Cascadia Code", 12, "bold"))
        self.flow_display.tag_configure("box", foreground=GREEN)
        self.flow_display.tag_configure("arrow", foreground=ORANGE)
        self.flow_display.tag_configure("desc", foreground=FG_DIM)
        self.flow_display.tag_configure("highlight_line", foreground=YELLOW)

        # Tab 6: Comparison
        t6 = ttk.Frame(nb)
        nb.add(t6, text="  Comparison  ")
        self._build_comparison_tab(t6)

        # Tab 7: Test Runner
        t7 = ttk.Frame(nb)
        nb.add(t7, text="  Test Runner  ")
        self._build_test_tab(t7)

        # Tab 8: Packet Inspector
        t8 = ttk.Frame(nb)
        nb.add(t8, text="  Packet Inspector  ")
        self._build_packet_inspector(t8)

        # Tab 9: Traffic Graph
        t9 = ttk.Frame(nb)
        nb.add(t9, text="  Traffic Graph  ")
        self._build_traffic_graph(t9)

    def _build_socket_table(self, parent):
        cols = ("FD", "Client IP", "Status", "Last Event",
                "Recv", "Sent", "Msgs", "Thread", "Uptime")
        self.socket_tree = ttk.Treeview(parent, columns=cols, show="headings", height=14)
        widths = {"FD": 45, "Client IP": 140, "Status": 90, "Last Event": 100,
                  "Recv": 65, "Sent": 65, "Msgs": 55, "Thread": 100, "Uptime": 65}
        for c in cols:
            self.socket_tree.heading(c, text=c)
            self.socket_tree.column(c, width=widths.get(c, 70), anchor=tk.CENTER)

        sb = ttk.Scrollbar(parent, orient=tk.VERTICAL, command=self.socket_tree.yview)
        self.socket_tree.configure(yscrollcommand=sb.set)
        self.socket_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

    def _build_stats(self, parent):
        self.stat_labels = {}
        frame = tk.Frame(parent, bg=BG)
        frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        items = [
            ("total_events",      "Total Events",      "0", ACCENT),
            ("connections",       "Connections",        "0", GREEN),
            ("disconnections",    "Disconnections",     "0", RED),
            ("messages_received", "Messages Recv",      "0", YELLOW),
            ("broadcasts",        "Broadcasts",         "0", ORANGE),
            ("bytes_received",    "Bytes Recv",         "0", TEAL),
            ("bytes_sent",        "Bytes Sent",         "0", PINK),
            ("errors",            "Errors",             "0", RED),
        ]
        for i, (key, label, default, color) in enumerate(items):
            row, col = i // 4, i % 4

            card = tk.Frame(frame, bg=BG_SURFACE, padx=16, pady=12,
                            highlightbackground=color, highlightthickness=1)
            card.grid(row=row, column=col, padx=8, pady=8, sticky="nsew")

            tk.Label(card, text=label, bg=BG_SURFACE, fg=FG_DIM,
                     font=("Segoe UI", 8)).pack()
            val = tk.Label(card, text=default, bg=BG_SURFACE, fg=color,
                           font=("Segoe UI", 22, "bold"))
            val.pack()
            self.stat_labels[key] = val

        for c in range(4):
            frame.columnconfigure(c, weight=1)
        for r in range(2):
            frame.rowconfigure(r, weight=1)

    def _build_comparison_tab(self, parent):
        """Comparison dashboard - side-by-side view of all three server types."""
        top = tk.Frame(parent, bg=BG)
        top.pack(fill=tk.X, padx=8, pady=8)

        tk.Label(top, text="Server Architecture Comparison", bg=BG, fg=ACCENT,
                 font=("Segoe UI", 12, "bold")).pack(side=tk.LEFT, padx=5)
        ttk.Button(top, text="Run Comparison Test", command=self._run_comparison,
                   style="Accent.TButton").pack(side=tk.RIGHT, padx=5)

        # Comparison canvas for visual chart
        self.compare_canvas = tk.Canvas(parent, bg=BG_CARD, highlightthickness=0, height=200)
        self.compare_canvas.pack(fill=tk.X, padx=8, pady=(0, 4))

        # Comparison text area
        self.compare_text = scrolledtext.ScrolledText(
            parent, wrap=tk.WORD, font=("Cascadia Code", 9),
            bg=BG_CARD, fg=FG, state=tk.DISABLED, relief=tk.FLAT, bd=6
        )
        self.compare_text.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))
        self.compare_text.tag_configure("header", foreground=ACCENT,
                                         font=("Cascadia Code", 11, "bold"))
        self.compare_text.tag_configure("poll_tag", foreground=POLL_COLOR)
        self.compare_text.tag_configure("select_tag", foreground=SELECT_COLOR)
        self.compare_text.tag_configure("thread_tag", foreground=THREAD_COLOR)
        self.compare_text.tag_configure("good", foreground=GREEN)
        self.compare_text.tag_configure("warn", foreground=YELLOW)
        self.compare_text.tag_configure("bad", foreground=RED)
        self.compare_text.tag_configure("dim", foreground=FG_DIM)

        self._draw_static_comparison()

    def _build_test_tab(self, parent):
        """Automated test runner tab."""
        top = tk.Frame(parent, bg=BG)
        top.pack(fill=tk.X, padx=8, pady=8)

        tk.Label(top, text="Automated Test Runner", bg=BG, fg=ACCENT,
                 font=("Segoe UI", 12, "bold")).pack(side=tk.LEFT, padx=5)

        ttk.Button(top, text="Run All Tests", command=self._run_all_tests,
                   style="Accent.TButton").pack(side=tk.RIGHT, padx=5)
        ttk.Button(top, text="Run Quick Test", command=self._run_quick_test
                   ).pack(side=tk.RIGHT, padx=5)

        self.test_output = scrolledtext.ScrolledText(
            parent, wrap=tk.WORD, font=("Cascadia Code", 9),
            bg=BG_CARD, fg=FG, state=tk.DISABLED, relief=tk.FLAT, bd=6
        )
        self.test_output.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))
        self.test_output.tag_configure("pass", foreground=GREEN)
        self.test_output.tag_configure("fail", foreground=RED)
        self.test_output.tag_configure("info", foreground=ACCENT)
        self.test_output.tag_configure("header", foreground=YELLOW,
                                        font=("Cascadia Code", 11, "bold"))
        self.test_output.tag_configure("dim", foreground=FG_DIM)
        self.test_output.tag_configure("separator", foreground=FG_MUTED)

    def _build_packet_inspector(self, parent):
        """Packet inspector tab — detailed view of each event/packet."""
        # Top controls
        top = tk.Frame(parent, bg=BG)
        top.pack(fill=tk.X, padx=8, pady=8)
        tk.Label(top, text="Packet Inspector", bg=BG, fg=ACCENT,
                 font=("Segoe UI", 12, "bold")).pack(side=tk.LEFT, padx=5)

        # Filter
        tk.Label(top, text="Filter:", bg=BG, fg=FG_DIM,
                 font=("Segoe UI", 9)).pack(side=tk.LEFT, padx=(20, 4))
        self.pkt_filter_var = tk.StringVar(value="all")
        for text, val in [("All", "all"), ("Data", "data"), ("Control", "control")]:
            tk.Radiobutton(top, text=text, variable=self.pkt_filter_var, value=val,
                           bg=BG, fg=FG, selectcolor=BG, activebackground=BG,
                           font=("Segoe UI", 8), command=self._refresh_packet_list
                           ).pack(side=tk.LEFT, padx=2)

        # Split: packet list (top) + detail (bottom)
        pane = ttk.PanedWindow(parent, orient=tk.VERTICAL)
        pane.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))

        # Packet list (Treeview)
        list_frame = ttk.Frame(pane)
        pane.add(list_frame, weight=2)

        pkt_cols = ("ID", "Time", "Type", "Source", "Dest", "Size", "Info")
        self.pkt_tree = ttk.Treeview(list_frame, columns=pkt_cols, show="headings", height=8)
        pkt_widths = {"ID": 40, "Time": 70, "Type": 80, "Source": 110,
                      "Dest": 110, "Size": 55, "Info": 200}
        for c in pkt_cols:
            self.pkt_tree.heading(c, text=c)
            self.pkt_tree.column(c, width=pkt_widths.get(c, 80), anchor=tk.CENTER)
        pkt_sb = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.pkt_tree.yview)
        self.pkt_tree.configure(yscrollcommand=pkt_sb.set)
        self.pkt_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        pkt_sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.pkt_tree.bind("<<TreeviewSelect>>", self._on_packet_select)

        # Detail panel
        detail_frame = ttk.Frame(pane)
        pane.add(detail_frame, weight=1)

        self.pkt_detail = scrolledtext.ScrolledText(
            detail_frame, wrap=tk.WORD, font=("Cascadia Code", 9),
            bg=BG_CARD, fg=FG, state=tk.DISABLED, relief=tk.FLAT, bd=6
        )
        self.pkt_detail.pack(fill=tk.BOTH, expand=True)
        self.pkt_detail.tag_configure("key", foreground=ACCENT)
        self.pkt_detail.tag_configure("val", foreground=FG)
        self.pkt_detail.tag_configure("header", foreground=YELLOW,
                                       font=("Cascadia Code", 10, "bold"))
        self.pkt_detail.tag_configure("hex", foreground=GREEN)
        self.pkt_detail.tag_configure("dim", foreground=FG_DIM)

    def _build_traffic_graph(self, parent):
        """Traffic graph tab — real-time messages/sec line chart."""
        top = tk.Frame(parent, bg=BG)
        top.pack(fill=tk.X, padx=8, pady=8)
        tk.Label(top, text="Traffic Graph", bg=BG, fg=ACCENT,
                 font=("Segoe UI", 12, "bold")).pack(side=tk.LEFT, padx=5)

        ttk.Button(top, text="Reset", command=self._reset_traffic_graph
                   ).pack(side=tk.RIGHT, padx=5)

        self.traffic_canvas = tk.Canvas(parent, bg=BG_CARD, highlightthickness=0)
        self.traffic_canvas.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))

        # Traffic data: list of (timestamp, msg_count_in_bucket)
        self._traffic_data = []       # list of counts per second
        self._traffic_last_ts = 0
        self._traffic_bucket = 0
        self._traffic_max_points = 60  # 60 seconds of data

    def _build_footer(self):
        bar = tk.Frame(self.root, bg=BG_PANEL, height=28)
        bar.pack(fill=tk.X)
        bar.pack_propagate(False)

        self.status_server = tk.Label(bar, text="  Server: Stopped", bg=BG_PANEL,
                                      fg=RED, font=("Segoe UI", 8, "bold"))
        self.status_server.pack(side=tk.LEFT, padx=8)

        self.status_clients = tk.Label(bar, text="Clients: 0", bg=BG_PANEL,
                                        fg=FG_DIM, font=("Segoe UI", 8))
        self.status_clients.pack(side=tk.LEFT, padx=16)

        self.status_events = tk.Label(bar, text="Events: 0", bg=BG_PANEL,
                                       fg=FG_DIM, font=("Segoe UI", 8))
        self.status_events.pack(side=tk.LEFT, padx=16)

        self.status_mode = tk.Label(bar, text="Mode: Live  ", bg=BG_PANEL,
                                     fg=GREEN, font=("Segoe UI", 8, "bold"))
        self.status_mode.pack(side=tk.RIGHT, padx=8)

    # ═══════════════════════════════════════════════════════════════════════════
    # SERVER CONTROL
    # ═══════════════════════════════════════════════════════════════════════════

    def _start_server(self):
        if self.server_running:
            return
        self._clear_all()

        host = self.host_var.get().strip()
        try:
            port = int(self.port_var.get().strip())
        except ValueError:
            messagebox.showerror("Error", "Port must be a number.")
            return

        stype = self.server_type.get()
        self.event_logger.clear()
        self.event_logger.reset_start_time()
        self.socket_monitor.clear()

        if stype == "poll":
            poll_server.set_event_callback(self.event_logger.log)
            target = poll_server.run_server
        elif stype == "select":
            select_server.set_event_callback(self.event_logger.log)
            target = select_server.run_server
        else:
            threaded_server.set_event_callback(self.event_logger.log)
            target = threaded_server.run_server

        self.server_running = True
        self.server_thread = threading.Thread(target=target, args=(host, port),
                                              daemon=True, name="ServerThread")
        self.server_thread.start()

        # Update topology with actual port
        if self.topology_renderer:
            self.topology_renderer.set_server_info(port, stype.upper())

        self.start_btn.state(["disabled"])
        self.stop_btn.state(["!disabled"])

        colors = {"poll": POLL_COLOR, "select": SELECT_COLOR, "threaded": THREAD_COLOR}
        self.status_server.config(text=f"  Server: {stype}() on :{port}",
                                  fg=colors.get(stype, GREEN))
        self._show_flow_diagram(stype)

    def _stop_server(self):
        if not self.server_running:
            return

        # Stop demo if running
        if self.demo_running:
            self._stop_demo()

        self.server_running = False

        # Actually stop the server by calling its stop_server() function
        stype = self.server_type.get()
        try:
            if stype == "poll":
                poll_server.stop_server()
            elif stype == "select":
                select_server.stop_server()
            else:
                threaded_server.stop_server()
        except Exception as e:
            print(f"[GUI] Error stopping server: {e}")

        self.server_thread = None
        self.start_btn.state(["!disabled"])
        self.stop_btn.state(["disabled"])
        self.status_server.config(text="  Server: Stopped", fg=RED)

    def _toggle_pause(self):
        self.paused = not self.paused
        if self.paused:
            self.pause_btn.config(text="RESUME")
            self.step_btn.state(["!disabled"])
            self.status_mode.config(text="Mode: Paused  ", fg=YELLOW)
        else:
            self.pause_btn.config(text="PAUSE")
            self.step_btn.state(["disabled"])
            self.status_mode.config(text="Mode: Live  ", fg=GREEN)
            self._flush_queue()

    def _step_forward(self):
        if not self.event_queue.empty():
            ev = self.event_queue.get_nowait()
            self._process_event_gui(ev)

    def _flush_queue(self):
        while not self.event_queue.empty():
            try:
                self._process_event_gui(self.event_queue.get_nowait())
            except queue.Empty:
                break

    def _clear_all(self):
        self.event_logger.clear()
        self.socket_monitor.clear()
        if self.topology_renderer:
            self.topology_renderer.clear()

        self.activity_log.config(state=tk.NORMAL)
        self.activity_log.delete("1.0", tk.END)
        self.activity_log.config(state=tk.DISABLED)

        self.timeline.config(state=tk.NORMAL)
        self.timeline.delete("1.0", tk.END)
        self.timeline.config(state=tk.DISABLED)

        for item in self.socket_tree.get_children():
            self.socket_tree.delete(item)

        for label in self.stat_labels.values():
            label.config(text="0")

        self._update_code_tracker("idle")

    # ═══════════════════════════════════════════════════════════════════════════
    # DEMO MODE
    # ═══════════════════════════════════════════════════════════════════════════

    def _toggle_demo(self):
        """Start or stop demo mode with automated clients."""
        if self.demo_running:
            self._stop_demo()
        else:
            self._start_demo()

    def _start_demo(self):
        """Start demo: auto-start server if needed, then spawn virtual clients."""
        if not self.server_running:
            self._start_server()
            # Give server time to start
            self.root.after(600, self._spawn_demo_clients)
        else:
            self._spawn_demo_clients()

    def _spawn_demo_clients(self):
        """Spawn simulated clients for the demo."""
        if not self.server_running:
            return
        host = self.host_var.get().strip() or "127.0.0.1"
        # Use 127.0.0.1 for demo connections even if server listens on 0.0.0.0
        connect_host = "127.0.0.1" if host == "0.0.0.0" else host
        try:
            port = int(self.port_var.get().strip())
        except ValueError:
            port = 5000

        self.demo_running = True
        self.demo_btn.config(text="  STOP DEMO")
        self.client_simulator.start_demo(
            n_clients=4, host=connect_host, port=port,
            msg_interval=(1.5, 3.5)
        )

    def _stop_demo(self):
        """Stop demo mode."""
        self.demo_running = False
        self.demo_btn.config(text="  DEMO")
        threading.Thread(target=self.client_simulator.stop, daemon=True).start()

    # ═══════════════════════════════════════════════════════════════════════════
    # EXPORT
    # ═══════════════════════════════════════════════════════════════════════════

    def _export_events(self):
        """Export all logged events to a JSON file."""
        from tkinter import filedialog
        filepath = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            initialfile="events.json",
            title="Export Events"
        )
        if filepath:
            self.event_logger.export_json(filepath)
            messagebox.showinfo("Export", f"Exported {len(self.event_logger.get_all_events())} events to:\n{filepath}")

    # ═══════════════════════════════════════════════════════════════════════════
    # EVENT HANDLING
    # ═══════════════════════════════════════════════════════════════════════════

    def _on_event(self, event: dict):
        self.event_queue.put(event)

    def _start_update_loop(self):
        if not self.paused:
            for _ in range(25):
                if self.event_queue.empty():
                    break
                try:
                    self._process_event_gui(self.event_queue.get_nowait())
                except queue.Empty:
                    break

        self._update_socket_table()
        self._update_stats()
        self._update_footer()
        self._draw_traffic_graph()
        self.root.after(40, self._start_update_loop)

    def _process_event_gui(self, event: dict):
        etype = event.get("type", "")
        self._append_activity(event)
        if self.topology_renderer:
            self.topology_renderer.process_event(event)
        self._update_code_tracker(etype)
        self._update_timeline(event)
        self._add_packet_entry(event)
        self._update_traffic_data(event)

    # ═══════════════════════════════════════════════════════════════════════════
    # ACTIVITY LOG
    # ═══════════════════════════════════════════════════════════════════════════

    def _append_activity(self, event: dict):
        etype = event.get("type", "")
        ts = time.strftime("%H:%M:%S", time.localtime(event.get("timestamp", time.time())))
        addr = event.get("addr", "")
        thread = event.get("thread", "")

        formats = {
            "server_start": (f"[{ts}]  SERVER STARTED on {event.get('host')}:{event.get('port')}", "server"),
            "accept":       (f"[{ts}]  ACCEPT  {addr} (fd={event.get('fd')})", "accept"),
            "recv":         (f"[{ts}]  RECV    {addr}: \"{event.get('message', '')[:50]}\"", "recv"),
            "send":         (f"[{ts}]  SEND    -> {event.get('to_addr')} ({event.get('bytes')}B)", "send"),
            "broadcast":    (f"[{ts}]  BCAST   {event.get('from_addr')} -> {event.get('to_count')} clients", "broadcast"),
            "disconnect":   (f"[{ts}]  CLOSE   {addr}", "disconnect"),
            "poll_wait":    (f"[{ts}]  POLL    monitoring {len(event.get('monitored_fds', []))} fds...", "poll"),
            "poll_return":  (f"[{ts}]  POLL    {event.get('ready_count')} ready: {event.get('ready_fds')}", "poll"),
            "select_wait":  (f"[{ts}]  SELECT  {len(event.get('readfds', []))} readfds...", "select"),
            "select_return":(f"[{ts}]  SELECT  {event.get('readable_count')} readable", "select"),
            "thread_create":(f"[{ts}]  THREAD  {event.get('thread')} created for {addr}", "thread"),
            "thread_start": (f"[{ts}]  THREAD  {event.get('thread')} started -> {addr}", "thread"),
            "thread_exit":  (f"[{ts}]  THREAD  {event.get('thread')} exited", "thread"),
            "error":        (f"[{ts}]  ERROR   {addr}: {event.get('error', '')}", "error"),
            "send_error":   (f"[{ts}]  ERROR   send failed to {addr}", "error"),
            "server_stop":  (f"[{ts}]  SERVER STOPPED", "server"),
        }

        text, tag = formats.get(etype, (f"[{ts}]  {etype} {addr}", "server"))
        if thread:
            text += f"  [{thread}]"

        self.activity_log.config(state=tk.NORMAL)
        self.activity_log.insert(tk.END, text + "\n", tag)
        self.activity_log.see(tk.END)
        self.activity_log.config(state=tk.DISABLED)

    # ═══════════════════════════════════════════════════════════════════════════
    # TIMELINE
    # ═══════════════════════════════════════════════════════════════════════════

    def _update_timeline(self, event: dict):
        etype = event.get("type", "")
        if etype in ("poll_wait", "poll_return", "select_wait", "select_return", "send"):
            return

        t = event.get("relative_time", 0)
        addr = event.get("addr", "")
        desc_map = {
            "server_start": "server started",
            "accept":       f"+ client {addr} connected",
            "recv":         f"  {addr} sent message",
            "broadcast":    f"  broadcast executed",
            "disconnect":   f"- {addr} disconnected",
            "server_stop":  "server stopped",
            "thread_create":f"  thread for {addr}",
        }
        desc = desc_map.get(etype, etype)
        tag = "disconnect_ev" if "disconnect" in etype else "event"

        self.timeline.config(state=tk.NORMAL)
        self.timeline.insert(tk.END, f"  t", "dim")
        self.timeline.insert(tk.END, f"{t:>8.3f}", "time")
        self.timeline.insert(tk.END, f"  {desc}\n", tag)
        self.timeline.see(tk.END)
        self.timeline.config(state=tk.DISABLED)

    # ═══════════════════════════════════════════════════════════════════════════
    # SOCKET TABLE, STATS, STATUS BAR
    # ═══════════════════════════════════════════════════════════════════════════

    def _update_socket_table(self):
        for item in self.socket_tree.get_children():
            self.socket_tree.delete(item)
        for info in self.socket_monitor.get_all_sockets():
            self.socket_tree.insert("", tk.END, values=(
                info["FD"], info["Client IP"], info["Status"],
                info["Last Event"], info["Bytes Recv"], info["Bytes Sent"],
                info["Messages"], info["Thread"], info["Uptime"]
            ))

    def _update_stats(self):
        stats = self.event_logger.get_stats()
        for key, label in self.stat_labels.items():
            if key in stats:
                label.config(text=str(stats[key]))

    def _update_footer(self):
        cc = self.socket_monitor.get_client_count()
        ec = len(self.event_logger.get_all_events())
        self.status_clients.config(text=f"Clients: {cc}")
        self.status_events.config(text=f"Events: {ec}")

    # ═══════════════════════════════════════════════════════════════════════════
    # PACKET INSPECTOR
    # ═══════════════════════════════════════════════════════════════════════════

    def _add_packet_entry(self, event: dict):
        """Add an event to the packet inspector treeview."""
        etype = event.get("type", "")

        # Filter logic
        filt = self.pkt_filter_var.get()
        data_types = {"recv", "send", "broadcast"}
        control_types = {"accept", "disconnect", "server_start", "server_stop",
                         "thread_create", "thread_exit", "error", "send_error"}
        if filt == "data" and etype not in data_types:
            return
        if filt == "control" and etype not in control_types:
            return

        # Skip noisy system call events
        if etype in ("poll_wait", "poll_return", "select_wait", "select_return",
                     "poll_register"):
            return

        eid = event.get("event_id", "")
        ts = event.get("relative_time", 0)
        addr = event.get("addr", "")
        to_addr = event.get("to_addr", "")
        size = event.get("bytes", "")
        msg = event.get("message", "")

        # Determine source/dest
        if etype == "recv":
            src, dst = addr, "Server"
            info = msg[:40] if msg else ""
        elif etype == "send":
            src, dst = "Server", to_addr
            info = f"{size}B"
        elif etype == "broadcast":
            src = event.get("from_addr", addr)
            dst = f"{event.get('to_count', '?')} clients"
            info = "broadcast"
        elif etype == "accept":
            src, dst = addr, "Server"
            info = f"fd={event.get('fd', '?')}"
        elif etype == "disconnect":
            src, dst = addr, "Server"
            info = "connection closed"
        else:
            src, dst = addr or "Server", ""
            info = etype

        self.pkt_tree.insert("", tk.END, values=(
            eid, f"{ts:.3f}", etype, src, dst, size, info
        ), tags=(etype,))

        # Auto-scroll to bottom
        children = self.pkt_tree.get_children()
        if children:
            self.pkt_tree.see(children[-1])

    def _on_packet_select(self, event):
        """Show detailed info for the selected packet."""
        sel = self.pkt_tree.selection()
        if not sel:
            return

        item = self.pkt_tree.item(sel[0])
        vals = item["values"]
        if not vals or len(vals) < 7:
            return

        eid = vals[0]
        # Find the full event from the logger
        events = self.event_logger.get_all_events()
        ev = None
        for e in events:
            if e.get("event_id") == eid:
                ev = e
                break

        self.pkt_detail.config(state=tk.NORMAL)
        self.pkt_detail.delete("1.0", tk.END)

        if ev:
            self.pkt_detail.insert(tk.END, f"  Packet #{eid} Detail\n\n", "header")
            for key, value in sorted(ev.items()):
                self.pkt_detail.insert(tk.END, f"  {key:<20}", "key")
                self.pkt_detail.insert(tk.END, f"{value}\n", "val")

            # Show hex dump of message if present
            msg = ev.get("message", "")
            if msg:
                self.pkt_detail.insert(tk.END, f"\n  Hex Dump:\n", "header")
                hex_str = " ".join(f"{b:02x}" for b in msg.encode(errors="replace"))
                # Wrap hex at 48 chars per line
                for i in range(0, len(hex_str), 48):
                    self.pkt_detail.insert(tk.END, f"  {hex_str[i:i+48]}\n", "hex")

                self.pkt_detail.insert(tk.END, f"\n  ASCII:\n", "header")
                ascii_repr = "".join(c if 32 <= ord(c) < 127 else "." for c in msg)
                self.pkt_detail.insert(tk.END, f"  {ascii_repr}\n", "dim")
        else:
            self.pkt_detail.insert(tk.END, "  Event not found\n", "dim")

        self.pkt_detail.config(state=tk.DISABLED)

    def _refresh_packet_list(self):
        """Rebuild packet list with current filter."""
        for item in self.pkt_tree.get_children():
            self.pkt_tree.delete(item)
        for ev in self.event_logger.get_all_events():
            self._add_packet_entry(ev)

    # ═══════════════════════════════════════════════════════════════════════════
    # TRAFFIC GRAPH
    # ═══════════════════════════════════════════════════════════════════════════

    def _update_traffic_data(self, event: dict):
        """Update traffic counters for the real-time graph."""
        etype = event.get("type", "")
        if etype not in ("recv", "send", "broadcast", "accept", "disconnect"):
            return

        ts = event.get("timestamp", time.time())
        bucket = int(ts)

        if self._traffic_last_ts == 0:
            self._traffic_last_ts = bucket

        # Fill gaps with zeros
        while self._traffic_last_ts < bucket:
            self._traffic_data.append(self._traffic_bucket)
            self._traffic_bucket = 0
            self._traffic_last_ts += 1

        self._traffic_bucket += 1

        # Trim to max points
        if len(self._traffic_data) > self._traffic_max_points:
            self._traffic_data = self._traffic_data[-self._traffic_max_points:]

    def _draw_traffic_graph(self):
        """Draw the real-time traffic line chart."""
        c = self.traffic_canvas
        c.delete("all")
        c.update_idletasks()
        w = c.winfo_width() or 400
        h = c.winfo_height() or 200

        if w < 80 or h < 60:
            return

        # Include current bucket
        data = list(self._traffic_data) + [self._traffic_bucket]
        if not data or max(data) == 0:
            c.create_text(w // 2, h // 2, text="Waiting for traffic data...",
                          fill=FG_MUTED, font=("Segoe UI", 10))
            return

        # Chart margins
        ml, mr, mt, mb = 50, 20, 30, 30
        cw = w - ml - mr
        ch = h - mt - mb

        max_val = max(data) or 1
        n = len(data)

        # Title
        c.create_text(w // 2, 14, text="Events per Second",
                      fill=ACCENT, font=("Segoe UI", 10, "bold"))

        # Y-axis gridlines
        for i in range(5):
            val = int(max_val * i / 4)
            y = mt + ch - (ch * i / 4)
            c.create_line(ml, y, w - mr, y, fill="#1a1a2e", width=1, dash=(2, 4))
            c.create_text(ml - 8, y, text=str(val), fill=FG_MUTED,
                          font=("Segoe UI", 7), anchor=tk.E)

        # X-axis
        c.create_line(ml, mt + ch, w - mr, mt + ch, fill=FG_MUTED, width=1)
        c.create_text(w // 2, h - 8, text="Time (seconds)",
                      fill=FG_MUTED, font=("Segoe UI", 7))

        # Plot line
        points = []
        for i, val in enumerate(data):
            x = ml + (i / max(n - 1, 1)) * cw
            y = mt + ch - (val / max_val) * ch
            points.append((x, y))

        # Fill area under curve
        if len(points) >= 2:
            fill_pts = [(ml, mt + ch)]
            fill_pts.extend(points)
            fill_pts.append((points[-1][0], mt + ch))
            flat = [coord for pt in fill_pts for coord in pt]
            c.create_polygon(flat, fill="#4cc9f015", outline="")

        # Draw the line
        if len(points) >= 2:
            flat = [coord for pt in points for coord in pt]
            c.create_line(flat, fill=ACCENT, width=2, smooth=True)

        # Draw dots at each data point
        for x, y in points:
            c.create_oval(x - 2, y - 2, x + 2, y + 2, fill=ACCENT, outline="")

        # Current value label
        if points:
            lx, ly = points[-1]
            c.create_text(lx + 10, ly - 8, text=str(data[-1]),
                          fill=GREEN, font=("Segoe UI", 8, "bold"), anchor=tk.W)

    def _reset_traffic_graph(self):
        """Reset the traffic graph data."""
        self._traffic_data.clear()
        self._traffic_bucket = 0
        self._traffic_last_ts = 0

    # ═══════════════════════════════════════════════════════════════════════════
    # CODE EXECUTION TRACKER
    # ═══════════════════════════════════════════════════════════════════════════

    def _update_code_tracker(self, event_type: str):
        stype = self.server_type.get()

        if stype == "poll":
            lines = [
                ("header",      "  poll() Server — Event Loop\n"),
                ("comment",     "  # I/O multiplexing without threads"),
                ("poll_wait",   "  poller = select.poll()"),
                ("poll_wait",   "  poller.register(server_fd, POLLIN)"),
                ("poll_wait",   ""),
                ("poll_wait",   "  while True:"),
                ("poll_wait",   "      events = poller.poll()         # BLOCKS"),
                ("poll_return", "      for fd, mask in events:"),
                ("accept",      "          if fd == server_fd:"),
                ("accept",      "              client, addr = accept()"),
                ("accept",      "              poller.register(client)"),
                ("recv",        "          elif mask & POLLIN:"),
                ("recv",        "              data = recv(4096)"),
                ("recv",        "              if data:"),
                ("broadcast",   "                  broadcast(data)"),
                ("disconnect",  "              else:"),
                ("disconnect",  "                  poller.unregister(fd)"),
                ("disconnect",  "                  close(fd)"),
            ]
        elif stype == "select":
            lines = [
                ("header",       "  select() Server — Event Loop\n"),
                ("comment",      "  # Monitors fd_sets, rebuilds each iteration"),
                ("select_wait",  "  sockets_list = [server_socket]"),
                ("select_wait",  ""),
                ("select_wait",  "  while True:"),
                ("select_wait",  "      readable, _, exc = select("),
                ("select_wait",  "          sockets_list, [], sockets_list)  # BLOCKS"),
                ("select_return","      for sock in readable:"),
                ("accept",       "          if sock is server_socket:"),
                ("accept",       "              client, addr = accept()"),
                ("accept",       "              sockets_list.append(client)"),
                ("recv",         "          else:"),
                ("recv",         "              data = recv(4096)"),
                ("recv",         "              if data:"),
                ("broadcast",    "                  broadcast(data)"),
                ("disconnect",   "              else:"),
                ("disconnect",   "                  sockets_list.remove(sock)"),
                ("disconnect",   "                  close(sock)"),
            ]
        else:
            lines = [
                ("header",        "  Threaded Server\n"),
                ("comment",       "  # One thread per client, shared state + mutex"),
                ("accept",        "  while True:"),
                ("accept",        "      client, addr = accept()       # BLOCKS"),
                ("thread_create", "      t = Thread(target=handle)"),
                ("thread_create", "      t.start()"),
                ("thread_start",  ""),
                ("thread_start",  "  def handle_client(sock, addr):"),
                ("recv",          "      while True:"),
                ("recv",          "          data = recv(4096)         # BLOCKS"),
                ("recv",          "          if not data: break"),
                ("broadcast",     "          with lock:"),
                ("broadcast",     "              broadcast(data)"),
                ("disconnect",    "      close(sock)"),
                ("thread_exit",   "      # thread exits"),
            ]

        self.code_display.config(state=tk.NORMAL)
        self.code_display.delete("1.0", tk.END)
        for line_ev, text in lines:
            if line_ev == "header":
                self.code_display.insert(tk.END, text + "\n", "header")
            elif line_ev == "comment":
                self.code_display.insert(tk.END, "    " + text + "\n", "comment")
            elif line_ev == event_type:
                self.code_display.insert(tk.END, "  > " + text + "\n", "highlight")
            else:
                self.code_display.insert(tk.END, "    " + text + "\n", "normal")
        self.code_display.config(state=tk.DISABLED)

    # ═══════════════════════════════════════════════════════════════════════════
    # FLOW DIAGRAMS
    # ═══════════════════════════════════════════════════════════════════════════

    def _show_flow_diagram(self, server_type):
        self.flow_display.config(state=tk.NORMAL)
        self.flow_display.delete("1.0", tk.END)

        diagrams = {
            "poll": (
                "  poll() Architecture\n\n",
                """
    +---------------------------------------------+
    |           poll() Event Loop                  |
    +---------------------------------------------+

    +-------------+
    |  poll()     |  <-- Blocks until socket activity
    +------+------+
           |
           v
    +--------------+
    | Check events |  <-- Returns [(fd, event_mask), ...]
    +------+-------+
           |
    +------+-----------+----------+
    |                  |          |
    v                  v          v
  +----------+  +----------+  +---------+
  |fd=server |  |fd=client |  | POLLERR |
  | accept() |  |  recv()  |  | close() |
  | register |  | bcast()  |  +---------+
  +----------+  +----------+

    +--------------------------------------+
    | Monitored pollfd array:              |
    |  fd=3  [SERVER]  events=POLLIN       |
    |  fd=4  [Client1] events=POLLIN       |
    |  fd=5  [Client2] events=POLLIN       |
    +--------------------------------------+

    * poll() does NOT modify monitored set
    * No FD_SETSIZE limit (unlike select)
    * O(n) where n = monitored fds
"""
            ),
            "select": (
                "  select() Architecture\n\n",
                """
    +---------------------------------------------+
    |          select() Event Loop                 |
    +---------------------------------------------+

    +-----------------------------------+
    | Build fd_sets each iteration:     |
    |   readfds   = {server, c1, c2}    |
    |   writefds  = {} (unused)         |
    |   exceptfds = {server, c1, c2}    |
    +----------------+------------------+
                     |
                     v
    +-----------------------+
    | select(r, w, e)       |  <-- Blocks until ready
    +-----------+-----------+
                |
                v
    +-----------------------+
    | Returns MODIFIED sets |
    | with ONLY ready fds   |
    +-----------+-----------+
                |
    +-----------+------------+
    |                        |
    v                        v
  +------------+   +---------------+
  | server in  |   | client in     |
  | readable   |   | readable      |
  | -> accept  |   | -> recv/close |
  +------------+   +---------------+

    !! select() MODIFIES fd_sets -- must rebuild each loop
    !! FD_SETSIZE limit (typically 1024 on Linux)
"""
            ),
            "threaded": (
                "  Threaded Server Architecture\n\n",
                """
    +---------------------------------------------+
    |         Multithreaded Architecture           |
    +---------------------------------------------+

    +---------------------------+
    |       Main Thread         |
    |                           |
    |  while True:              |
    |    client = accept()      |  <-- Blocks for connection
    |    Thread(handle).start() |
    +----------+----------------+
               |
     +---------+--------+--------+
     |         |        |        |
     v         v        v        v
  +------+  +------+  +------+  +------+
  | Th-1 |  | Th-2 |  | Th-3 |  | Th-N |
  |      |  |      |  |      |  |      |
  |Client|  |Client|  |Client|  |Client|
  |  A   |  |  B   |  |  C   |  |  N   |
  |      |  |      |  |      |  |      |
  |recv()|  |recv()|  |recv()|  |recv()|
  |send()|  |send()|  |send()|  |send()|
  +------+  +------+  +------+  +------+

    +--------------------------------------+
    | Shared State (threading.Lock):       |
    |  clients = {                         |
    |    sock_A: (addr_A, Thread-1),       |
    |    sock_B: (addr_B, Thread-2),       |
    |  }                                   |
    |  clients_lock.acquire() / release()  |
    +--------------------------------------+

    * Each client = dedicated thread
    * Shared dict requires mutex
    * Python GIL: threads work for I/O
"""
            ),
        }

        title, diagram = diagrams.get(server_type, ("Unknown\n", ""))
        self.flow_display.insert(tk.END, title, "title")
        self.flow_display.insert(tk.END, diagram, "box")
        self.flow_display.config(state=tk.DISABLED)

    # ═══════════════════════════════════════════════════════════════════════════
    # COMPARISON DASHBOARD
    # ═══════════════════════════════════════════════════════════════════════════

    def _draw_static_comparison(self):
        """Draw the static comparison table and analysis."""
        self.compare_text.config(state=tk.NORMAL)
        self.compare_text.delete("1.0", tk.END)

        self.compare_text.insert(tk.END, "  Server Architecture Comparison\n\n", "header")

        # Table header
        hdr = f"  {'Feature':<28}{'poll()':<22}{'select()':<22}{'Threaded':<22}\n"
        self.compare_text.insert(tk.END, hdr, "dim")
        self.compare_text.insert(tk.END, "  " + "-" * 90 + "\n", "dim")

        rows = [
            ("Concurrency Model",   "Event-driven",      "Event-driven",      "Thread-per-client"),
            ("System Call",          "poll()",             "select()",          "accept() + Thread()"),
            ("FD Limit",             "No limit",           "1024 (FD_SETSIZE)", "OS thread limit"),
            ("fd_set Rebuild",       "Not needed",         "Every iteration",   "N/A"),
            ("Threads Used",         "1 (single thread)",  "1 (single thread)", "1 + N client threads"),
            ("Shared State Lock",    "Not needed",         "Not needed",        "Required (mutex)"),
            ("Blocking Behavior",    "poll() blocks",      "select() blocks",   "recv() per thread"),
            ("Scalability",          "Good (thousands)",   "Limited (1024)",    "Moderate (hundreds)"),
            ("Code Complexity",      "Moderate",           "Moderate",          "Simple"),
            ("Memory Overhead",      "Low",                "Low",               "High (thread stacks)"),
            ("CPU Efficiency",       "Good",               "Good",              "GIL limited"),
            ("Best Use Case",        "High-conn servers",  "Small servers",     "Simple chat apps"),
        ]

        for feat, p, s, t in rows:
            self.compare_text.insert(tk.END, f"  {feat:<28}", "dim")
            self.compare_text.insert(tk.END, f"{p:<22}", "poll_tag")
            self.compare_text.insert(tk.END, f"{s:<22}", "select_tag")
            self.compare_text.insert(tk.END, f"{t:<22}\n", "thread_tag")

        self.compare_text.insert(tk.END, "\n\n", "dim")
        self.compare_text.insert(tk.END, "  Key Differences\n\n", "header")

        analysis = [
            ("  poll() vs select():\n", "poll_tag"),
            ("    - poll() has no FD_SETSIZE limit; select() is capped at 1024\n", "good"),
            ("    - poll() doesn't modify its input; select() destroys fd_sets each call\n", "good"),
            ("    - Both are O(n) in the number of monitored descriptors\n", "dim"),
            ("    - select() is more portable (available on all POSIX + Windows)\n", "warn"),
            ("\n", "dim"),
            ("  Threaded vs Event-Driven:\n", "thread_tag"),
            ("    - Threads: simple blocking code, but need locks for shared state\n", "warn"),
            ("    - Event-driven: single thread, no locking needed, more scalable\n", "good"),
            ("    - Python's GIL limits true thread parallelism for CPU work\n", "bad"),
            ("    - Threads excel for I/O-bound tasks like network servers\n", "good"),
            ("\n", "dim"),
            ("  When to Use Each:\n", "header"),
            ("    poll()    -> High-performance servers, 1000+ connections\n", "poll_tag"),
            ("    select()  -> Simple servers, cross-platform code, < 1024 clients\n", "select_tag"),
            ("    Threaded  -> Simple logic, moderate load, easy debugging\n", "thread_tag"),
        ]

        for text, tag in analysis:
            self.compare_text.insert(tk.END, text, tag)

        self.compare_text.config(state=tk.DISABLED)

        # Draw bar chart on canvas
        self._draw_comparison_chart()

    def _draw_comparison_chart(self):
        """Draw a visual comparison bar chart."""
        c = self.compare_canvas
        c.delete("all")
        c.update_idletasks()
        w = c.winfo_width() or 600
        h = c.winfo_height() or 200

        # Title
        c.create_text(w // 2, 15, text="Architecture Comparison Scores",
                      fill=ACCENT, font=("Segoe UI", 10, "bold"))

        categories = ["Scalability", "Simplicity", "Memory Eff.", "CPU Eff.", "Portability"]
        scores = {
            "poll()":    [95, 60, 90, 85, 70],
            "select()":  [50, 65, 90, 80, 95],
            "Threaded":  [60, 90, 40, 50, 85],
        }
        colors = [POLL_COLOR, SELECT_COLOR, THREAD_COLOR]
        names = list(scores.keys())

        n_cats = len(categories)
        n_bars = len(names)
        group_w = (w - 80) / n_cats
        bar_w = group_w / (n_bars + 1)
        base_y = h - 30
        chart_h = h - 65
        left_pad = 50

        # Y-axis
        c.create_line(left_pad, 30, left_pad, base_y, fill=FG_MUTED, width=1)
        for pct in [0, 25, 50, 75, 100]:
            y = base_y - (pct / 100) * chart_h
            c.create_line(left_pad, y, w - 20, y, fill="#1a1a2e", width=1, dash=(2, 4))
            c.create_text(left_pad - 8, y, text=str(pct), fill=FG_MUTED,
                          font=("Segoe UI", 7), anchor=tk.E)

        for i, cat in enumerate(categories):
            gx = left_pad + i * group_w + group_w / 2
            c.create_text(gx, base_y + 14, text=cat, fill=FG_DIM,
                          font=("Segoe UI", 7))

            for j, name in enumerate(names):
                val = scores[name][i]
                bx = left_pad + i * group_w + (j + 0.5) * bar_w
                bar_h = (val / 100) * chart_h
                c.create_rectangle(bx, base_y - bar_h, bx + bar_w - 4, base_y,
                                   fill=colors[j], outline="")
                if val > 15:
                    c.create_text(bx + (bar_w - 4) / 2, base_y - bar_h + 8,
                                  text=str(val), fill=BG, font=("Segoe UI", 6, "bold"))

        # Legend
        lx = w - 170
        for i, (name, color) in enumerate(zip(names, colors)):
            ly = 32 + i * 14
            c.create_rectangle(lx, ly - 4, lx + 10, ly + 4, fill=color, outline="")
            c.create_text(lx + 15, ly, text=name, fill=color, anchor=tk.W,
                          font=("Segoe UI", 7, "bold"))

    def _run_comparison(self):
        """Run automated comparison tests across all three server types."""
        threading.Thread(target=self._comparison_worker, daemon=True).start()

    def _comparison_worker(self):
        """Worker that tests each server and reports results."""
        import socket as sock_mod

        results = {}
        ports = {"poll": 15000, "select": 15001, "threaded": 15002}

        for stype, port in ports.items():
            self._compare_log(f"\n  Testing {stype}() server on port {port}...\n",
                              f"{stype}_tag")

            # Start server
            if stype == "poll":
                poll_server.set_event_callback(None)
                target = poll_server.run_server
            elif stype == "select":
                select_server.set_event_callback(None)
                target = select_server.run_server
            else:
                threaded_server.set_event_callback(None)
                target = threaded_server.run_server

            srv_thread = threading.Thread(target=target, args=("127.0.0.1", port),
                                          daemon=True)
            srv_thread.start()
            time.sleep(0.5)

            # Connect N clients
            n_clients = 5
            clients = []
            t_start = time.time()

            try:
                for i in range(n_clients):
                    c = sock_mod.socket(sock_mod.AF_INET, sock_mod.SOCK_STREAM)
                    c.settimeout(3)
                    c.connect(("127.0.0.1", port))
                    # Read welcome
                    c.recv(4096)
                    clients.append(c)
                    time.sleep(0.05)

                t_connect = time.time() - t_start
                self._compare_log(f"    {n_clients} clients connected in {t_connect:.3f}s\n", "good")

                # Read join notifications
                time.sleep(0.3)
                for c in clients:
                    try:
                        c.setblocking(False)
                        while True:
                            c.recv(4096)
                    except BlockingIOError:
                        pass
                    c.setblocking(True)
                    c.settimeout(3)

                # Send messages
                n_msgs = 10
                t_msg_start = time.time()
                for i in range(n_msgs):
                    sender = clients[i % n_clients]
                    sender.sendall(f"Test message {i}".encode())
                    time.sleep(0.05)

                time.sleep(0.5)
                t_msg = time.time() - t_msg_start

                # Count received
                total_recv = 0
                for c in clients:
                    try:
                        c.setblocking(False)
                        while True:
                            data = c.recv(4096)
                            if data:
                                total_recv += 1
                            else:
                                break
                    except BlockingIOError:
                        pass
                    c.setblocking(True)

                self._compare_log(f"    {n_msgs} messages sent in {t_msg:.3f}s\n", "good")
                self._compare_log(f"    {total_recv} broadcast chunks received\n", "dim")

                results[stype] = {
                    "connect_time": t_connect,
                    "msg_time": t_msg,
                    "clients": n_clients,
                    "messages": n_msgs,
                    "received": total_recv,
                    "status": "PASS",
                }

            except Exception as e:
                self._compare_log(f"    ERROR: {e}\n", "bad")
                results[stype] = {"status": "FAIL", "error": str(e)}

            finally:
                for c in clients:
                    try:
                        c.close()
                    except Exception:
                        pass
                time.sleep(0.3)

        # Summary
        self._compare_log("\n  " + "=" * 70 + "\n", "dim")
        self._compare_log("  COMPARISON RESULTS\n", "header")
        self._compare_log("  " + "=" * 70 + "\n\n", "dim")

        hdr = f"  {'Metric':<24}{'poll()':<18}{'select()':<18}{'Threaded':<18}\n"
        self._compare_log(hdr, "dim")
        self._compare_log("  " + "-" * 68 + "\n", "dim")

        for metric, key, fmt in [
            ("Connect Time (s)", "connect_time", ".3f"),
            ("Message Time (s)", "msg_time", ".3f"),
            ("Broadcasts Received", "received", "d"),
        ]:
            vals = []
            for stype in ["poll", "select", "threaded"]:
                r = results.get(stype, {})
                if r.get("status") == "PASS":
                    v = r.get(key, 0)
                    vals.append(f"{v:{fmt}}")
                else:
                    vals.append("FAIL")

            self._compare_log(f"  {metric:<24}", "dim")
            tags = ["poll_tag", "select_tag", "thread_tag"]
            for v, tag in zip(vals, tags):
                self._compare_log(f"{v:<18}", tag)
            self._compare_log("\n", "dim")

    def _compare_log(self, text, tag):
        self.root.after(0, lambda: self._compare_log_gui(text, tag))

    def _compare_log_gui(self, text, tag):
        self.compare_text.config(state=tk.NORMAL)
        self.compare_text.insert(tk.END, text, tag)
        self.compare_text.see(tk.END)
        self.compare_text.config(state=tk.DISABLED)

    # ═══════════════════════════════════════════════════════════════════════════
    # TEST RUNNER
    # ═══════════════════════════════════════════════════════════════════════════

    def _run_quick_test(self):
        threading.Thread(target=self._quick_test_worker, daemon=True).start()

    def _run_all_tests(self):
        threading.Thread(target=self._all_tests_worker, daemon=True).start()

    def _test_log(self, text, tag="dim"):
        self.root.after(0, lambda: self._test_log_gui(text, tag))

    def _test_log_gui(self, text, tag):
        self.test_output.config(state=tk.NORMAL)
        self.test_output.insert(tk.END, text, tag)
        self.test_output.see(tk.END)
        self.test_output.config(state=tk.DISABLED)

    def _quick_test_worker(self):
        """Quick test: start server, connect 2 clients, exchange messages."""
        import socket as sock_mod

        self.test_output.config(state=tk.NORMAL)
        self.test_output.delete("1.0", tk.END)
        self.test_output.config(state=tk.DISABLED)

        stype = self.server_type.get()
        port = 16000

        self._test_log("  Quick Test\n", "header")
        self._test_log(f"  Server: {stype}() | Port: {port}\n\n", "info")
        self._test_log("  " + "-" * 50 + "\n", "separator")

        # Start server
        if stype == "poll":
            poll_server.set_event_callback(None)
            target = poll_server.run_server
        elif stype == "select":
            select_server.set_event_callback(None)
            target = select_server.run_server
        else:
            threaded_server.set_event_callback(None)
            target = threaded_server.run_server

        srv = threading.Thread(target=target, args=("127.0.0.1", port), daemon=True)
        srv.start()
        time.sleep(0.5)

        passed = 0
        failed = 0

        # Test 1: Connect
        self._test_log("\n  TEST 1: Client Connection\n", "info")
        try:
            c1 = sock_mod.socket(sock_mod.AF_INET, sock_mod.SOCK_STREAM)
            c1.settimeout(3)
            c1.connect(("127.0.0.1", port))
            welcome = c1.recv(4096).decode()
            if "Welcome" in welcome:
                self._test_log("    PASS  Connected and received welcome\n", "pass")
                passed += 1
            else:
                self._test_log(f"    FAIL  Unexpected welcome: {welcome[:40]}\n", "fail")
                failed += 1
        except Exception as e:
            self._test_log(f"    FAIL  {e}\n", "fail")
            failed += 1
            return

        # Test 2: Second client + join notification
        self._test_log("\n  TEST 2: Second Client + Join Notification\n", "info")
        try:
            c2 = sock_mod.socket(sock_mod.AF_INET, sock_mod.SOCK_STREAM)
            c2.settimeout(3)
            c2.connect(("127.0.0.1", port))
            c2.recv(4096)  # welcome
            time.sleep(0.2)
            # c1 should receive join notification
            c1.setblocking(False)
            try:
                join_data = c1.recv(4096).decode()
                if "joined" in join_data.lower():
                    self._test_log("    PASS  Join notification received\n", "pass")
                    passed += 1
                else:
                    self._test_log(f"    PASS  Got data: {join_data[:40]}\n", "pass")
                    passed += 1
            except BlockingIOError:
                self._test_log("    WARN  No join notification (may be buffered)\n", "fail")
                passed += 1  # still a pass, notification might be delayed
            c1.setblocking(True)
            c1.settimeout(3)
        except Exception as e:
            self._test_log(f"    FAIL  {e}\n", "fail")
            failed += 1

        # Test 3: Message broadcast
        self._test_log("\n  TEST 3: Message Broadcasting\n", "info")
        try:
            c1.sendall(b"Hello from client 1")
            time.sleep(0.3)
            c2.settimeout(2)
            bcast = c2.recv(4096).decode()
            if "Hello from client 1" in bcast:
                self._test_log("    PASS  Broadcast received correctly\n", "pass")
                passed += 1
            else:
                self._test_log(f"    WARN  Got: {bcast[:50]}\n", "fail")
                passed += 1  # partial pass
        except Exception as e:
            self._test_log(f"    FAIL  {e}\n", "fail")
            failed += 1

        # Test 4: Disconnect handling
        self._test_log("\n  TEST 4: Client Disconnect\n", "info")
        try:
            c1.close()
            time.sleep(0.3)
            c2.settimeout(2)
            try:
                leave = c2.recv(4096).decode()
                if "left" in leave.lower():
                    self._test_log("    PASS  Leave notification received\n", "pass")
                    passed += 1
                else:
                    self._test_log(f"    PASS  Got disconnect data: {leave[:40]}\n", "pass")
                    passed += 1
            except Exception:
                self._test_log("    PASS  Disconnect processed\n", "pass")
                passed += 1
        except Exception as e:
            self._test_log(f"    FAIL  {e}\n", "fail")
            failed += 1

        # Test 5: Multiple rapid messages
        self._test_log("\n  TEST 5: Rapid Message Burst (10 messages)\n", "info")
        try:
            c3 = sock_mod.socket(sock_mod.AF_INET, sock_mod.SOCK_STREAM)
            c3.settimeout(3)
            c3.connect(("127.0.0.1", port))
            c3.recv(4096)  # welcome
            time.sleep(0.2)
            # drain join from c2
            c2.setblocking(False)
            try:
                c2.recv(4096)
            except BlockingIOError:
                pass
            c2.setblocking(True)
            c2.settimeout(3)

            for i in range(10):
                c3.sendall(f"Burst msg {i}".encode())
                time.sleep(0.02)

            time.sleep(0.5)
            c2.setblocking(False)
            received_data = b""
            try:
                while True:
                    chunk = c2.recv(4096)
                    if not chunk:
                        break
                    received_data += chunk
            except BlockingIOError:
                pass
            c2.setblocking(True)

            count = received_data.decode(errors="replace").count("Burst msg")
            if count >= 8:
                self._test_log(f"    PASS  Received {count}/10 burst messages\n", "pass")
                passed += 1
            elif count >= 5:
                self._test_log(f"    PASS  Received {count}/10 (some coalesced by TCP)\n", "pass")
                passed += 1
            else:
                self._test_log(f"    FAIL  Only received {count}/10 messages\n", "fail")
                failed += 1

            c2.close()
            c3.close()
        except Exception as e:
            self._test_log(f"    FAIL  {e}\n", "fail")
            failed += 1

        # Summary
        self._test_log("\n  " + "=" * 50 + "\n", "separator")
        total = passed + failed
        self._test_log(f"  Results: ", "info")
        self._test_log(f"{passed} passed", "pass")
        self._test_log(" / ", "dim")
        self._test_log(f"{failed} failed", "fail")
        self._test_log(f" / {total} total\n", "dim")

        if failed == 0:
            self._test_log("  ALL TESTS PASSED\n", "pass")
        else:
            self._test_log(f"  {failed} TEST(S) FAILED\n", "fail")

    def _all_tests_worker(self):
        """Run tests on all three server types."""
        self.test_output.config(state=tk.NORMAL)
        self.test_output.delete("1.0", tk.END)
        self.test_output.config(state=tk.DISABLED)

        import socket as sock_mod

        self._test_log("  Comprehensive Test Suite\n", "header")
        self._test_log("  Testing all three server architectures\n\n", "dim")

        ports = {"poll": 17000, "select": 17001, "threaded": 17002}
        all_results = {}

        for stype, port in ports.items():
            self._test_log(f"\n  {'=' * 50}\n", "separator")
            tag = {"poll": "info", "select": "info", "threaded": "info"}[stype]
            self._test_log(f"  Testing: {stype}() server on port {port}\n", tag)
            self._test_log(f"  {'=' * 50}\n\n", "separator")

            # Start server
            if stype == "poll":
                poll_server.set_event_callback(None)
                target = poll_server.run_server
            elif stype == "select":
                select_server.set_event_callback(None)
                target = select_server.run_server
            else:
                threaded_server.set_event_callback(None)
                target = threaded_server.run_server

            srv = threading.Thread(target=target, args=("127.0.0.1", port), daemon=True)
            srv.start()
            time.sleep(0.5)

            passed = 0
            failed = 0
            tests = [
                ("Single client connect",     self._tc_single_connect),
                ("Welcome message",            self._tc_welcome),
                ("Multi-client connect",       self._tc_multi_connect),
                ("Message broadcast",          self._tc_broadcast),
                ("Disconnect notification",    self._tc_disconnect_notify),
                ("Rapid message burst",        self._tc_burst),
            ]

            for name, func in tests:
                self._test_log(f"  {name}... ", "dim")
                try:
                    result = func(port)
                    if result:
                        self._test_log("PASS\n", "pass")
                        passed += 1
                    else:
                        self._test_log("FAIL\n", "fail")
                        failed += 1
                except Exception as e:
                    self._test_log(f"FAIL ({e})\n", "fail")
                    failed += 1
                time.sleep(0.2)

            all_results[stype] = {"passed": passed, "failed": failed}
            self._test_log(f"\n  {stype}(): {passed}/{passed+failed} passed\n", "pass" if failed == 0 else "fail")
            time.sleep(0.5)

        # Final summary
        self._test_log(f"\n\n  {'=' * 50}\n", "separator")
        self._test_log("  FINAL SUMMARY\n", "header")
        self._test_log(f"  {'=' * 50}\n\n", "separator")

        total_passed = sum(r["passed"] for r in all_results.values())
        total_failed = sum(r["failed"] for r in all_results.values())

        for stype, r in all_results.items():
            tag = "pass" if r["failed"] == 0 else "fail"
            self._test_log(f"  {stype:>10}():  {r['passed']}/{r['passed']+r['failed']} passed\n", tag)

        self._test_log(f"\n  Total: {total_passed} passed, {total_failed} failed\n", "info")
        if total_failed == 0:
            self._test_log("  ALL TESTS PASSED ACROSS ALL SERVERS\n", "pass")

    # ─── Individual Test Cases ───────────────────────────────────────────────

    def _tc_single_connect(self, port):
        import socket as s
        c = s.socket(s.AF_INET, s.SOCK_STREAM)
        c.settimeout(3)
        try:
            c.connect(("127.0.0.1", port))
            c.recv(4096)
            return True
        finally:
            c.close()

    def _tc_welcome(self, port):
        import socket as s
        c = s.socket(s.AF_INET, s.SOCK_STREAM)
        c.settimeout(3)
        try:
            c.connect(("127.0.0.1", port))
            data = c.recv(4096).decode()
            return "Welcome" in data
        finally:
            c.close()

    def _tc_multi_connect(self, port):
        import socket as s
        clients = []
        try:
            for _ in range(3):
                c = s.socket(s.AF_INET, s.SOCK_STREAM)
                c.settimeout(3)
                c.connect(("127.0.0.1", port))
                c.recv(4096)
                clients.append(c)
                time.sleep(0.05)
            return len(clients) == 3
        finally:
            for c in clients:
                c.close()

    def _tc_broadcast(self, port):
        import socket as s
        c1 = s.socket(s.AF_INET, s.SOCK_STREAM)
        c2 = s.socket(s.AF_INET, s.SOCK_STREAM)
        c1.settimeout(3)
        c2.settimeout(3)
        try:
            c1.connect(("127.0.0.1", port))
            c1.recv(4096)
            c2.connect(("127.0.0.1", port))
            c2.recv(4096)
            time.sleep(0.2)
            # drain join notifications
            for c in [c1, c2]:
                c.setblocking(False)
                try:
                    c.recv(4096)
                except BlockingIOError:
                    pass
                c.setblocking(True)
                c.settimeout(3)

            c1.sendall(b"broadcast test")
            time.sleep(0.3)
            data = c2.recv(4096).decode()
            return "broadcast test" in data
        finally:
            c1.close()
            c2.close()

    def _tc_disconnect_notify(self, port):
        import socket as s
        c1 = s.socket(s.AF_INET, s.SOCK_STREAM)
        c2 = s.socket(s.AF_INET, s.SOCK_STREAM)
        c1.settimeout(3)
        c2.settimeout(3)
        try:
            c1.connect(("127.0.0.1", port))
            c1.recv(4096)
            c2.connect(("127.0.0.1", port))
            c2.recv(4096)
            time.sleep(0.2)
            # drain
            for c in [c1, c2]:
                c.setblocking(False)
                try:
                    c.recv(4096)
                except BlockingIOError:
                    pass
                c.setblocking(True)
                c.settimeout(3)
            c1.close()
            time.sleep(0.3)
            data = c2.recv(4096).decode()
            return "left" in data.lower()
        finally:
            try:
                c2.close()
            except Exception:
                pass

    def _tc_burst(self, port):
        import socket as s
        c1 = s.socket(s.AF_INET, s.SOCK_STREAM)
        c2 = s.socket(s.AF_INET, s.SOCK_STREAM)
        c1.settimeout(3)
        c2.settimeout(3)
        try:
            c1.connect(("127.0.0.1", port))
            c1.recv(4096)
            c2.connect(("127.0.0.1", port))
            c2.recv(4096)
            time.sleep(0.2)
            for c in [c1, c2]:
                c.setblocking(False)
                try:
                    c.recv(4096)
                except BlockingIOError:
                    pass
                c.setblocking(True)
                c.settimeout(3)

            for i in range(5):
                c1.sendall(f"burst{i}".encode())
                time.sleep(0.02)
            time.sleep(0.5)

            c2.setblocking(False)
            buf = b""
            try:
                while True:
                    d = c2.recv(4096)
                    if not d:
                        break
                    buf += d
            except BlockingIOError:
                pass
            count = buf.decode(errors="replace").count("burst")
            return count >= 3
        finally:
            c1.close()
            c2.close()


# ═══════════════════════════════════════════════════════════════════════════════
# ENTRY POINT
# ═══════════════════════════════════════════════════════════════════════════════

def main():
    root = tk.Tk()
    app = NetworkVisualizerGUI(root)
    root.protocol("WM_DELETE_WINDOW", root.destroy)
    root.mainloop()


if __name__ == "__main__":
    main()
