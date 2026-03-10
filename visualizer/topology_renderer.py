#!/usr/bin/env python3
"""
Topology Renderer — Modern network topology on Tkinter Canvas.
Renders server node, client nodes in orbit, animated message arrows,
connection lines with state-based coloring, and an informative legend.
"""

import math
import tkinter as tk
from visualizer.animation_engine import AnimationEngine

# ─── Modern color palette ────────────────────────────────────────────────────
COL = {
    "bg":            "#0f0f1a",
    "grid":          "#1a1a2e",
    "surface":       "#16213e",
    "overlay":       "#1a1a40",
    "server":        "#4cc9f0",
    "server_ring":   "#4361ee",
    "client":        "#06d6a0",
    "client_glow":   "#06d6a0",
    "active":        "#f72585",
    "sending":       "#fb8500",
    "disconnected":  "#495057",
    "conn_line":     "#343a40",
    "conn_active":   "#4cc9f0",
    "msg_arrow":     "#fb8500",
    "bcast_arrow":   "#ef476f",
    "text":          "#e0e0e0",
    "text_dim":      "#868e96",
    "text_dark":     "#0f0f1a",
    "fd_badge":      "#ffd166",
    "badge_border":  "#e9c46a",
}

SERVER_R = 42
CLIENT_R = 26


class TopologyRenderer:
    """Renders real-time network topology with animated message flow."""

    def __init__(self, canvas: tk.Canvas):
        self.canvas = canvas
        self.server_pos = (0, 0)
        self.clients = {}       # addr -> {pos, state, fd}
        self.client_order = []  # stable ordering
        self._anims = []
        self._server_port = "5000"
        self._server_type = "TCP"
        self.canvas.configure(bg=COL["bg"], highlightthickness=0)
        self.canvas.bind("<Configure>", lambda e: self.redraw())
        self.anim_engine = AnimationEngine(canvas)

    # ─── Full Redraw ─────────────────────────────────────────────────────────

    def redraw(self):
        self.canvas.delete("all")
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        if w < 80 or h < 80:
            return
        self.server_pos = (w // 2, h // 2)
        self._layout(w, h)
        self._draw_bg(w, h)
        self._draw_connections()
        self._draw_server()
        self._draw_all_clients()
        self._draw_info(w, h)

    def _layout(self, w, h):
        """Place clients in a circle around the server."""
        n = len(self.client_order)
        if n == 0:
            return
        cx, cy = self.server_pos
        orbit = max(120, min(w, h) * 0.34)
        for i, addr in enumerate(self.client_order):
            a = (2 * math.pi * i / n) - math.pi / 2
            x = cx + orbit * math.cos(a)
            y = cy + orbit * math.sin(a)
            if addr in self.clients:
                self.clients[addr]["pos"] = (x, y)

    def _draw_bg(self, w, h):
        """Subtle hex-dot grid."""
        for x in range(20, w, 50):
            for y in range(20, h, 50):
                self.canvas.create_oval(x, y, x + 2, y + 2,
                                        fill=COL["grid"], outline="")

    # ─── Server Node ─────────────────────────────────────────────────────────

    def _draw_server(self):
        cx, cy = self.server_pos
        r = SERVER_R

        # Orbital rings
        for i, dash in enumerate([(6, 4), (4, 6), (2, 8)]):
            gr = r + 12 + i * 10
            self.canvas.create_oval(cx - gr, cy - gr, cx + gr, cy + gr,
                                    outline=COL["server_ring"], width=1, dash=dash)

        # Shadow
        self.canvas.create_oval(cx - r + 4, cy - r + 4, cx + r + 4, cy + r + 4,
                                fill="#080810", outline="")
        # Main disc
        self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r,
                                fill=COL["server"], outline="#7ad8f5", width=3)
        # Labels
        self.canvas.create_text(cx, cy - 8, text="SERVER",
                                fill=COL["text_dark"], font=("Segoe UI", 10, "bold"))
        self.canvas.create_text(cx, cy + 10, text=f"{self._server_type} :{self._server_port}",
                                fill="#1a3a5c", font=("Segoe UI", 7, "bold"))

        # Client count
        active = sum(1 for c in self.clients.values() if c["state"] != "CLOSED")
        total = len(self.clients)
        lbl = f"{active} active" + (f" / {total} total" if total != active else "")
        self.canvas.create_text(cx, cy + r + 20, text=lbl,
                                fill=COL["text_dim"], font=("Segoe UI", 8))

    # ─── Client Nodes ────────────────────────────────────────────────────────

    def _draw_all_clients(self):
        for addr in self.client_order:
            info = self.clients.get(addr)
            if not info:
                continue
            self._draw_client(addr, info)

    def _draw_client(self, addr, info):
        x, y = info["pos"]
        state = info["state"]
        fd = info["fd"]
        r = CLIENT_R

        palette = {
            "CONNECTED":  (COL["client"],      COL["client_glow"]),
            "MESSAGE":    (COL["active"],       "#f72585"),
            "RECEIVING":  (COL["active"],       "#f72585"),
            "SENDING":    (COL["sending"],      "#fb8500"),
            "CLOSED":     (COL["disconnected"], "#495057"),
        }
        fill, outline = palette.get(state, (COL["client"], COL["client_glow"]))

        # Glow ring for active
        if state != "CLOSED":
            self.canvas.create_oval(x - r - 6, y - r - 6, x + r + 6, y + r + 6,
                                    outline=outline, width=1, dash=(3, 3))
        # Shadow
        self.canvas.create_oval(x - r + 3, y - r + 3, x + r + 3, y + r + 3,
                                fill="#080810", outline="")
        # Disc
        self.canvas.create_oval(x - r, y - r, x + r, y + r,
                                fill=fill, outline=outline, width=2)

        # Port number inside
        port = addr.split(":")[-1] if ":" in addr else "?"
        txt_c = COL["text_dark"] if state != "CLOSED" else COL["text_dim"]
        self.canvas.create_text(x, y, text=f":{port}",
                                fill=txt_c, font=("Segoe UI", 9, "bold"))

        # FD badge top-left
        bw, bh = 28, 13
        bx, by = x - r, y - r - 6
        self.canvas.create_rectangle(bx, by - bh//2, bx + bw, by + bh//2,
                                     fill=COL["fd_badge"], outline=COL["badge_border"])
        self.canvas.create_text(bx + bw//2, by, text=f"fd={fd}",
                                fill=COL["text_dark"], font=("Segoe UI", 6, "bold"))

        # Status dot top-right
        dot_r = 5
        dx, dy = x + r - 4, y - r + 4
        dot_colors = {
            "CONNECTED": "#06d6a0", "CLOSED": "#ef476f",
            "MESSAGE": "#f72585", "RECEIVING": "#f72585", "SENDING": "#fb8500",
        }
        self.canvas.create_oval(dx - dot_r, dy - dot_r, dx + dot_r, dy + dot_r,
                                fill=dot_colors.get(state, "#06d6a0"), outline="")

        # Address + state below
        self.canvas.create_text(x, y + r + 10, text=addr,
                                fill=COL["text_dim"], font=("Segoe UI", 7))
        state_col = dot_colors.get(state, COL["text_dim"])
        self.canvas.create_text(x, y + r + 22, text=state,
                                fill=state_col, font=("Segoe UI", 7, "bold"))

    # ─── Connection Lines ────────────────────────────────────────────────────

    def _draw_connections(self):
        cx, cy = self.server_pos
        for addr in self.client_order:
            info = self.clients.get(addr)
            if not info:
                continue
            x, y = info["pos"]
            state = info["state"]
            if state == "CLOSED":
                self.canvas.create_line(cx, cy, x, y,
                                        fill=COL["disconnected"], width=1, dash=(4, 4))
            else:
                self.canvas.create_line(cx, cy, x, y,
                                        fill=COL["conn_line"], width=2)

    # ─── Info Panel ──────────────────────────────────────────────────────────

    def _draw_info(self, w, h):
        """Legend and stats in bottom-left."""
        pad = 12
        bx, by = pad, h - 110
        bw, bh = 160, 100
        # Panel bg
        self.canvas.create_rectangle(bx, by, bx + bw, by + bh,
                                     fill=COL["surface"], outline=COL["overlay"], width=1)
        self.canvas.create_text(bx + 8, by + 12, text="LEGEND", anchor=tk.W,
                                fill=COL["text"], font=("Segoe UI", 7, "bold"))
        items = [
            (COL["client"],      "Connected"),
            (COL["active"],      "Receiving / Message"),
            (COL["sending"],     "Sending"),
            (COL["disconnected"],"Disconnected"),
        ]
        for i, (c, label) in enumerate(items):
            yy = by + 28 + i * 16
            self.canvas.create_oval(bx + 12, yy - 4, bx + 20, yy + 4,
                                    fill=c, outline="")
            self.canvas.create_text(bx + 28, yy, text=label, anchor=tk.W,
                                    fill=COL["text_dim"], font=("Segoe UI", 7))

    # ─── Animation ───────────────────────────────────────────────────────────

    def animate_message(self, from_addr, to_addr):
        """Animate a smooth packet traveling between two nodes."""
        start = self._node_pos(from_addr)
        end = self._node_pos(to_addr)
        if not start or not end:
            return
        self.anim_engine.animate_send(start, end, label="MSG")

    def _node_pos(self, addr):
        if addr == "server":
            return self.server_pos
        info = self.clients.get(addr)
        return info["pos"] if info else None

    # ─── Public API ──────────────────────────────────────────────────────────

    def add_client(self, addr, fd):
        self.clients[addr] = {"pos": (0, 0), "state": "CONNECTED", "fd": fd}
        if addr not in self.client_order:
            self.client_order.append(addr)
        self.redraw()

    def remove_client(self, addr):
        if addr in self.clients:
            self.clients[addr]["state"] = "CLOSED"
        self.redraw()

    def set_client_state(self, addr, state):
        if addr in self.clients and self.clients[addr]["state"] != "CLOSED":
            self.clients[addr]["state"] = state
            self.redraw()

    def set_server_info(self, port, server_type="TCP"):
        """Update the server label with dynamic port and type."""
        self._server_port = str(port)
        self._server_type = server_type
        self.redraw()

    def process_event(self, event: dict):
        etype = event.get("type", "")
        addr = event.get("addr", "")
        if etype == "accept":
            self.add_client(addr, event.get("fd", "?"))
        elif etype == "disconnect":
            self.remove_client(addr)
        elif etype == "recv":
            self.set_client_state(addr, "MESSAGE")
            self.animate_message(addr, "server")
            self.canvas.after(1200, lambda a=addr: self.set_client_state(a, "CONNECTED"))
        elif etype == "send":
            self.animate_message("server", event.get("to_addr", ""))
        elif etype == "broadcast":
            from_a = event.get("from_addr", "")
            client_positions = []
            for ca in self.client_order:
                if ca != from_a and self.clients.get(ca, {}).get("state") != "CLOSED":
                    pos = self._node_pos(ca)
                    if pos:
                        client_positions.append(pos)
            self.anim_engine.animate_broadcast(self.server_pos, client_positions)

    def clear(self):
        self.clients.clear()
        self.client_order.clear()
        self.anim_engine.clear()
        self.canvas.delete("all")
