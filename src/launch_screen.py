"""AxonDrive launch screen and its floating application window.

The launch screen is the frame: a backdrop (Apollo picture, top bar with the logo button) that fills the
application window. The application itself (Configure and Test) lives in a FloatingWindow inside that frame:
it opens fitted to the frame and can be moved by its title bar and resized by its edges and corners, always
inside the frame. The menu panel and the status panel (cycle, WKC, position, ESTOP, E-STOP) are separate small
widgets so they stay above the window. The application keeps running whichever page is showing, so an open
bus stays open.

The pictures are drawn by launcher.py (Pillow) and the window geometry is in winframe.py; this file is the
Tk glue: widgets, mouse and keys.
"""
import tkinter as tk

from PIL import ImageTk          # an ImportError here makes the application open without a launch screen

from . import launcher as L
from . import theme as T
from . import winframe as W

COMING_SOON = ("work", "analyze", "settings", "help")
TITLES = {"configure": "Configure", "test": "Test"}
POLL_MS = 250
GRIP, CORNER, TITLE_H = 5, 14, 32
MIN_W, MIN_H = 960, 680


class FloatingWindow(tk.Frame):
    """A window inside its parent: title bar to move, edges and corners to resize, Fit and Home buttons.
    The application's widgets are built in .body."""

    def __init__(self, parent, bounds, on_home):
        super().__init__(parent, bg=T.EDGE, bd=0, highlightthickness=0)
        self._bounds = bounds                              # callable: (x0, y0, x1, y1) the window may use
        self.rect = (12, L.BAR_H + 12, 1000, 700)
        self.fitted = True
        self._drag = None
        self.bar = tk.Frame(self, bg=T.TITLE_BG, height=TITLE_H, bd=0, highlightthickness=0, cursor="fleur")
        self.bar.pack(fill="x", padx=GRIP, pady=(GRIP, 0))
        self.bar.pack_propagate(False)
        self.lbl_title = tk.Label(self.bar, text="", bg=T.TITLE_BG, fg=T.TEXT, font=("TkDefaultFont", 11, "bold"), cursor="fleur")
        self.lbl_title.pack(side="left", padx=10)
        self._bar_button("Home", on_home)
        self._bar_button("Fit", self.fit)
        self.body = tk.Frame(self, bg=T.BG, bd=0, highlightthickness=0)
        self.body.pack(fill="both", expand=True, padx=GRIP, pady=(0, GRIP))
        for w in (self.bar, self.lbl_title):
            w.bind("<ButtonPress-1>", lambda e: self._start("move", e))
            w.bind("<B1-Motion>", self._motion)
            w.bind("<ButtonRelease-1>", self._end)
            w.bind("<Double-Button-1>", lambda e: self.fit())
        specs = {
            "n": dict(relx=0, rely=0, x=CORNER, y=0, relwidth=1, width=-2 * CORNER, height=GRIP),
            "s": dict(relx=0, rely=1, x=CORNER, y=-GRIP, relwidth=1, width=-2 * CORNER, height=GRIP),
            "w": dict(relx=0, rely=0, x=0, y=CORNER, width=GRIP, relheight=1, height=-2 * CORNER),
            "e": dict(relx=1, rely=0, x=-GRIP, y=CORNER, width=GRIP, relheight=1, height=-2 * CORNER),
            "nw": dict(relx=0, rely=0, x=0, y=0, width=CORNER, height=CORNER),
            "ne": dict(relx=1, rely=0, x=-CORNER, y=0, width=CORNER, height=CORNER),
            "sw": dict(relx=0, rely=1, x=0, y=-CORNER, width=CORNER, height=CORNER),
            "se": dict(relx=1, rely=1, x=-CORNER, y=-CORNER, width=CORNER, height=CORNER),
        }
        for edge, spec in specs.items():
            g = tk.Frame(self, bg=T.EDGE, bd=0, highlightthickness=0, cursor=W.CURSORS[edge])
            g.place(**spec)
            g.bind("<ButtonPress-1>", lambda e, edge=edge: self._start(edge, e))
            g.bind("<B1-Motion>", self._motion)
            g.bind("<ButtonRelease-1>", self._end)

    def _bar_button(self, text, command):
        b = tk.Label(self.bar, text=text, bg=T.BTN, fg="#ffffff", padx=12, pady=2, cursor="hand2", font=("TkDefaultFont", 10, "bold"))
        b.pack(side="right", padx=(0, 6), pady=4)
        b.bind("<Button-1>", lambda e: command())
        b.bind("<Enter>", lambda e: b.configure(bg=T.BTN_HOVER))
        b.bind("<Leave>", lambda e: b.configure(bg=T.BTN))
        return b

    def set_title(self, text):
        self.lbl_title.configure(text="AxonDrive  -  %s" % text)

    # ---- geometry
    def apply(self, rect):
        self.rect = tuple(int(v) for v in rect)
        x, y, w, h = self.rect
        self.place(x=x, y=y, width=w, height=h)

    def fit(self):
        """Fill the frame (the Fit button, a double-click on the title bar, and the window's size at first)."""
        self.fitted = True
        b = self._bounds()
        self.apply(W.clamp_rect(W.fit_rect(b), b, MIN_W, MIN_H))

    def refit(self):
        """The frame changed size: a fitted window follows it, a moved or resized one just stays inside."""
        if self.fitted:
            self.fit()
        else:
            self.apply(W.clamp_rect(self.rect, self._bounds(), MIN_W, MIN_H))

    # ---- mouse
    def _start(self, kind, e):
        self._drag = (kind, self.rect, e.x_root, e.y_root)

    def _motion(self, e):
        if not self._drag:
            return
        kind, r0, x0, y0 = self._drag
        dx, dy = e.x_root - x0, e.y_root - y0
        b = self._bounds()
        rect = W.move_rect(r0, dx, dy, b, MIN_W, MIN_H) if kind == "move" else W.resize_rect(r0, kind, dx, dy, b, MIN_W, MIN_H)
        self.fitted = False
        self.apply(rect)

    def _end(self, _e=None):
        self._drag = None


class LaunchOverlay:
    def __init__(self, app):
        self.app = app
        self.page = "home"
        self.menu_open = True                        # like QGroundControl, the menu is open when the program starts
        self.window_open = False
        self.hover = None
        self._base = None                            # the last backdrop picture (PIL)
        self._photo = self._menu_photo = self._status_photo = None
        self._menu_pos = self._status_pos = (0, 0)
        self._snap = None
        self._pending = None
        self.backdrop = tk.Canvas(app, bg=T.BG, highlightthickness=0, bd=0)
        self._image_item = self.backdrop.create_image(0, 0, anchor="nw")
        self.window = FloatingWindow(app, self._bounds, self.go_home)
        self.body = self.window.body                 # the application's widgets are built in here
        self.menu_lbl = tk.Label(app, bd=0, highlightthickness=0, padx=0, pady=0, bg=T.BG)
        self.status_lbl = tk.Label(app, bd=0, highlightthickness=0, padx=0, pady=0, bg=T.BG)
        self.backdrop.place(x=0, y=0, relwidth=1, relheight=1)
        self.window.apply(self.window.rect)          # mapped from the start (hidden behind the backdrop) so its layout is real
        self._stack()
        self.backdrop.bind("<Motion>", self._bd_motion)
        self.backdrop.bind("<Leave>", lambda e: self._set_hover(None))
        self.backdrop.bind("<Button-1>", self._bd_click)
        self.menu_lbl.bind("<Motion>", self._menu_motion)
        self.menu_lbl.bind("<Leave>", lambda e: self._set_hover(None))
        self.menu_lbl.bind("<Button-1>", self._menu_click)
        self.status_lbl.bind("<Motion>", self._status_motion)
        self.status_lbl.bind("<Leave>", lambda e: self._set_hover(None))
        self.status_lbl.bind("<Button-1>", self._status_click)
        app.bind("<Button-1>", self._any_click, add="+")
        app.bind("<Escape>", self._on_escape, add="+")
        app.bind("<Configure>", self._on_root_configure, add="+")
        app.after(60, self.window.refit)             # fit once the real window size is known
        app.after(50, self._redraw)
        app.after(POLL_MS, self._poll)

    # ---------------------------------------------------------------- pages
    def show_window(self, page):
        """Configure or Test: the application window opens, fitted to the frame."""
        self.page = page
        self.window_open = True
        self.menu_open = False
        self.window.set_title(TITLES.get(page, "AxonDrive"))
        self.window.refit()
        self._redraw()
        self.window.body.focus_set()

    def go_home(self):
        """Back to the launch screen; the application keeps running behind it."""
        self.page = "home"
        self.window_open = False
        self.menu_open = True
        self._redraw()

    def mode_changed(self, mode):
        """The Mode button inside the application: the title and the top bar follow it."""
        if self.window_open:
            self.page = "configure" if mode == "developer" else "test"
            self.window.set_title(TITLES[self.page])
            self._schedule()

    def _select(self, key):
        if key in COMING_SOON:
            self.page = key
            self.window_open = False
            self.menu_open = False
            self._redraw()
        elif key == "configure":
            self.app.open_app("developer")
        elif key == "test":
            self.app.open_app("user")
        else:                                        # close: the application's own orderly shutdown
            self.app._on_close()

    # ---------------------------------------------------------------- geometry and stacking
    def _size(self):
        return self.app.winfo_width(), self.app.winfo_height()

    def _bounds(self):
        w, h = self._size()
        if w <= 1 or h <= 1:                         # not mapped yet
            w, h = 1400, 1000
        return (0, L.BAR_H, w, h)

    def _stack(self):
        """Backdrop under the window while it is shown, over it while it is hidden; the panels above both."""
        if self.window_open:
            tk.Misc.lift(self.backdrop)              # Misc.lift: the widget's own raise (Canvas.lift would raise canvas items)
            tk.Misc.lift(self.window)
        else:
            tk.Misc.lift(self.window)
            tk.Misc.lift(self.backdrop)
        if self.menu_open:
            tk.Misc.lift(self.menu_lbl)
        if not self.window_open:
            tk.Misc.lift(self.status_lbl)

    # ---------------------------------------------------------------- drawing
    def _schedule(self):
        """Redraw once the window has stopped changing size."""
        if self._pending is not None:
            self.app.after_cancel(self._pending)
        self._pending = self.app.after(40, self._redraw)

    def _redraw(self):
        """The backdrop picture, then the menu and status panels over it."""
        self._pending = None
        w, h = self._size()
        if w < 50 or h < 50:                         # not laid out yet
            self.app.after(50, self._redraw)
            return
        lit = "logo" if (self.menu_open or self.hover == "logo") else None
        self._base = L.render(w, h, self.page, False, lit, self.app.simulate)
        self._photo = ImageTk.PhotoImage(self._base)
        self.backdrop.itemconfigure(self._image_item, image=self._photo)
        self._draw_menu()
        self._draw_status()
        self._stack()

    def _draw_menu(self):
        if not self.menu_open or self._base is None:
            self.menu_lbl.place_forget()
            return
        tile = self.hover if (self.hover or "").startswith("tile:") else None
        patch, pos = L.render_menu(self._base, tile, panel_alpha=246)
        self._menu_photo = ImageTk.PhotoImage(patch)
        self._menu_pos = pos
        self.menu_lbl.configure(image=self._menu_photo)
        self.menu_lbl.place(x=pos[0], y=pos[1])
        tk.Misc.lift(self.menu_lbl)

    def _draw_status(self):
        """The bottom-right panel; shown on the launch pages only (the application window has its own status row)."""
        if self.window_open or self._base is None:
            self.status_lbl.place_forget()
            return
        w, h = self._size()
        self._snap = self.app.status_snapshot()
        patch, pos = L.render_status(self._base, w, h, self._snap, "estop" if self.hover == "estop" else None, panel_alpha=246)
        self._status_photo = ImageTk.PhotoImage(patch)
        self._status_pos = pos
        self.status_lbl.configure(image=self._status_photo)
        self.status_lbl.place(x=pos[0], y=pos[1])
        tk.Misc.lift(self.status_lbl)

    def _poll(self):
        try:
            if not self.window_open and self.app.status_snapshot() != self._snap:
                self._draw_status()
        finally:
            self.app.after(POLL_MS, self._poll)

    # ---------------------------------------------------------------- mouse and keys
    def _set_hover(self, name):
        if name == self.hover:
            return
        old, self.hover = self.hover, name
        if "logo" in (old, name):
            self._schedule()
            return
        if (old or "").startswith("tile:") or (name or "").startswith("tile:"):
            self._draw_menu()
        if "estop" in (old, name):
            self._draw_status()

    def _bd_motion(self, e):
        name = "logo" if L.hit_test(e.x, e.y, False) == "logo" else None
        self.backdrop.configure(cursor="hand2" if name else "")
        self._set_hover(name)

    def _bd_click(self, e):
        if L.hit_test(e.x, e.y, False) == "logo":
            self.menu_open = not self.menu_open
            self._redraw()
        elif self.menu_open:                         # a click outside the panel closes it
            self.menu_open = False
            self._redraw()

    def _menu_hit(self, e):
        return L.hit_test(e.x + self._menu_pos[0], e.y + self._menu_pos[1], True)

    def _menu_motion(self, e):
        hit = self._menu_hit(e)
        name = hit if (hit or "").startswith("tile:") else None
        self.menu_lbl.configure(cursor="hand2" if name else "")
        self._set_hover(name)

    def _menu_click(self, e):
        hit = self._menu_hit(e)
        if hit and hit.startswith("tile:"):
            self._select(hit[5:])

    def _status_hit(self, e):
        w, h = self._size()
        return L.hit_test(e.x + self._status_pos[0], e.y + self._status_pos[1], False, w, h)

    def _status_motion(self, e):
        name = "estop" if self._status_hit(e) == "estop" else None
        self.status_lbl.configure(cursor="hand2" if name else "")
        self._set_hover(name)

    def _status_click(self, e):
        if self._status_hit(e) == "estop":
            self.app.estop()
            self._draw_status()

    def _any_click(self, e):
        """A click anywhere else in the application also closes an open menu."""
        if self.menu_open and e.widget not in (self.backdrop, self.menu_lbl):
            self.menu_open = False
            self._schedule()

    def _on_escape(self, _e=None):
        if self.window_open:
            return
        if self.menu_open:
            self.menu_open = False
        elif self.page != "home":
            self.page = "home"
        self._redraw()

    def _on_root_configure(self, e):
        if e.widget is not self.app:
            return
        self.window.refit()
        self._schedule()
