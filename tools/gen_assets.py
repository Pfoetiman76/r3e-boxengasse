#!/usr/bin/env python3
"""Erzeugt die App-Assets (assets/) fuer R3E Boxengasse — pure Standardbibliothek.

Die Original-PitBoss-PNGs sind Binärdateien und liegen nicht im Boxengasse-Repo;
dieses Skript erzeugt funktionsfähige Ersatz-Assets mit den gleichen Dateinamen,
die main.py/Spec/Installer erwarten:

  boxengasse_app_icon.png  (256 px, Fenster-/Taskleisten-Icon)
  boxengasse_app_icon.ico  (16-256, PNG-Einträge)
  boxengasse_header_logo.png (560x96, dunkler Chip mit Boxengasse-Balken-Design)

Design: dunkler Grund (#101013 wie PitBoss), PitBoss-Akzent Türkis (#00e5ff)
und die Zieleinfassung der Boxengasse als weißes Rechteck mit türkiser Linie.
Wer später die Original-PitBoss-Grafiken will, legt einfach gleichnamige
Dateien in assets/ — sie werden von der CI nicht überschrieben, wenn vorhanden.
"""

import math
import os
import struct
import zlib

BG = (16, 16, 19)
CYAN = (0, 229, 255)
WHITE = (236, 238, 242)
SS = 4


def _png(data, size):
    raw = b''.join(b'\x00' + data[y * size * 3:(y + 1) * size * 3] for y in range(size))

    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)

    return (b'\x89PNG\r\n\x1a\n'
            + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9))
            + chunk(b'IEND', b''))


def _icon_rgba(size):
    """App-Icon: abgerundeter dunkler Grund, weiße Boxen-Rahmenlinie, türkiser
    Doppelkeil (Einfahrt/Ausfahrt der Boxengasse), weiße Ziellinie."""
    S = size * SS
    R = int(S * 0.18)

    def in_bg(x, y):
        cx = min(max(x, R), S - R)
        cy = min(max(y, R), S - R)
        return math.hypot(x - cx, y - cy) <= R

    def px(x, y):
        if not in_bg(x, y):
            return None
        u = x / S
        v = y / S
        # Boxen-Rahmen (drei Seiten, offen nach unten)
        if 0.22 <= u <= 0.78 and (0.20 <= v <= 0.24 or 0.20 <= v <= 0.62 and (u <= 0.26 or u >= 0.74)):
            return WHITE
        # türkiser Keil: Einfahrt links, Ausfahrt rechts
        if 0.32 <= u <= 0.68 and 0.34 <= v <= 0.70:
            d1 = abs(u - (0.50 - (v - 0.34) * 0.35))
            d2 = abs(u - (0.50 + (v - 0.34) * 0.35))
            if min(d1, d2) <= 0.045:
                return CYAN
        # weiße Ziellinie
        if 0.24 <= u <= 0.76 and 0.80 <= v <= 0.86:
            return WHITE
        return BG

    buf = bytearray(S * S * 3)
    for y in range(S):
        for x in range(S):
            c = px(x + 0.5, y + 0.5) or (0, 0, 0)
            i = (y * S + x) * 3
            buf[i:i + 3] = bytes(c)
    out = bytearray(size * size * 3)
    n = SS * SS
    for y in range(size):
        for x in range(size):
            r = g = b = 0
            base = (y * SS) * S + x * SS
            for dy in range(SS):
                row = base + dy * S
                for dx in range(SS):
                    i = (row + dx) * 3
                    r += buf[i]; g += buf[i + 1]; b += buf[i + 2]
            i = (y * size + x) * 3
            out[i:i + 3] = bytes((r // n, g // n, b // n))
    return bytes(out)


def _header_png(w, h):
    """Header-Logo: dunkler Chip, türkiser Akzentbalken, weiße Ziellinie."""
    def px(x, y):
        u = x / w
        v = y / h
        if 0.06 <= u <= 0.94 and 0.18 <= v <= 0.82:  # Chip-Rand
            edge = (v <= 0.24 or v >= 0.76 or u <= 0.10 or u >= 0.90)
            if edge:
                return WHITE
        if 0.14 <= u <= 0.86 and 0.34 <= v <= 0.44:
            return CYAN
        if 0.14 <= u <= 0.86 and 0.52 <= v <= 0.64:
            return (168, 178, 192)
        return BG

    buf = bytearray(w * h * 3)
    for y in range(h):
        for x in range(w):
            i = (y * w + x) * 3
            buf[i:i + 3] = bytes(px(x, y))
    return bytes(buf)


def main():
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
    out = os.path.abspath(out)
    os.makedirs(out, exist_ok=True)

    def skip(name):
        # Original-Grafiken (falls vorhanden) werden nicht ueberschrieben
        return os.path.exists(os.path.join(out, name))

    if not skip("boxengasse_app_icon.png"):
        with open(os.path.join(out, "boxengasse_app_icon.png"), "wb") as f:
            f.write(_png(_icon_rgba(256), 256))
    sizes = [16, 24, 32, 48, 64, 128, 256]
    entries, data = b'', b''
    offset = 6 + 16 * len(sizes)
    for s in sizes:
        d = _png(_icon_rgba(s), s)
        w = 0 if s >= 256 else s
        entries += struct.pack('<BBBBHHII', w, w, 0, 0, 1, 32, len(d), offset)
        data += d
        offset += len(d)
    if not skip("boxengasse_app_icon.ico"):
        with open(os.path.join(out, "boxengasse_app_icon.ico"), "wb") as f:
            f.write(struct.pack('<HHH', 0, 1, len(sizes)) + entries + data)
    if not skip("boxengasse_header_logo.png"):
        with open(os.path.join(out, "boxengasse_header_logo.png"), "wb") as f:
            f.write(_png(_header_png(560, 96), 0) if False else _png_h(_header_png(560, 96), 560, 96))
    print("Assets in", out)


def _png_h(data, w, h):
    raw = b''.join(b'\x00' + data[y * w * 3:(y + 1) * w * 3] for y in range(h))

    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)

    return (b'\x89PNG\r\n\x1a\n'
            + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9))
            + chunk(b'IEND', b''))


if __name__ == "__main__":
    main()
