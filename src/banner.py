"""The banner at the top of every AxonDrive window: the logo, "AxonDrive <window>" and the running figure.

The two pictures (the logo with its version badge on the left, the running figure on the right) are cut out of images/axondrive_banner.png
(and its dark twin); the title between them is drawn here, in the same typeface, size and colour as the original "AxonDrive Test Suite",
so each window can name itself: Configure, Test, Analyze, Help, Simulator. Pillow only, no Tk, so it is tested headless
(simulation/test_banner.py).
"""
import os

from PIL import Image, ImageDraw

from . import launcher as L
from . import theme as T

PRODUCT = "AxonDrive"
BASE_W = 1400                         # the layout below is measured on the 1400 x 105 original
LOGO_X1, RUNNER_X0, TEXT_X, BASELINE, FONT_PX = 112, 1090, 125, 72, 56
TEXT_RGB = {True: (88, 182, 234), False: (5, 113, 174)}          # the title colour of the dark and of the standard banner
_cache = {}


def _root():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _source(dark):
    """The original banner for the theme (the standard one when the dark file is missing); None when no file is found."""
    for name in (("axondrive_banner_dark.png", "axondrive_banner.png") if dark else ("axondrive_banner_light.png", "axondrive_banner.png")):
        path = os.path.join(_root(), "images", name)
        if os.path.exists(path):
            try:
                return Image.open(path).convert("RGB"), name.endswith("_dark.png")
            except OSError:
                continue
    return None, dark


def render(title="Configure", dark=None):
    """The banner for a window: an RGB image 1400 px wide (the original's size), cached."""
    dark = T.is_dark() if dark is None else bool(dark)
    key = (title, dark)
    if key in _cache:
        return _cache[key]
    src, src_dark = _source(dark)
    if src is None:                                              # no picture files: a plain banner with the title only
        src, src_dark = Image.new("RGB", (BASE_W, 105), (27, 31, 35) if dark else (255, 255, 255)), dark
    k = src.width / float(BASE_W)
    bg = src.getpixel((src.width - 2, src.height // 2))
    im = Image.new("RGB", src.size, bg)
    im.paste(src.crop((0, 0, round(LOGO_X1 * k), src.height)), (0, 0))                                   # the logo and its badge
    im.paste(src.crop((round(RUNNER_X0 * k), 0, src.width, src.height)), (round(RUNNER_X0 * k), 0))      # the running figure
    text = "%s %s" % (PRODUCT, title)
    size = round(FONT_PX * k)
    font = L._font(size, True)
    room = (RUNNER_X0 - 20 - TEXT_X) * k
    while font.getlength(text) > room and size > 20:             # a long title shrinks rather than running into the figure
        size -= 2
        font = L._font(size, True)
    ImageDraw.Draw(im).text((round(TEXT_X * k), round(BASELINE * k)), text, font=font, fill=TEXT_RGB[dark], anchor="ls")
    _cache[key] = im
    return im
