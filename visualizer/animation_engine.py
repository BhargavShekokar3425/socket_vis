#!/usr/bin/env python3
"""
===============================================================================
  Animation Engine — Smooth interpolated message flow animations
===============================================================================
  Provides frame-by-frame animation for message packets traveling between
  nodes on the topology canvas. Uses linear interpolation with easing
  functions for smooth, publication-quality visual effects.

  Features:
    - Smooth packet dot movement along connection lines
    - Easing functions (ease-in-out) for natural motion
    - Concurrent animation support (multiple packets in flight)
    - Auto-cleanup of finished animations
    - Configurable speed and appearance
===============================================================================
"""

import math
import tkinter as tk


# ─── Colors ──────────────────────────────────────────────────────────────────
PACKET_COLOR     = "#fb8500"
PACKET_GLOW      = "#ffd166"
BROADCAST_COLOR  = "#ef476f"
TRAIL_COLOR      = "#343a40"


def ease_in_out(t):
    """Smooth ease-in-out cubic: slow start, fast middle, slow end."""
    if t < 0.5:
        return 4 * t * t * t
    else:
        return 1 - pow(-2 * t + 2, 3) / 2


class PacketAnimation:
    """A single packet flying from point A to point B on the canvas."""

    def __init__(self, canvas, start, end, duration_ms=600,
                 color=PACKET_COLOR, label="MSG", on_complete=None):
        """
        Args:
            canvas:      Tkinter Canvas to draw on.
            start:       (x, y) starting position.
            end:         (x, y) ending position.
            duration_ms: Total animation duration in milliseconds.
            color:       Packet dot color.
            label:       Text label on the packet.
            on_complete: Optional callback when animation finishes.
        """
        self.canvas = canvas
        self.sx, self.sy = start
        self.ex, self.ey = end
        self.duration = duration_ms
        self.color = color
        self.label = label
        self.on_complete = on_complete

        self._elapsed = 0
        self._frame_ms = 16  # ~60 fps
        self._ids = []       # canvas item IDs for cleanup
        self._running = True

    def start(self):
        """Begin the animation."""
        self._tick()

    def _tick(self):
        """Single animation frame."""
        if not self._running:
            return

        # Clean previous frame
        for item_id in self._ids:
            try:
                self.canvas.delete(item_id)
            except tk.TclError:
                pass
        self._ids.clear()

        t = min(self._elapsed / self.duration, 1.0)
        eased = ease_in_out(t)

        # Interpolated position
        x = self.sx + (self.ex - self.sx) * eased
        y = self.sy + (self.ey - self.sy) * eased

        # Draw trail line (from start to current)
        trail = self.canvas.create_line(
            self.sx, self.sy, x, y,
            fill=TRAIL_COLOR, width=2, dash=(4, 4)
        )
        self._ids.append(trail)

        # Draw glow
        r_glow = 10
        glow = self.canvas.create_oval(
            x - r_glow, y - r_glow, x + r_glow, y + r_glow,
            fill="", outline=self.color, width=1, dash=(2, 2)
        )
        self._ids.append(glow)

        # Draw packet dot
        r = 6
        dot = self.canvas.create_oval(
            x - r, y - r, x + r, y + r,
            fill=self.color, outline=PACKET_GLOW, width=1
        )
        self._ids.append(dot)

        # Draw label
        lbl = self.canvas.create_text(
            x, y - 14, text=self.label,
            fill=self.color, font=("Segoe UI", 7, "bold")
        )
        self._ids.append(lbl)

        self._elapsed += self._frame_ms

        if t >= 1.0:
            # Animation complete — clean up after a brief flash
            self.canvas.after(150, self._cleanup)
        else:
            self.canvas.after(self._frame_ms, self._tick)

    def _cleanup(self):
        """Remove all canvas items for this animation."""
        for item_id in self._ids:
            try:
                self.canvas.delete(item_id)
            except tk.TclError:
                pass
        self._ids.clear()
        self._running = False
        if self.on_complete:
            self.on_complete()

    def cancel(self):
        """Cancel the animation."""
        self._running = False
        self._cleanup()


class AnimationEngine:
    """
    Manages all active animations on a topology canvas.

    Provides a high-level API for animating message flow:
      - animate_send(from_pos, to_pos)    → single packet
      - animate_broadcast(server, clients) → fan-out with stagger
      - clear()                           → cancel all active anims
    """

    def __init__(self, canvas: tk.Canvas):
        self.canvas = canvas
        self._active = []  # list of PacketAnimation objects

    def animate_send(self, start, end, label="MSG", color=PACKET_COLOR,
                     duration_ms=600):
        """Animate a single message packet."""
        if not start or not end:
            return

        def on_done():
            if anim in self._active:
                self._active.remove(anim)

        anim = PacketAnimation(
            self.canvas, start, end,
            duration_ms=duration_ms,
            color=color, label=label,
            on_complete=on_done
        )
        self._active.append(anim)
        anim.start()

    def animate_broadcast(self, server_pos, client_positions, stagger_ms=80):
        """
        Animate a broadcast: one packet from server to each client,
        staggered for visual clarity.
        """
        if not server_pos:
            return

        for i, cpos in enumerate(client_positions):
            if cpos:
                self.canvas.after(
                    i * stagger_ms,
                    lambda p=cpos: self.animate_send(
                        server_pos, p, label="BCAST",
                        color=BROADCAST_COLOR, duration_ms=500
                    )
                )

    def clear(self):
        """Cancel all active animations."""
        for anim in list(self._active):
            anim.cancel()
        self._active.clear()
