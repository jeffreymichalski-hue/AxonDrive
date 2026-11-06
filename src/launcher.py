"""AxonDrive launch screen - the picture and the layout, drawn with Pillow only (no Tk).

The window in launch_screen.py shows one image and asks this module two questions: what does the
screen look like for (size, page, menu open, hover), and what is under the mouse. Keeping the drawing
here means the whole screen can be rendered and checked without a display.

Look and feel follows QGroundControl: a dark translucent top bar with the logo button at the left,
a dark translucent menu panel with two columns of icon tiles, and the version under the tiles.
"""
import math
import os
import subprocess

from PIL import Image, ImageColor, ImageDraw, ImageFont

BAR_H = 66
MENU_ITEMS = [("work", "Work"), ("test", "Test"), ("analyze", "Analyze"), ("configure", "Configure"),
              ("settings", "Settings"), ("help", "Help"), ("close", "Close")]
COMING_SOON_PAGES = ("analyze", "settings", "help")          # plain pages; "work" has the Apollo picture

PANEL = (22, 24, 28, 214)
PANEL_EDGE = (255, 255, 255, 46)
BAR = (16, 18, 21, 208)
TILE = (255, 255, 255, 16)
TILE_HOVER = (255, 255, 255, 46)
TILE_EDGE = (255, 255, 255, 54)
TEXT = (236, 238, 240, 255)
MUTED = (186, 192, 198, 255)
ACCENT = (52, 168, 98, 255)
AMBER = (240, 160, 60, 255)

TILE_W, TILE_H, GAP, PAD = 144, 64, 8, 10
FOOTER_H = 70


def _root():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def asset(name):
    return os.path.join(_root(), "images", name)


# ------------------------------------------------------------------ fonts
_FONT_FILES = {False: ("OpenSans-Regular.ttf", "Ubuntu-R.ttf", "NotoSans-Regular.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"),
               True: ("OpenSans-Bold.ttf", "Ubuntu-B.ttf", "NotoSans-Bold.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf")}
_MONO_FILES = ("DejaVuSansMono.ttf", "UbuntuMono-R.ttf", "LiberationMono-Regular.ttf", "NotoSansMono-Regular.ttf")
_fonts = {}


def _mono(size):
    key = ("mono", int(size))
    if key not in _fonts:
        f = None
        for name in _MONO_FILES:
            try:
                f = ImageFont.truetype(name, int(size))
                break
            except OSError:
                continue
        _fonts[key] = f if f is not None else _font(size)
    return _fonts[key]


def _font(size, bold=False):
    key = (int(size), bool(bold))
    if key not in _fonts:
        f = None
        for name in _FONT_FILES[bool(bold)]:
            try:
                f = ImageFont.truetype(name, int(size))
                break
            except OSError:
                continue
        if f is None:
            try:
                f = ImageFont.load_default(size=int(size))
            except TypeError:                                  # Pillow older than 10.1
                f = ImageFont.load_default()
        _fonts[key] = f
    return _fonts[key]


def _text(img, xy, s, size, fill, bold=False, anchor="la"):
    d = ImageDraw.Draw(img, "RGBA")
    try:
        d.text(xy, s, font=_font(size, bold), fill=fill, anchor=anchor)
    except ValueError:                                         # a bitmap fallback font has no anchors
        d.text(xy, s, font=_font(size, bold), fill=fill)


def _text_width(s, size, bold=False):
    try:
        return int(_font(size, bold).getlength(s))
    except Exception:
        return len(s) * int(size * 0.6)


# ------------------------------------------------------------------ shapes
def _shape(img, rect, radius, fill=None, outline=None, width=1, ss=4):
    """Antialiased rounded rectangle composited onto img (RGBA)."""
    x0, y0, x1, y1 = [int(round(v)) for v in rect]
    x0, y0 = max(0, x0), max(0, y0)
    cw, ch = x1 - x0, y1 - y0
    if cw <= 0 or ch <= 0:
        return
    base = (fill or outline)[:3]
    tile = Image.new("RGBA", (cw * ss, ch * ss), base + (0,))     # same colour, zero alpha: no dark fringe when shrunk
    ImageDraw.Draw(tile).rounded_rectangle([0, 0, cw * ss - 1, ch * ss - 1], radius=radius * ss, fill=fill,
                                           outline=outline, width=width * ss if outline else 0)
    img.alpha_composite(tile.resize((cw, ch), Image.LANCZOS), (x0, y0))


_icons = {}


def _icon(kind, size=34, color=TEXT):
    """Line icon on a 100 x 100 grid, drawn at 4x and shrunk."""
    key = (kind, size, color)
    if key in _icons:
        return _icons[key]
    S = 4
    n = size * S
    k = n / 100.0
    im = Image.new("RGBA", (n, n), color[:3] + (0,))
    d = ImageDraw.Draw(im)
    lw = max(2, int(round(7 * k)))

    def pt(x, y):
        return (x * k, y * k)

    def dot(x, y, r):
        d.ellipse([(x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k], fill=color)

    def poly(*pts, closed=False):
        seq = [pt(pts[i], pts[i + 1]) for i in range(0, len(pts), 2)]
        if closed:
            seq.append(seq[0])
        d.line(seq, fill=color, width=lw, joint="curve")
        for p in seq:
            d.ellipse([p[0] - lw / 2, p[1] - lw / 2, p[0] + lw / 2, p[1] + lw / 2], fill=color)

    def rr(x0, y0, x1, y1, r):
        d.rounded_rectangle([x0 * k, y0 * k, x1 * k, y1 * k], radius=r * k, outline=color, width=lw)

    def ring(cx, cy, r):
        d.ellipse([(cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k], outline=color, width=lw)

    if kind == "work":                                  # a robot head on its shoulders
        rr(27, 10, 73, 54, 11)
        dot(41, 32, 4.5); dot(59, 32, 4.5)
        poly(50, 54, 50, 63)
        rr(12, 63, 88, 92, 13)
    elif kind == "test":                                # clipboard with a check
        rr(20, 18, 80, 92, 9)
        rr(36, 8, 64, 26, 6)
        poly(35, 58, 46, 70, 66, 45)
    elif kind == "analyze":                             # bar chart
        poly(15, 12, 15, 86, 90, 86)
        for x0, top in ((28, 56), (48, 38), (68, 22)):
            d.rectangle([x0 * k, top * k, (x0 + 13) * k, 78 * k], fill=color)
    elif kind == "configure":                           # gear
        for a in range(8):
            r0, r1, ang = 28, 41, math.radians(a * 45)
            p0 = pt(50 + r0 * math.cos(ang), 50 + r0 * math.sin(ang))
            p1 = pt(50 + r1 * math.cos(ang), 50 + r1 * math.sin(ang))
            d.line([p0, p1], fill=color, width=int(12 * k))
            dot(50 + r1 * math.cos(ang), 50 + r1 * math.sin(ang), 6)
        ring(50, 50, 28)
        ring(50, 50, 11)
    elif kind == "settings":                            # three sliders
        for y, kx in ((24, 36), (50, 66), (76, 46)):
            poly(14, y, kx - 12, y)
            poly(kx + 12, y, 86, y)
            ring(kx, y, 8)
    elif kind == "help":                                # circled question mark
        ring(50, 50, 40)
        try:
            d.text(pt(50, 53), "?", font=_font(int(62 * k), True), fill=color, anchor="mm")
        except ValueError:
            d.text(pt(40, 28), "?", font=_font(int(62 * k), True), fill=color)
    elif kind == "close":                               # an open door
        poly(22, 12, 60, 12, 60, 88, 22, 88, closed=True)
        poly(60, 12, 82, 22, 82, 78, 60, 88)
        dot(72, 50, 4)
    im = im.resize((size, size), Image.LANCZOS)
    _icons[key] = im
    return im


_logo = {}


def _logo_img(size):
    """The AxD icon trimmed to its drawing and fitted into size x size; None when the file is missing."""
    if size not in _logo:
        try:
            src = Image.open(asset("axd_icon_256.png")).convert("RGBA")
            box = src.split()[3].point(lambda v: 255 if v > 8 else 0).getbbox()
            src = src.crop(box) if box else src
            s = min(size / src.width, size / src.height)
            _logo[size] = src.resize((max(1, round(src.width * s)), max(1, round(src.height * s))), Image.LANCZOS)
        except Exception:
            _logo[size] = None
    return _logo[size]


# ------------------------------------------------------------------ backgrounds
_apollo = []
_bg_cache = {}


def _apollo_src():
    if not _apollo:
        try:
            _apollo.append(Image.open(asset("apollo.png")).convert("RGB"))
        except Exception:
            _apollo.append(None)
    return _apollo[0]


def _gradient(w, h, top=(34, 39, 46), bottom=(18, 20, 24)):
    g = Image.linear_gradient("L").resize((w, h))
    return Image.composite(Image.new("RGB", (w, h), bottom), Image.new("RGB", (w, h), top), g)


def _background(w, h, page):
    pic = page in ("home", "work", "configure", "test") and _apollo_src() is not None
    key = (w, h, pic)
    if key not in _bg_cache:
        if len(_bg_cache) > 4:
            _bg_cache.clear()
        if pic:
            src = _apollo_src()
            ah = h - BAR_H                                       # the picture fills the window below the top bar
            s = ah / src.height                                  # fit the height so both robots are always whole
            nw, nh = max(1, round(src.width * s)), ah
            pic_im = src.resize((nw, nh), Image.LANCZOS)
            if nw >= w:                                          # narrow window: crop the sides evenly
                left = (nw - w) // 2
                pic_im = pic_im.crop((left, 0, left + w, nh))
            else:                                                # wide window: stretch the picture's edge columns outwards
                full = Image.new("RGB", (w, nh))
                pl = (w - nw) // 2
                full.paste(pic_im, (pl, 0))
                if pl > 0:
                    full.paste(pic_im.crop((0, 0, 1, nh)).resize((pl, nh)), (0, 0))
                if w - nw - pl > 0:
                    full.paste(pic_im.crop((nw - 1, 0, nw, nh)).resize((w - nw - pl, nh)), (pl + nw, 0))
                pic_im = full
            im = Image.new("RGB", (w, h), pic_im.getpixel((w // 2, 0)))     # the strip under the bar takes the picture's top colour
            im.paste(pic_im, (0, BAR_H))
        else:
            im = _gradient(w, h)
        _bg_cache[key] = im.convert("RGBA")
    return _bg_cache[key]


# ------------------------------------------------------------------ layout and hit testing
def layout():
    """Rectangles in window pixels: the logo button, the menu panel and each menu tile."""
    rows = (len(MENU_ITEMS) + 1) // 2
    tiles = {}
    px, py = 10, BAR_H + 10
    for i, (key, _) in enumerate(MENU_ITEMS):
        c, r = i % 2, i // 2
        x0 = px + PAD + c * (TILE_W + GAP)
        y0 = py + PAD + r * (TILE_H + GAP)
        tiles[key] = (x0, y0, x0 + TILE_W, y0 + TILE_H)
    pw = PAD * 2 + TILE_W * 2 + GAP
    ph = PAD + rows * TILE_H + (rows - 1) * GAP + 8 + FOOTER_H
    return {"logo": (12, 11, 56, 55), "panel": (px, py, px + pw, py + ph), "tiles": tiles}


def _inside(x, y, r):
    return r[0] <= x < r[2] and r[1] <= y < r[3]


def hit_test(x, y, menu_open, w=0, h=0):
    """'logo', 'tile:<key>', 'panel' (the menu's padding and footer), and when the window size is given
    'estop' or 'status' (the bottom-right panel); None elsewhere."""
    lay = layout()
    if _inside(x, y, lay["logo"]):
        return "logo"
    if menu_open:
        for key, r in lay["tiles"].items():
            if _inside(x, y, r):
                return "tile:" + key
        if _inside(x, y, lay["panel"]):
            return "panel"
    if w and h:
        sl = status_layout(w, h)
        if _inside(x, y, sl["estop"]):
            return "estop"
        if _inside(x, y, sl["panel"]):
            return "status"
    return None


# ------------------------------------------------------------------ version line
_describe_cache = []


def build_description():
    """git describe of the project directory when it is a git checkout, else ''."""
    if not _describe_cache:
        out = ""
        try:
            r = subprocess.run(["git", "-C", _root(), "describe", "--tags", "--always", "--dirty"],
                               capture_output=True, text=True, timeout=1.5)
            if r.returncode == 0:
                out = r.stdout.strip()
        except Exception:
            pass
        _describe_cache.append(out)
    return _describe_cache[0]


def status_text(page):
    return {"home": "AxonDrive  -  click the logo to open the menu"}.get(page, dict(MENU_ITEMS).get(page, "AxonDrive"))


# ------------------------------------------------------------------ the picture
def _card(img, rect, title, title_size, sub_size, radius=12):
    _shape(img, rect, radius, fill=PANEL, outline=PANEL_EDGE)
    x0, y0, x1, y1 = rect
    cx = (x0 + x1) // 2
    cy = (y0 + y1) // 2
    _text(img, (cx, cy - sub_size * 0.55), title, title_size, TEXT, bold=True, anchor="mm")
    _text(img, (cx, cy + title_size * 0.62), "Coming soon", sub_size, MUTED, anchor="mm")


def render(w, h, page="home", menu_open=False, hover=None, simulate=False, version=None):
    """The whole screen as an RGB image of size (w, h)."""
    from . import __version__
    version = version or __version__
    w, h = max(int(w), 320), max(int(h), 240)
    img = _background(w, h, page).copy()

    # page content under the bar and the menu
    if page == "work":
        _card(img, (28, h - 28 - 120, 28 + 330, h - 28), "Work", 32, 20)
    elif page in COMING_SOON_PAGES:
        cw, ch = 460, 190
        _card(img, ((w - cw) // 2, (h - ch) // 2, (w + cw) // 2, (h + ch) // 2), dict(MENU_ITEMS)[page], 44, 24)

    # top bar with the logo button
    bar = Image.new("RGBA", (w, BAR_H), BAR)
    img.alpha_composite(bar, (0, 0))
    lay = layout()
    lx0, ly0, lx1, ly1 = lay["logo"]
    lit = menu_open or hover == "logo"
    _shape(img, lay["logo"], 9, fill=(36, 40, 45, 255), outline=ACCENT if lit else (255, 255, 255, 80), width=2 if lit else 1)
    lg = _logo_img(36)
    if lg is not None:
        img.alpha_composite(lg, (lx0 + (lx1 - lx0 - lg.width) // 2, ly0 + (ly1 - ly0 - lg.height) // 2))
    else:
        _text(img, ((lx0 + lx1) // 2, (ly0 + ly1) // 2), "AxD", 15, TEXT, bold=True, anchor="mm")
    _text(img, (72, BAR_H // 2), status_text(page), 19, (206, 210, 214, 255), anchor="lm")
    if simulate:
        label = "Simulator"
        tw = _text_width(label, 15, True)
        _shape(img, (w - 28 - tw - 12, 21, w - 16, 45), 12, outline=AMBER, width=1, fill=(240, 160, 60, 30))
        _text(img, (w - 22 - tw / 2 - 0, 33), label, 15, AMBER, bold=True, anchor="mm")

    # menu panel
    if menu_open:
        patch, pos = render_menu(img, hover, version)
        img.paste(patch.convert("RGBA"), pos)
    return img.convert("RGB")


def render_menu(base, hover=None, version=None, panel_alpha=None):
    """The menu panel drawn over the matching piece of base. Returns (patch RGB image, (x, y)) to place on the screen.
    panel_alpha: 0-255 opacity of the dark panel (default translucent; the launch window uses a nearly solid one so the
    panel looks the same over the picture and over an application window)."""
    from . import __version__
    version = version or __version__
    lay = layout()
    px0, py0, px1, py1 = lay["panel"]
    pw, ph = px1 - px0, py1 - py0
    fill = PANEL if panel_alpha is None else PANEL[:3] + (int(panel_alpha),)
    patch = base.crop((px0, py0, px1, py1)).convert("RGBA")
    _shape(patch, (0, 0, pw, ph), 9, fill=fill, outline=PANEL_EDGE)
    for key, label in MENU_ITEMS:
        r = tuple(v - o for v, o in zip(lay["tiles"][key], (px0, py0, px0, py0)))
        on = hover == "tile:" + key
        _shape(patch, r, 7, fill=TILE_HOVER if on else TILE, outline=ACCENT if on else TILE_EDGE, width=1)
        ic = _icon(key)
        patch.alpha_composite(ic, (r[0] + 14, r[1] + (TILE_H - ic.height) // 2))
        _text(patch, (r[0] + 14 + ic.width + 12, (r[1] + r[3]) // 2), label, 15, TEXT, anchor="lm")
    cx = pw // 2
    fy = ph - FOOTER_H + 6
    _text(patch, (cx, fy + 8), "AxonDrive Version", 12, MUTED, anchor="mm")
    _text(patch, (cx, fy + 26), "v%s" % version, 12, MUTED, anchor="mm")
    _text(patch, (cx, fy + 44), build_description() or "Apptronik Axon EtherCAT master", 12, MUTED, anchor="mm")
    return patch.convert("RGB"), (px0, py0)


# ------------------------------------------------------------------ bottom-right status panel (where QGroundControl has its compass)
STATUS_W, STATUS_H, STATUS_MARGIN = 470, 164, 16
ESTOP_RED, ESTOP_RED_HOVER = (201, 42, 42, 255), (160, 30, 30, 255)


def status_layout(w, h):
    x1, y1 = w - STATUS_MARGIN, h - STATUS_MARGIN
    x0, y0 = max(0, x1 - STATUS_W), max(BAR_H, y1 - STATUS_H)
    return {"panel": (x0, y0, x1, y1), "estop": (x1 - 14 - 150, y1 - 14 - 46, x1 - 14, y1 - 14)}


def default_status():
    """What the panel shows when there is no application behind it: no bus yet."""
    return {"state": ("no bus", None), "cycle": ("", None), "pos": "", "estop": ("ESTOP ?", None)}


def _rgb(c, default=TEXT):
    """A Tk label colour as an RGBA tuple for the dark panel: unset, black and dark grey (made for a light
    background) become the panel's text colour; the rest is lightened a little."""
    if not c:
        return default
    try:
        r, g, b = ImageColor.getrgb(str(c))[:3]
    except ValueError:
        return default
    if max(r, g, b) < 120 and max(r, g, b) - min(r, g, b) < 24:
        return default
    return tuple(int(v * 0.75 + 255 * 0.25) for v in (r, g, b)) + (255,)


def _fit(s, size, max_w, bold=False, mono=False):
    """s shortened with '...' until it fits max_w pixels."""
    f = _mono(size) if mono else _font(size, bold)
    try:
        if f.getlength(s) <= max_w:
            return s
        while len(s) > 4 and f.getlength(s + "...") > max_w:
            s = s[:-1]
    except Exception:
        pass
    return s + "..."


def render_status(base, w, h, snap=None, hover=None, panel_alpha=None):
    """The bottom-right panel drawn over the matching piece of base (the full screen image, RGB).
    Returns (patch RGB image, (x, y)) to place on the screen."""
    snap = snap or default_status()
    x0, y0, x1, y1 = status_layout(w, h)["panel"]
    pw, ph = x1 - x0, y1 - y0
    patch = base.crop((x0, y0, x1, y1)).convert("RGBA")
    _shape(patch, (0, 0, pw, ph), 12, fill=PANEL if panel_alpha is None else PANEL[:3] + (int(panel_alpha),), outline=PANEL_EDGE)
    state_t, state_c = snap.get("state", ("", None))
    cycle_t, cycle_c = snap.get("cycle", ("", None))
    pos_t = snap.get("pos") or ""
    est_t, est_c = snap.get("estop", ("ESTOP ?", None))
    inner = pw - 32
    _text(patch, (16, 24), _fit(state_t or "no bus", 14, inner, bold=True), 14, _rgb(state_c, MUTED), bold=True, anchor="lm")
    _text(patch, (16, 52), _fit(cycle_t or "cycles ---   wkc miss ---   cycle --- us", 13, inner), 13, _rgb(cycle_c), anchor="lm")
    _text(patch, (16, 78), _fit(pos_t or "abs ---   rel ---   delta ---", 12, inner, mono=True), 12, MUTED, anchor="lm")
    d = ImageDraw.Draw(patch, "RGBA")
    d.line([(16, 98), (pw - 16, 98)], fill=(255, 255, 255, 40), width=1)
    _text(patch, (16, ph - 14 - 23), est_t, 18, _rgb(est_c, MUTED), bold=True, anchor="lm")
    ex0, ey0, ex1, ey1 = (v - o for v, o in zip(status_layout(w, h)["estop"], (x0, y0, x0, y0)))
    _shape(patch, (ex0, ey0, ex1, ey1), 9, fill=ESTOP_RED_HOVER if hover == "estop" else ESTOP_RED)
    _text(patch, ((ex0 + ex1) // 2, (ey0 + ey1) // 2), "E-STOP", 19, (255, 255, 255, 255), bold=True, anchor="mm")
    return patch.convert("RGB"), (x0, y0)
