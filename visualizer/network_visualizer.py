#!/usr/bin/env python3
"""
Minimalist Socket Programming Visualizer
─────────────────────────────────────────
Shows live topology + architecture flow diagrams for poll/select/threaded servers.
Active architecture steps are highlighted in real-time as events occur.

Layout:
  ┌─ control bar ──────────────────────────────────────────────────┐
  │  ┌── Network Topology ──────────┐  ┌── Event Log ──────────┐  │
  │  │  server + client nodes       │  │  scrolling log         │  │
  │  │  animated packet dots        │  │  colour-coded events   │  │
  │  ├── Architecture Flow ─────────┤  │                        │  │
  │  │  Server Flow   │ Client Flow │  │                        │  │
  │  │  (active step highlighted)   │  │                        │  │
  │  └──────────────────────────────┘  └────────────────────────┘  │
  └── status bar ──────────────────────────────────────────────────┘

Animation: 1.2 s per packet (60 frames x 20 ms) — intentionally slow.
"""

import tkinter as tk
from tkinter import ttk
import threading
import socket
import time
import random
import math

# ─── Colours ─────────────────────────────────────────────────────────────────
BG        = "#1e1e2e"
PANEL_BG  = "#262637"
FG        = "#cdd6f4"
ACCENT    = "#89b4fa"
GREEN     = "#a6e3a1"
RED       = "#f38ba8"
ORANGE    = "#fab387"
YELLOW    = "#f9e2af"
TEAL      = "#94e2d5"
MAUVE     = "#cba6f7"
DIM       = "#585b70"
GLOW      = "#f5c2e7"

# ─── Animation config ───────────────────────────────────────────────────────
ANIM_FRAMES   = 60
ANIM_INTERVAL = 20
PACKET_RADIUS = 6
HIGHLIGHT_MS  = 1800      # how long a step stays highlighted

# ─── Demo messages ──────────────────────────────────────────────────────────
DEMO_MESSAGES = [
    "Hello everyone!",
    "TCP is reliable and ordered",
    "poll() doesn't modify its input",
    "select() rebuilds fd_sets each loop",
    "Threads need mutex locks",
    "SYN -> SYN-ACK -> ACK",
    "recv() copies kernel buf -> user space",
    "Broadcast = send to all except sender",
    "SO_REUSEADDR prevents bind errors",
    "Each client gets its own thread",
]

# ─── Architecture step definitions ──────────────────────────────────────────
# (step_id, label, sublabel, default_colour)
ARCH_STEPS = {
    "poll": [
        ("poll_wait",  "poll()",       "Block until event",    ACCENT),
        ("scan",       "Scan fds",     "for fd, mask in ...",  ACCENT),
        ("accept",     "accept()",     "Register new client",  GREEN),
        ("recv",       "recv()",       "Read client data",     ORANGE),
        ("broadcast",  "broadcast()",  "Send to all others",   MAUVE),
        ("close",      "close()",      "Unregister fd",        RED),
    ],
    "select": [
        ("build_fdsets","Build fd_sets","readfds, exceptfds",   TEAL),
        ("select_wait","select()",     "Block until ready",    TEAL),
        ("check",      "Check ready",  "Iterate readable",     YELLOW),
        ("accept",     "accept()",     "New connection",       GREEN),
        ("recv",       "recv()",       "Read client data",     ORANGE),
        ("broadcast",  "broadcast()",  "Send to others",       MAUVE),
        ("close",      "close()",      "Remove from list",     RED),
        ("rebuild",    "Rebuild sets", "select() modifies!",   TEAL),
    ],
    "threaded": [
        ("accept",     "accept()",     "Main thread waits",    GREEN),
        ("spawn",      "spawn Thread", "Thread(target=...)",   ACCENT),
        ("recv",       "recv()",       "Per-thread blocking",  ORANGE),
        ("lock",       "Lock()",       "Acquire mutex",        YELLOW),
        ("broadcast",  "broadcast()",  "Send to all others",   MAUVE),
        ("close",      "close()",      "Thread exits",         RED),
    ],
}

ARCH_NOTES = {
    "poll":     "No FD_SETSIZE limit  ·  Single-threaded  ·  O(n) scan",
    "select":   "Modifies fd_sets  ·  Must rebuild  ·  FD_SETSIZE=1024",
    "threaded": "One thread per client  ·  Needs Lock()  ·  ~8 MB/thread",
}

CLIENT_STEPS = [
    ("socket",   "socket()",   "Create TCP socket",  ACCENT),
    ("connect",  "connect()",  "TCP handshake",      GREEN),
    ("send",     "send()",     "Send message",       ORANGE),
    ("wait",     "wait...",    "Sleep interval",      DIM),
    ("close",    "close()",    "Disconnect",          RED),
]


class NetworkVisualizerGUI:
    """Minimalist socket programming visualizer with architecture flow diagrams."""

    def __init__(self, root):
        self.root = root
        self.root.title("Socket Visualizer")
        self.root.configure(bg=BG)
        self.root.geometry("1200x780")
        self.root.minsize(1000, 650)

        # state
        self.server_type = tk.StringVar(value="poll")
        self.host_var    = tk.StringVar(value="0.0.0.0")
        self.port_var    = tk.StringVar(value="5000")
        self.clients_var = tk.StringVar(value="3")

        self.server_running = False
        self.demo_running   = False
        self._server_thread = None
        self._demo_clients  = []
        self._stop_flag     = False

        # topology canvas state
        self._client_nodes = {}
        self._animations   = []
        self._cx = 0
        self._cy = 0

        # architecture canvas state
        self._server_step_items = {}   # step_id -> {rect, text, subtext, colour}
        self._client_step_items = {}
        self._highlight_timers  = []

        self._build_ui()

    # ─────────────────────────────────────────────────────────────────────
    #  UI layout
    # ─────────────────────────────────────────────────────────────────────
    def _build_ui(self):
        # ── control bar ──────────────────────────────────────────────────
        ctrl = tk.Frame(self.root, bg=PANEL_BG, padx=10, pady=8)
        ctrl.pack(fill="x")

        tk.Label(ctrl, text="Server:", bg=PANEL_BG, fg=FG,
                 font=("Segoe UI", 10)).pack(side="left", padx=(0, 4))
        for val, label in [("poll", "poll()"), ("select", "select()"),
                           ("threaded", "Threaded")]:
            tk.Radiobutton(ctrl, text=label, variable=self.server_type,
                           value=val, bg=PANEL_BG, fg=FG, selectcolor=BG,
                           activebackground=PANEL_BG, activeforeground=ACCENT,
                           font=("Segoe UI", 9)).pack(side="left", padx=2)

        ttk.Separator(ctrl, orient="vertical").pack(side="left", fill="y",
                                                    padx=8)

        tk.Label(ctrl, text="Port:", bg=PANEL_BG, fg=DIM,
                 font=("Segoe UI", 9)).pack(side="left")
        tk.Entry(ctrl, textvariable=self.port_var, width=6,
                 bg=BG, fg=FG, insertbackground=FG, relief="flat",
                 font=("Consolas", 10)).pack(side="left", padx=4)

        tk.Label(ctrl, text="Clients:", bg=PANEL_BG, fg=DIM,
                 font=("Segoe UI", 9)).pack(side="left", padx=(8, 0))
        tk.Entry(ctrl, textvariable=self.clients_var, width=4,
                 bg=BG, fg=FG, insertbackground=FG, relief="flat",
                 font=("Consolas", 10)).pack(side="left", padx=4)

        ttk.Separator(ctrl, orient="vertical").pack(side="left", fill="y",
                                                    padx=8)

        self.start_btn = tk.Button(
            ctrl, text="▶  Start Demo", bg=GREEN, fg="#1e1e2e",
            font=("Segoe UI", 10, "bold"), relief="flat", padx=12,
            command=self._toggle_demo)
        self.start_btn.pack(side="left", padx=4)

        self.stop_btn = tk.Button(
            ctrl, text="■  Stop", bg=RED, fg="#1e1e2e",
            font=("Segoe UI", 10, "bold"), relief="flat", padx=12,
            command=self._stop_all, state="disabled")
        self.stop_btn.pack(side="left", padx=4)

        # ── body (horizontal pane: left panels | right log) ─────────────
        body = tk.PanedWindow(self.root, orient="horizontal",
                              bg=BG, sashwidth=4, sashrelief="flat")
        body.pack(fill="both", expand=True, padx=6, pady=(0, 6))

        # LEFT: vertical split — topology on top, architecture on bottom
        left_pw = tk.PanedWindow(body, orient="vertical",
                                 bg=BG, sashwidth=4, sashrelief="flat")

        # -- topology canvas
        topo_frame = tk.Frame(left_pw, bg=PANEL_BG)
        tk.Label(topo_frame, text="  Network Topology", bg=PANEL_BG,
                 fg=DIM, font=("Segoe UI", 9), anchor="w").pack(fill="x")
        self.canvas = tk.Canvas(topo_frame, bg=BG, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        left_pw.add(topo_frame, stretch="always")

        # -- architecture canvas
        arch_frame = tk.Frame(left_pw, bg=PANEL_BG)
        tk.Label(arch_frame,
                 text="  Architecture Flow   (active step highlighted)",
                 bg=PANEL_BG, fg=DIM, font=("Segoe UI", 9),
                 anchor="w").pack(fill="x")
        self.arch_canvas = tk.Canvas(arch_frame, bg=BG,
                                     highlightthickness=0, height=260)
        self.arch_canvas.pack(fill="both", expand=True)
        left_pw.add(arch_frame, stretch="always")

        body.add(left_pw, stretch="always")

        # RIGHT: event log
        log_frame = tk.Frame(body, bg=PANEL_BG, width=360)
        tk.Label(log_frame, text="  Event Log", bg=PANEL_BG, fg=DIM,
                 font=("Segoe UI", 9), anchor="w").pack(fill="x")
        self.log_text = tk.Text(
            log_frame, bg=BG, fg=FG, wrap="word",
            font=("Consolas", 9), relief="flat", state="disabled",
            padx=8, pady=4)
        scroll = tk.Scrollbar(log_frame, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.log_text.pack(fill="both", expand=True)
        body.add(log_frame, stretch="never")

        # log colours
        for tag, colour in [("time", DIM), ("connect", GREEN),
                            ("message", ACCENT), ("send", ORANGE),
                            ("disconnect", RED), ("server", TEAL),
                            ("info", FG)]:
            self.log_text.tag_configure(tag, foreground=colour)

        # status bar
        self.status_var = tk.StringVar(
            value="Ready — choose a server type and click Start Demo")
        tk.Label(self.root, textvariable=self.status_var, bg=PANEL_BG,
                 fg=DIM, font=("Segoe UI", 9), anchor="w",
                 padx=8, pady=3).pack(fill="x")

    # ─────────────────────────────────────────────────────────────────────
    #  Logging (thread-safe)
    # ─────────────────────────────────────────────────────────────────────
    def _log(self, text, tag="info"):
        ts = time.strftime("%H:%M:%S")
        def _do():
            self.log_text.configure(state="normal")
            self.log_text.insert("end", f"[{ts}] ", "time")
            self.log_text.insert("end", text + "\n", tag)
            self.log_text.see("end")
            self.log_text.configure(state="disabled")
        self.root.after(0, _do)

    # ─────────────────────────────────────────────────────────────────────
    #  Canvas helper: rounded rectangle
    # ─────────────────────────────────────────────────────────────────────
    def _rrect(self, canvas, x1, y1, x2, y2, r=8, **kw):
        """Draw a rounded rectangle on canvas using smooth polygon."""
        pts = [x1+r, y1,  x2-r, y1,  x2, y1,  x2, y1+r,
               x2, y2-r,  x2, y2,  x2-r, y2,  x1+r, y2,
               x1, y2,  x1, y2-r,  x1, y1+r,  x1, y1]
        return canvas.create_polygon(pts, smooth=True, **kw)

    # ─────────────────────────────────────────────────────────────────────
    #  Topology drawing
    # ─────────────────────────────────────────────────────────────────────
    def _draw_topology(self):
        """Redraw server + all client nodes."""
        self.canvas.delete("all")
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        if w < 10:
            w, h = 600, 300
        self._cx, self._cy = w // 2, h // 2

        # server node
        r = 32
        self.canvas.create_oval(self._cx - r, self._cy - r,
                                self._cx + r, self._cy + r,
                                fill="#313244", outline=ACCENT, width=2)
        self.canvas.create_text(self._cx, self._cy - 7, text="SERVER",
                                fill=FG, font=("Segoe UI", 9, "bold"))
        self.canvas.create_text(self._cx, self._cy + 9,
                                text=f":{self.port_var.get()}", fill=DIM,
                                font=("Consolas", 8))
        self.canvas.create_text(self._cx, self._cy + r + 12,
                                text=f"({self.server_type.get()})",
                                fill=TEAL, font=("Segoe UI", 8))

        # client nodes
        addrs = list(self._client_nodes.keys())
        total = len(addrs)
        orbit = min(w, h) * 0.36
        for i, addr in enumerate(addrs):
            angle = (2 * math.pi * i / max(total, 1)) - math.pi / 2
            x = self._cx + orbit * math.cos(angle)
            y = self._cy + orbit * math.sin(angle)
            self._client_nodes[addr] = (x, y)
            self.canvas.create_line(self._cx, self._cy, x, y,
                                    fill=DIM, width=1, dash=(4, 4))
            cr = 22
            self.canvas.create_oval(x - cr, y - cr, x + cr, y + cr,
                                    fill="#313244", outline=GREEN, width=2)
            short = addr.split(":")[-1]
            self.canvas.create_text(x, y - 5, text=f"C{i+1}", fill=FG,
                                    font=("Segoe UI", 8, "bold"))
            self.canvas.create_text(x, y + 8, text=f":{short}", fill=DIM,
                                    font=("Consolas", 7))

    # ─────────────────────────────────────────────────────────────────────
    #  Architecture flow diagram
    # ─────────────────────────────────────────────────────────────────────
    def _draw_arch(self):
        """Draw server flow + client flow as a flowchart with boxes."""
        self.arch_canvas.delete("all")
        self._server_step_items.clear()
        self._client_step_items.clear()
        self.arch_canvas.update_idletasks()

        w = self.arch_canvas.winfo_width()
        h = self.arch_canvas.winfo_height()
        if w < 20:
            w, h = 700, 260

        stype = self.server_type.get()
        steps = ARCH_STEPS.get(stype, ARCH_STEPS["poll"])

        box_w = 130
        box_h = 34
        gap   = 10

        # ── Server flow (left portion) ──────────────────────────────────
        srv_cx = w * 0.28
        n = len(steps)
        total_h = n * box_h + (n - 1) * gap
        start_y = max(12, (h - total_h) / 2 + 10)

        # title + note
        self.arch_canvas.create_text(
            srv_cx, start_y - 24,
            text=f"Server  ({stype})",
            fill=FG, font=("Segoe UI", 10, "bold"))
        note = ARCH_NOTES.get(stype, "")
        self.arch_canvas.create_text(
            srv_cx, start_y - 10,
            text=note, fill=DIM, font=("Segoe UI", 7))

        for i, (sid, label, sub, colour) in enumerate(steps):
            y = start_y + i * (box_h + gap)
            x1 = srv_cx - box_w / 2
            x2 = srv_cx + box_w / 2

            rect = self._rrect(self.arch_canvas, x1, y, x2, y + box_h,
                               r=6, fill="#313244", outline=colour, width=1.5)
            txt = self.arch_canvas.create_text(
                srv_cx, y + box_h / 2 - 6,
                text=label, fill=FG, font=("Consolas", 9, "bold"))
            stxt = self.arch_canvas.create_text(
                srv_cx, y + box_h / 2 + 8,
                text=sub, fill=DIM, font=("Segoe UI", 7))

            self._server_step_items[sid] = {
                "rect": rect, "text": txt, "subtext": stxt,
                "colour": colour,
            }

            # arrow to next step
            if i < n - 1:
                ay = y + box_h + 1
                self.arch_canvas.create_line(
                    srv_cx, ay, srv_cx, ay + gap - 2,
                    fill=DIM, width=1.2, arrow="last",
                    arrowshape=(5, 6, 3))

        # loop-back arrow (bottom -> left margin -> top)
        if n > 0:
            bot_y = start_y + (n - 1) * (box_h + gap) + box_h + 3
            top_mid = start_y + box_h / 2
            lx = srv_cx - box_w / 2 - 16
            self.arch_canvas.create_line(
                srv_cx, bot_y,
                srv_cx, bot_y + 8,
                lx,     bot_y + 8,
                lx,     top_mid,
                srv_cx - box_w / 2 - 1, top_mid,
                fill=DIM, width=1, dash=(3, 3),
                arrow="last", arrowshape=(5, 6, 3))
            self.arch_canvas.create_text(
                lx - 2, (top_mid + bot_y) / 2,
                text="loop", fill=DIM, font=("Segoe UI", 7), angle=90)

        # ── divider ─────────────────────────────────────────────────────
        div_x = w * 0.56
        self.arch_canvas.create_line(
            div_x, 8, div_x, h - 8,
            fill=DIM, width=1, dash=(2, 4))

        # ── Client flow (right portion) ─────────────────────────────────
        cli_cx = w * 0.78
        cn = len(CLIENT_STEPS)
        cli_total_h = cn * box_h + (cn - 1) * gap
        cli_start = max(12, (h - cli_total_h) / 2 + 10)

        self.arch_canvas.create_text(
            cli_cx, cli_start - 24,
            text="Client", fill=FG, font=("Segoe UI", 10, "bold"))
        self.arch_canvas.create_text(
            cli_cx, cli_start - 10,
            text="Same flow for all three server types",
            fill=DIM, font=("Segoe UI", 7))

        for i, (sid, label, sub, colour) in enumerate(CLIENT_STEPS):
            y = cli_start + i * (box_h + gap)
            x1 = cli_cx - box_w / 2
            x2 = cli_cx + box_w / 2

            rect = self._rrect(self.arch_canvas, x1, y, x2, y + box_h,
                               r=6, fill="#313244", outline=colour, width=1.5)
            txt = self.arch_canvas.create_text(
                cli_cx, y + box_h / 2 - 6,
                text=label, fill=FG, font=("Consolas", 9, "bold"))
            stxt = self.arch_canvas.create_text(
                cli_cx, y + box_h / 2 + 8,
                text=sub, fill=DIM, font=("Segoe UI", 7))

            self._client_step_items[sid] = {
                "rect": rect, "text": txt, "subtext": stxt,
                "colour": colour,
            }

            if i < cn - 1:
                ay = y + box_h + 1
                self.arch_canvas.create_line(
                    cli_cx, ay, cli_cx, ay + gap - 2,
                    fill=DIM, width=1.2, arrow="last",
                    arrowshape=(5, 6, 3))

    # ─────────────────────────────────────────────────────────────────────
    #  Step highlighting
    # ─────────────────────────────────────────────────────────────────────
    def _highlight_server_step(self, step_id):
        """Glow a server architecture step for HIGHLIGHT_MS then revert."""
        items = self._server_step_items.get(step_id)
        if not items:
            return
        self.arch_canvas.itemconfigure(items["rect"],
                                       fill=items["colour"], outline=GLOW,
                                       width=2.5)
        self.arch_canvas.itemconfigure(items["text"], fill="#1e1e2e")
        t = self.root.after(HIGHLIGHT_MS,
                            lambda: self._unhighlight(items))
        self._highlight_timers.append(t)

    def _highlight_client_step(self, step_id):
        """Glow a client architecture step for HIGHLIGHT_MS then revert."""
        items = self._client_step_items.get(step_id)
        if not items:
            return
        self.arch_canvas.itemconfigure(items["rect"],
                                       fill=items["colour"], outline=GLOW,
                                       width=2.5)
        self.arch_canvas.itemconfigure(items["text"], fill="#1e1e2e")
        t = self.root.after(HIGHLIGHT_MS,
                            lambda: self._unhighlight(items))
        self._highlight_timers.append(t)

    def _unhighlight(self, items):
        """Revert a step box to its default colours."""
        try:
            self.arch_canvas.itemconfigure(items["rect"],
                                           fill="#313244",
                                           outline=items["colour"],
                                           width=1.5)
            self.arch_canvas.itemconfigure(items["text"], fill=FG)
        except tk.TclError:
            pass

    # ─────────────────────────────────────────────────────────────────────
    #  Packet animation — SLOW (1.2 s ease-in-out)
    # ─────────────────────────────────────────────────────────────────────
    def _animate_packet(self, src, dst, colour=ACCENT, label=""):
        dot = self.canvas.create_oval(0, 0, 0, 0, fill=colour, outline="")
        txt = None
        if label:
            txt = self.canvas.create_text(0, 0, text=label, fill=colour,
                                          font=("Consolas", 7))
        anim = {"dot": dot, "txt": txt,
                "x0": src[0], "y0": src[1],
                "x1": dst[0], "y1": dst[1],
                "frame": 0}
        self._animations.append(anim)
        self._tick(anim)

    def _tick(self, a):
        if a["frame"] > ANIM_FRAMES:
            self.canvas.delete(a["dot"])
            if a["txt"]:
                self.canvas.delete(a["txt"])
            if a in self._animations:
                self._animations.remove(a)
            return
        t = a["frame"] / ANIM_FRAMES
        t = t * t * (3 - 2 * t)          # smoothstep ease
        x = a["x0"] + (a["x1"] - a["x0"]) * t
        y = a["y0"] + (a["y1"] - a["y0"]) * t
        r = PACKET_RADIUS
        self.canvas.coords(a["dot"], x - r, y - r, x + r, y + r)
        if a["txt"]:
            self.canvas.coords(a["txt"], x, y - 12)
        a["frame"] += 1
        self.root.after(ANIM_INTERVAL, lambda: self._tick(a))

    # ─────────────────────────────────────────────────────────────────────
    #  Server management
    # ─────────────────────────────────────────────────────────────────────
    def _start_server(self):
        stype = self.server_type.get()
        host  = self.host_var.get()
        port  = int(self.port_var.get())

        if stype == "poll":
            from servers.poll_server import (run_server, set_event_callback,
                                             stop_server)
        elif stype == "select":
            from servers.select_server import (run_server, set_event_callback,
                                               stop_server)
        else:
            from servers.threaded_server import (run_server, set_event_callback,
                                                 stop_server)

        self._stop_server_fn = stop_server
        set_event_callback(self._on_event)

        self._server_thread = threading.Thread(target=run_server,
                                               args=(host, port), daemon=True)
        self._server_thread.start()
        self.server_running = True
        self._log(f"● Server started  [{stype}]  {host}:{port}", "server")
        self.status_var.set(
            f"Running: {stype}() server on {host}:{port}  |  "
            f"Animation: 1.2 s/packet (SLOW)")

        self.root.after(200, self._draw_topology)
        self.root.after(300, self._draw_arch)

    def _stop_server(self):
        if not self.server_running:
            return
        try:
            self._stop_server_fn()
        except Exception:
            pass
        self.server_running = False
        self._log("■ Server stopped", "disconnect")

    # ─────────────────────────────────────────────────────────────────────
    #  Event handler — maps server events to architecture highlights
    # ─────────────────────────────────────────────────────────────────────
    def _on_event(self, event):
        etype = event.get("type", "")

        # Architecture-only events (no topology change)
        if etype == "poll_wait":
            self.root.after(0, lambda: self._highlight_server_step("poll_wait"))
            return
        if etype == "poll_return":
            self.root.after(0, lambda: self._highlight_server_step("scan"))
            return
        if etype == "select_wait":
            self.root.after(0,
                lambda: self._highlight_server_step("build_fdsets"))
            self.root.after(200,
                lambda: self._highlight_server_step("select_wait"))
            return
        if etype == "select_return":
            self.root.after(0, lambda: self._highlight_server_step("check"))
            self.root.after(800,
                lambda: self._highlight_server_step("rebuild"))
            return
        if etype == "thread_start":
            self.root.after(0, lambda: self._highlight_server_step("spawn"))
            return

        # Standard events (topology + architecture)
        if etype == "accept":
            addr = event.get("addr", "?")
            fd   = event.get("fd", "?")
            self.root.after(0, lambda: self._evt_connect(addr, fd))
        elif etype == "recv":
            addr = event.get("addr", "?")
            msg  = event.get("message", "")
            self.root.after(0, lambda: self._evt_message(addr, msg))
        elif etype == "send":
            to_addr = event.get("to_addr", "?")
            self.root.after(0, lambda: self._evt_broadcast(to_addr))
        elif etype == "disconnect":
            addr = event.get("addr", "?")
            self.root.after(0, lambda: self._evt_disconnect(addr))

    def _evt_connect(self, addr, fd):
        self._client_nodes[addr] = (0, 0)
        self._draw_topology()
        self._log(f"  + Client connected: {addr}  (fd={fd})", "connect")
        # server side
        self._highlight_server_step("accept")
        if self.server_type.get() == "threaded":
            self.root.after(300, lambda: self._highlight_server_step("spawn"))
        # client side
        self._highlight_client_step("socket")
        self.root.after(400, lambda: self._highlight_client_step("connect"))

    def _evt_message(self, addr, msg):
        self._log(f"  < [{addr}]  {msg}", "message")
        # server side
        self._highlight_server_step("recv")
        # client side
        self._highlight_client_step("send")
        # topology animation
        src = self._client_nodes.get(addr)
        if src:
            self._animate_packet(src, (self._cx, self._cy),
                                 colour=ACCENT, label=msg[:14])

    def _evt_broadcast(self, to_addr):
        self._log(f"  > broadcast -> {to_addr}", "send")
        # server side
        if self.server_type.get() == "threaded":
            self._highlight_server_step("lock")
        self._highlight_server_step("broadcast")
        # topology animation
        dst = self._client_nodes.get(to_addr)
        if dst:
            self._animate_packet((self._cx, self._cy), dst, colour=ORANGE)

    def _evt_disconnect(self, addr):
        self._log(f"  x Disconnected: {addr}", "disconnect")
        # server + client side
        self._highlight_server_step("close")
        self._highlight_client_step("close")
        self._client_nodes.pop(addr, None)
        self.root.after(400, self._draw_topology)

    # ─────────────────────────────────────────────────────────────────────
    #  Demo mode
    # ─────────────────────────────────────────────────────────────────────
    def _toggle_demo(self):
        if self.demo_running:
            self._stop_all()
            return
        self.demo_running = True
        self._stop_flag = False
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self._start_server()
        n = int(self.clients_var.get())
        self.root.after(800, lambda: self._spawn_clients(n))

    def _spawn_clients(self, n):
        port = int(self.port_var.get())
        for i in range(n):
            self.root.after(i * 1200, lambda: self._run_client(port))

    def _run_client(self, port):
        if self._stop_flag:
            return
        def _loop():
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.connect(("127.0.0.1", port))
                self._demo_clients.append(s)
                n_msgs = random.randint(3, 6)
                for _ in range(n_msgs):
                    if self._stop_flag:
                        break
                    time.sleep(random.uniform(2.0, 4.0))
                    msg = random.choice(DEMO_MESSAGES)
                    try:
                        s.sendall((msg + "\n").encode())
                    except OSError:
                        break
                if not self._stop_flag:
                    time.sleep(random.uniform(2.0, 5.0))
                s.close()
            except Exception:
                pass
        threading.Thread(target=_loop, daemon=True).start()

    def _stop_all(self):
        self._stop_flag = True
        self.demo_running = False
        for s in self._demo_clients:
            try:
                s.close()
            except Exception:
                pass
        self._demo_clients.clear()
        self._stop_server()
        for t in self._highlight_timers:
            try:
                self.root.after_cancel(t)
            except Exception:
                pass
        self._highlight_timers.clear()
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self.status_var.set("Stopped — click Start Demo to run again")


# ─── Standalone launch ──────────────────────────────────────────────────────
def _stop_and_quit(root, app):
    app._stop_all()
    root.destroy()

if __name__ == "__main__":
    import sys, os
    sys.path.insert(0, os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))
    root = tk.Tk()
    app = NetworkVisualizerGUI(root)
    root.protocol("WM_DELETE_WINDOW", lambda: _stop_and_quit(root, app))
    root.mainloop()
