"""Draws Melophile's icon (src/melophile/assets/icon.png, 1024 px): a plum-to-coral rounded square with a
white pair of eighth notes. Drawn with shapes only, so it looks the same on every machine.

    uv run python scripts/make_icon.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage, QLinearGradient, QPainter, QPainterPath, QTransform  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "src" / "melophile" / "assets" / "icon.png"
S = 1024


# Note geometry, in pixels of the 1024 px icon
HEAD_RX, HEAD_RY, HEAD_TILT = 82, 58, -24  # note heads: tilted ellipses
GAP = 300  # distance between the two note heads
RISE = 48  # the right note head sits this much higher than the left
STEM_W = 32
STEM_H = 330  # from the left note head's right edge up to the top of the beam
BEAM_H = 74
NUDGE_LEFT = 30  # the stems sit right of the figure's middle, so move it a little left to look centered


def head_path() -> QPainterPath:
    """A tilted note head centered on (0, 0)."""
    head = QPainterPath()
    head.addEllipse(QPointF(0, 0), HEAD_RX, HEAD_RY)
    return QTransform().rotate(HEAD_TILT).map(head)


def rightmost_point(path: QPainterPath) -> QPointF:
    """The point where a stem meets a head: the head's right edge, where its outline is vertical."""
    best = QPointF(-1e9, 0)
    for i in range(3600):
        pt = path.pointAtPercent(i / 3600)
        if pt.x() > best.x():
            best = pt
    return best


def beamed_notes() -> QPainterPath:
    head = head_path()
    edge = rightmost_point(head)
    heads = [(0.0, 0.0), (GAP, -RISE)]
    # each stem's right edge touches its head's right edge; the beam's top runs across both stem tops
    stem_x = [cx + edge.x() - STEM_W for cx, _ in heads]
    attach_y = [cy + edge.y() for _, cy in heads]
    beam_left, beam_right = stem_x[0], stem_x[1] + STEM_W
    top_left = attach_y[0] - STEM_H
    top_right = top_left - RISE  # the beam rises with the notes, so both stems are the same length
    slope = (top_right - top_left) / (beam_right - beam_left)

    def beam_top(x: float) -> float:
        return top_left + slope * (x - beam_left)

    notes = QPainterPath()
    notes.setFillRule(Qt.FillRule.WindingFill)
    for (cx, cy), sx, ay in zip(heads, stem_x, attach_y):
        notes.addPath(head.translated(cx, cy))
        # the stem's top sits on the beam's top edge at its left side, so no corner pokes out
        top = beam_top(sx)
        notes.addRect(QRectF(sx, top, STEM_W, ay - top))
    beam = QPainterPath()
    beam.moveTo(beam_left, top_left)
    beam.lineTo(beam_right, top_right)
    beam.lineTo(beam_right, top_right + BEAM_H)
    beam.lineTo(beam_left, top_left + BEAM_H)
    beam.closeSubpath()
    notes.addPath(beam)
    return notes.simplified()


def main() -> int:
    QGuiApplication.instance() or QGuiApplication(sys.argv)
    img = QImage(S, S, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    # macOS icon grid: the shape fills 824 of 1024 px, centered
    m = 100
    body = QRectF(m, m, S - 2 * m, S - 2 * m)
    g = QLinearGradient(body.topLeft(), body.bottomRight())
    g.setColorAt(0.0, QColor("#5b2a86"))
    g.setColorAt(0.55, QColor("#8b3f8f"))
    g.setColorAt(1.0, QColor("#f2795b"))
    shape = QPainterPath()
    shape.addRoundedRect(body, 185, 185)
    p.fillPath(shape, g)

    # a soft highlight across the top
    hi = QLinearGradient(QPointF(0, m), QPointF(0, S / 2))
    hi.setColorAt(0, QColor(255, 255, 255, 46))
    hi.setColorAt(1, QColor(255, 255, 255, 0))
    p.fillPath(shape, hi)

    # two beamed eighth notes, drawn on a grid so every edge lines up, then centered on the tile
    notes = beamed_notes()
    box = notes.boundingRect()
    notes.translate(S / 2 - box.center().x() - NUDGE_LEFT, S / 2 - box.center().y())
    p.fillPath(notes, QColor("#ffffff"))
    p.end()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(OUT))
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
