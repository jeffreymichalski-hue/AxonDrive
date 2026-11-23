#!/usr/bin/env python3
"""The Monitor's button icons (images/icon_*.png, 22 x 22, white glyphs on transparent, like the Move page's play / stop / save / clear):
pause, record, zoom_in, zoom_out, newest, rescan, cfg, save_test, auto_zoom; and the Move page's find_home, go_home, find_home_all, go_home_all (a magnifier
over a house, a runner toward a house; two houses for all). Drawn with Pillow at 4x and shrunk. Run from the repository root."""
import math
import os

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WHITE = (255, 255, 255, 255)


def draw(kind, size=22, S=4):
    n = size * S; k = n / 22.0
    im = Image.new("RGBA", (n, n), (255, 255, 255, 0)); d = ImageDraw.Draw(im)
    pt = lambda x, y: (x * k, y * k)
    lw = int(2.4 * k)
    if kind == "pause":                                     # two bars
        d.rectangle([pt(5, 5), pt(9, 17)], fill=WHITE); d.rectangle([pt(13, 5), pt(17, 17)], fill=WHITE)
    elif kind == "record":                                  # a disc
        d.ellipse([pt(5, 5), pt(17, 17)], fill=WHITE)
    elif kind in ("zoom_in", "zoom_out"):                   # a magnifier with + or -
        d.ellipse([pt(3, 3), pt(14, 14)], outline=WHITE, width=lw)
        d.line([pt(12.5, 12.5), pt(19, 19)], fill=WHITE, width=int(3 * k))
        d.line([pt(6, 8.5), pt(11, 8.5)], fill=WHITE, width=int(1.8 * k))
        if kind == "zoom_in":
            d.line([pt(8.5, 6), pt(8.5, 11)], fill=WHITE, width=int(1.8 * k))
    elif kind == "newest":                                  # a triangle to a bar: to the newest sample
        d.polygon([pt(4, 5), pt(4, 17), pt(14, 11)], fill=WHITE); d.rectangle([pt(15, 5), pt(18, 17)], fill=WHITE)
    elif kind == "rescan":                                  # two arrows chasing
        d.arc([pt(4, 4), pt(18, 18)], start=200, end=340, fill=WHITE, width=lw)
        d.arc([pt(4, 4), pt(18, 18)], start=20, end=160, fill=WHITE, width=lw)
        d.polygon([pt(19.5, 8), pt(13.5, 7), pt(17.5, 2.5)], fill=WHITE); d.polygon([pt(2.5, 14), pt(8.5, 15), pt(4.5, 19.5)], fill=WHITE)
    elif kind in ("find_home", "find_home_all", "go_home", "go_home_all"):   # a house (two: all) with a magnifier (find) or a runner (go)
        def house(cx, top, hw):
            d.polygon([pt(cx - hw, top + hw * 0.85), pt(cx, top), pt(cx + hw, top + hw * 0.85)], fill=WHITE)
            d.rectangle([pt(cx - hw * 0.7, top + hw * 0.85), pt(cx + hw * 0.7, top + hw * 1.85)], fill=WHITE)
            d.rectangle([pt(cx - hw * 0.22, top + hw * 1.15), pt(cx + hw * 0.22, top + hw * 1.85)], fill=(255, 255, 255, 0))
        if kind.endswith("_all"):
            house(12, 1.5, 4.6); house(17.5, 4, 4.6)
        else:
            house(15, 2, 6.5)
        if kind.startswith("find"):                         # the magnifier at the lower left, its lens open so the house shows through
            d.ellipse([pt(1.5, 9.5), pt(11, 19)], outline=WHITE, width=int(2.6 * k))
            d.line([pt(9.8, 17.8), pt(14, 22)], fill=WHITE, width=int(3 * k))
        else:                                               # the runner at the lower left, in stride toward the house
            w2 = int(2.3 * k)
            d.ellipse([pt(3.5, 7.5), pt(7, 11)], fill=WHITE)                                       # head
            d.line([pt(5.5, 11), pt(4.5, 16)], fill=WHITE, width=w2)                               # body
            d.line([pt(5.3, 12.5), pt(9, 11), pt(10.5, 13.5)], fill=WHITE, width=w2, joint="curve")  # front arm
            d.line([pt(5.3, 13), pt(1.5, 14)], fill=WHITE, width=w2)                                # back arm
            d.line([pt(4.5, 16), pt(8.5, 17.5), pt(9, 21.5)], fill=WHITE, width=w2, joint="curve")   # front leg
            d.line([pt(4.5, 16), pt(2, 19), pt(0.5, 21.5)], fill=WHITE, width=w2, joint="curve")     # back leg
    elif kind == "auto_zoom":                               # four corner arrows: fit the band to its data
        for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            cx, cy = 11 - sx * 8, 11 - sy * 8
            d.line([pt(cx, cy), pt(cx + sx * 5.5, cy + sy * 5.5)], fill=WHITE, width=int(2.2 * k))
            d.polygon([pt(cx, cy), pt(cx + sx * 4.5, cy), pt(cx, cy + sy * 4.5)], fill=WHITE)
        d.rectangle([pt(8.5, 8.5), pt(13.5, 13.5)], outline=WHITE, width=int(1.6 * k))
    elif kind == "save_test":                               # a test sheet with a tick: the selection written into the selected test
        d.rectangle([pt(4, 2), pt(18, 20)], outline=WHITE, width=lw)
        d.rectangle([pt(7.5, 1), pt(14.5, 4)], fill=WHITE)
        d.line([pt(7, 12), pt(10, 15.5), pt(15.5, 8)], fill=WHITE, width=int(2.4 * k), joint="curve")
    elif kind == "cfg":                                     # a gear
        for a in range(8):
            ang = math.radians(a * 45)
            d.line([pt(11 + 5 * math.cos(ang), 11 + 5 * math.sin(ang)), pt(11 + 9 * math.cos(ang), 11 + 9 * math.sin(ang))], fill=WHITE, width=int(3 * k))
        d.ellipse([pt(4.5, 4.5), pt(17.5, 17.5)], outline=WHITE, width=lw); d.ellipse([pt(8.5, 8.5), pt(13.5, 13.5)], fill=WHITE)
    return im.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    for kind in ("pause", "record", "zoom_in", "zoom_out", "newest", "rescan", "cfg", "save_test", "auto_zoom", "find_home", "go_home", "find_home_all", "go_home_all"):
        p = os.path.join(HERE, "images", "icon_%s.png" % kind)
        draw(kind).save(p); print("wrote", p)
