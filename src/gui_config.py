"""The Configure window's sidebar and its new pages, in the style of QGroundControl's Vehicle Configuration view.

ConfigSidebar   the list down the left: a "Search configuration..." box, the setup areas with their icons, a divider, then Parameters,
                Firmware, Test and Monitor. Click one to open its page; typing in the box filters the list.
PageHeader      the line under the window's banner: the page's subtitle and, on the four motor pages, the tabs Select, Limits, Enable, Move.
SectionFrame    a page built from parameters (Battery, Collision, Failsafes, Drive Modes, Return & Dock) or a "coming soon" page: an
                introduction, the parameters as rows (name, explanation, value, default), and what is planned.
OverviewFrame   the summary page: the robot, its configuration, whether it is ready, and the motors.
SensorsFrame    the position sensors of each motor, from its part's specification.

What each item is, which page it opens and what each section holds is in config_pages.py (tested without Tk).
"""
import os
import tkinter as tk
from tkinter import ttk

from . import config_pages as CP
from . import params as P
from . import theme as T

try:
    from PIL import ImageTk
    from . import config_icons as CI
    from . import robot_icons as RI
except ImportError:                                  # no Pillow: the sidebar has no icons, the Overview no picture
    ImageTk = None
    CI = RI = None

PLACEHOLDER = "Search configuration..."
ICON = 22


def _fmt(v):
    if isinstance(v, bool):
        return "on" if v else "off"
    if isinstance(v, float):
        return "%.6g" % v
    return str(v)


# ---------------------------------------------------------------------------------------------- the sidebar
class ConfigSidebar(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=T.BG, width=214)
        self.app = app
        self.dev = True
        self._active = None                           # id of the item whose page is showing
        self._rows = {}                               # item id -> (row frame, [widgets that take clicks])
        self._badges = {}                             # item id -> the little count label at the right of its row
        self._icons = {}
        self._sep = None
        self._none = None
        # 0.8.107: an item with items under it folds. Sensors, IMUs and Motors are closed until clicked; a click opens the item's page
        # and opens or closes its list. Motors lists the configuration's motors (sync_motors): a click on one opens the Motors page
        # with that motor the active one - the page itself is as it was, with its own list and selection.
        self._open = set()                            # ids of the folding items that are open
        self._marks = {}                              # item id -> the little triangle at the right of a folding item's row
        self._shown_active = None                     # the row painted as active: the active item, or the closed item it sits under
        self._dyn = {}                                # the rows made from the configuration: row id -> {"parent", "label", ...}
        self._dyn_order = []
        self._motor_sig = None
        self._placeholder_on = False
        self.var = tk.StringVar(value="")
        self.ent = tk.Entry(self, textvariable=self.var, bg=T.FIELD, fg=T.MUTED, insertbackground=T.TEXT, bd=0, highlightthickness=1,
                            highlightbackground=T.EDGE, highlightcolor=T.ACCENT, font=("TkDefaultFont", 11))
        self.ent.pack(fill="x", padx=6, pady=(4, 8), ipady=5)
        # the item list scrolls when the window is too short for every item
        holder = tk.Frame(self, bg=T.BG); holder.pack(fill="both", expand=True, padx=(6, 0))
        self.list_canvas = tk.Canvas(holder, bg=T.BG, highlightthickness=0, bd=0)
        self.list_scroll = ttk.Scrollbar(holder, orient="vertical", command=self.list_canvas.yview)
        self.list_canvas.configure(yscrollcommand=self._on_list_scroll)
        self.list_canvas.pack(side="left", fill="both", expand=True)
        self.list = tk.Frame(self.list_canvas, bg=T.BG)
        self._list_win = self.list_canvas.create_window((0, 0), window=self.list, anchor="nw")
        self.list.bind("<Configure>", lambda e: self.list_canvas.configure(scrollregion=self.list_canvas.bbox("all")))
        self.list_canvas.bind("<Configure>", lambda e: self.list_canvas.itemconfigure(self._list_win, width=e.width))
        for w in (self.list_canvas, self.list):
            w.bind("<MouseWheel>", lambda e: self.list_canvas.yview_scroll(-1 if e.delta > 0 else 1, "units"))
            w.bind("<Button-4>", lambda e: self.list_canvas.yview_scroll(-1, "units")); w.bind("<Button-5>", lambda e: self.list_canvas.yview_scroll(1, "units"))
        self._show_placeholder()
        self.var.trace_add("write", lambda *a: self.apply_filter())
        self.ent.bind("<FocusIn>", lambda e: self._hide_placeholder())
        self.ent.bind("<FocusOut>", lambda e: self._show_placeholder() if not self.var.get() else None)
        self.ent.bind("<Escape>", lambda e: self.clear_search())
        self._build_rows()
        self.sync_motors(redraw=False)
        self.apply_filter()
        self._watch()

    def _watch(self):
        """Once a second: the rows under Motors and Moves follow the configuration's motors and the saved moves (a comparison of
        names; the rows are rebuilt only when something changed)."""
        try:
            if not self.winfo_exists():
                return
            self.sync_motors()
        except Exception:
            pass
        try:
            self.after(1000, self._watch)
        except Exception:
            pass

    def _on_list_scroll(self, lo, hi):
        """Show the scrollbar only when the list is taller than the window."""
        self.list_scroll.set(lo, hi)
        if float(lo) <= 0.0 and float(hi) >= 1.0:
            self.list_scroll.pack_forget()
        elif not self.list_scroll.winfo_ismapped():
            self.list_scroll.pack(side="right", fill="y")

    # ---- search box
    def _show_placeholder(self):
        if not self.var.get():
            self._placeholder_on = True
            self.var.set(PLACEHOLDER)
            self.ent.configure(fg=T.MUTED)

    def _hide_placeholder(self):
        if self._placeholder_on:
            self._placeholder_on = False
            self.var.set("")
            self.ent.configure(fg=T.TEXT)

    def query(self):
        return "" if self._placeholder_on else self.var.get().strip()

    def clear_search(self):
        self._placeholder_on = False
        self.var.set("")
        self._show_placeholder()
        self.apply_filter()

    # ---- the rows
    def _icon(self, kind):
        if ImageTk is None:
            return None
        if kind not in self._icons:
            col = (236, 238, 240, 255) if T.is_dark() else (40, 44, 48, 255)
            self._icons[kind] = ImageTk.PhotoImage(CI.icon(kind, ICON, col))
        return self._icons[kind]

    def _make_row(self, iid, label, icon, ind, click):
        row = tk.Frame(self.list, bg=T.BG, highlightthickness=2, highlightbackground=T.BG, cursor="hand2", bd=0)
        kids = [row]
        ic = self._icon(icon) if icon else None
        if ic is not None:
            lab = tk.Label(row, image=ic, bg=T.BG, bd=0)
            lab.image = ic
            lab.pack(side="left", padx=(8 + ind, 8), pady=5 if not ind else 3)
            kids.append(lab)
        txt = tk.Label(row, text=label, bg=T.BG, fg=T.TEXT, font=("TkDefaultFont", 11 if not ind else 10), anchor="w")
        txt.pack(side="left", fill="x", expand=True, pady=5 if not ind else 3, padx=(0 if ic is not None else 10 + ind, 6))
        kids.append(txt)
        badge = tk.Label(row, text="", bg=T.BG, fg=T.WARN, font=("TkDefaultFont", 10, "bold"))     # the count of unsaved changes
        badge.pack(side="right", padx=(0, 10))
        kids.append(badge)
        self._badges[iid] = badge
        mark = tk.Label(row, text="", bg=T.BG, fg=T.MUTED, font=("TkDefaultFont", 9))               # a folding item's triangle
        mark.pack(side="right", padx=(0, 2))
        kids.append(mark)
        self._marks[iid] = mark
        for w in kids:
            w.bind("<Button-1>", lambda e: click())
            w.bind("<Enter>", lambda e, i=iid: self._paint(i, hover=True))
            w.bind("<Leave>", lambda e, i=iid: self._paint(i, hover=False))
        self._rows[iid] = (row, kids)
        return row

    def _build_rows(self):
        for it in CP.ITEMS:
            # an item listed under another is set in: Sensors > Lidars, IMUs > VN-100 (0.8.101)
            self._make_row(it.id, it.label, it.icon, 18 * CP.depth(it.id), lambda it=it: self._clicked(it))
        self._sep = ttk.Separator(self.list)
        self._none = tk.Label(self.list, text="No matches.", bg=T.BG, fg=T.MUTED, font=("TkDefaultFont", 10), anchor="w")

    # ---- folding (0.8.107)
    # Beside the fixed items there are rows made from the configuration (0.8.107, 0.8.108), each with the row it is listed under:
    #   motor:<n>          under Motors: the configuration's motors
    #   mmotor:<n>         under Moves: the same motors, each folding
    #   mv:<n>:<move id>   under a motor of Moves: the moves written for that motor's type (rotary / linear)
    def _kids(self, iid):
        """The ids listed directly under a row: fixed items first, then the rows made from the configuration."""
        return CP.children(iid) + [r for r in self._dyn_order if self._dyn[r]["parent"] == iid]

    def folds(self, iid):
        """Whether a row has a list under it: Sensors and IMUs always, Motors and Moves when the configuration has motors, a motor
        under Moves when there are moves for it."""
        return bool(self._kids(iid))

    def is_open(self, iid):
        return iid in self._open

    def toggle(self, iid, opened=None):
        """Open or close a folding row's list (opened None: the other way)."""
        if not self.folds(iid):
            return
        want = (iid not in self._open) if opened is None else bool(opened)
        (self._open.add if want else self._open.discard)(iid)
        self.apply_filter()

    def _clicked(self, it):
        if it.id == "monitor":
            self.app.open_monitor()                                               # Monitor: its own window (0.8.80)
        else:
            self.app.goto(it.page)
        if it.id in ("motors", "moves"):
            self.sync_motors(redraw=False)                                        # after the page is up: it may have just read the motors and moves
        if self.folds(it.id):
            self.toggle(it.id)
            self.select_page(getattr(self.app, "step", it.page))

    def _parent(self, iid):
        return self._dyn[iid]["parent"] if iid in self._dyn else (CP.BY_ID[iid].parent if iid in CP.BY_ID else "")

    def _hidden(self, iid):
        """A row under a closed one is not listed (a search lists what it finds all the same)."""
        p = self._parent(iid); n = 0
        while p and n < 8:
            if p not in self._open:
                return True
            p = self._parent(p); n += 1
        return False

    # ---- the rows made from the configuration: the motors under Motors (0.8.107), the motors and their moves under Moves (0.8.108)
    def sync_motors(self, redraw=True):
        """The configuration's motors as rows under Motors and under Moves, and under each motor of Moves the moves for its type.
        Rebuilt when the motors or the moves changed; cheap to call otherwise."""
        cfg = getattr(self.app, "syscfg", None)
        motors = list(getattr(cfg, "motors", []) or [])
        try:
            moves = list((getattr(self.app, "moves", None) or {}).values())
        except Exception:
            moves = []
        sig = (tuple((getattr(mc, "id", "") or "", mc.label(), getattr(mc, "type", "")) for mc in motors),
               tuple((m.move_id, m.name, m.kind, m.motor_type) for m in moves))
        if sig == self._motor_sig:
            return
        try:
            self._rebuild_dyn(motors, moves)
            self._motor_sig = sig                          # only once the rows stand: a failed build is tried again
        except Exception as e:
            import traceback; traceback.print_exc()
            self._motor_sig = None
            try:
                self.app.log("sidebar: the motors' rows were not built: %s" % e)
            except Exception:
                pass
            return
        if redraw:
            self.apply_filter()
            self.select_page(getattr(self.app, "step", None))

    def _rebuild_dyn(self, motors, moves):
        for rid in self._dyn_order:
            row = self._rows.pop(rid, (None, []))[0]
            self._badges.pop(rid, None); self._marks.pop(rid, None)
            if row is not None:
                row.destroy()
        self._dyn = {}; self._dyn_order = []
        def add(rid, parent, label, icon, ind, click, **more):
            self._make_row(rid, label, icon, ind, click)
            self._dyn[rid] = dict(parent=parent, label=label, **more); self._dyn_order.append(rid)
        for n, mc in enumerate(motors):
            add("motor:%d" % n, "motors", mc.label(), "motors", 18, lambda n=n: self._motor_clicked(n), motor=n)
        for n, mc in enumerate(motors):
            add("mmotor:%d" % n, "moves", mc.label(), "motors", 18, lambda n=n: self._move_motor_clicked(n), motor=n)
            for m in moves:
                if m.motor_type == getattr(mc, "type", m.motor_type):
                    add("mv:%d:%s" % (n, m.move_id), "mmotor:%d" % n, "%s  %s" % (m.move_id, m.name), "move", 36,
                        lambda n=n, mid=m.move_id: self._move_clicked(n, mid), motor=n, move=m.move_id)
        self._open = {r for r in self._open if r in CP.BY_ID or r in self._dyn}
        self._open = {r for r in self._open if self.folds(r)}

    @property
    def _motor_rows(self):
        """[(row id, label, n)] of the motors under Motors."""
        return [(r, self._dyn[r]["label"], self._dyn[r]["motor"]) for r in self._dyn_order if self._dyn[r]["parent"] == "motors"]

    def _goto(self, page):
        """Open a page; False when the application refused (a test's result waits to be acknowledged): nothing is selected then."""
        self.app.goto(page)
        return getattr(self.app, "step", page) == page

    def _activate(self, n):
        """Motor n of the configuration becomes the active one, when it is selected and running."""
        app = self.app
        try:
            mc = app.syscfg.motors[n]
            mo = next((m for m in app.motors if m.get("cfg") is mc), None)
            if mo is not None:
                app._motor_chosen = True
                app._activate_motor(mo)
            return mo
        except Exception as e:
            app.log("sidebar: motor not selected: %s" % e)
            return None

    def _motor_clicked(self, n):
        """A motor under Motors: the Motors page, with this motor the active one when it is selected and running (the page lists
        every motor and takes its own selection as before)."""
        if not self._goto(CP.PAGE["enable"]):
            return
        self._activate(n)
        self.select_page(CP.PAGE["enable"])

    def _move_motor_clicked(self, n):
        """A motor under Moves: its moves are listed or folded away, and the Moves page opens with this motor the active one."""
        self.toggle("mmotor:%d" % n)
        if not self._goto(CP.PAGE["move"]):
            return
        self._activate(n)
        self.select_page(CP.PAGE["move"])

    def _move_clicked(self, n, move_id):
        """A move under a motor of Moves: the Moves page, this motor the active one and this move the one picked there - as if it
        had been chosen in the page's own list, which is as it was."""
        app = self.app
        if not self._goto(CP.PAGE["move"]):
            return
        self._activate(n)
        try:
            app.pick_move(move_id)
        except Exception as e:
            app.log("sidebar: move %s not picked: %s" % (move_id, e))
        self.select_page(CP.PAGE["move"])

    def _active_motor_n(self):
        app = self.app
        try:
            mo = next((m for m in app.motors if m["master"] is app.master_ and m["node"] == getattr(app, "active_node", m["node"])), None)
            return app.syscfg.motors.index(mo["cfg"]) if mo is not None and mo.get("cfg") is not None else -1
        except Exception:
            return -1

    def _active_motor_row(self):
        rid = "motor:%d" % self._active_motor_n()
        return rid if rid in self._rows else None

    def _active_move_row(self):
        """Under an open Moves: the active motor's row, or under it, when open, the row of the move picked on the page."""
        n = self._active_motor_n()
        rid = "mmotor:%d" % n
        if rid not in self._rows:
            return None
        if rid in self._open:
            try:
                mid = self.app.picked_move_id()
            except Exception:
                mid = ""
            mv = "mv:%d:%s" % (n, mid)
            if mid and mv in self._rows:
                return mv
        return rid

    def set_badge(self, iid, text):
        """A short text at the right of an item's row (the count of unsaved parameters on Parameters); empty clears it."""
        b = self._badges.get(iid)
        if b is not None:
            b.configure(text=text)

    def _paint(self, iid, hover=False):
        if iid not in self._rows:
            return
        row, kids = self._rows[iid]
        active = iid == self._shown_active
        bg = T.ROW_ACTIVE if active else (T.PANEL2 if hover else T.BG)
        row.configure(bg=bg, highlightbackground=T.ACCENT if active else (T.EDGE if hover else T.BG))
        for w in kids[1:]:
            w.configure(bg=bg)

    def apply_filter(self):
        """Show the items that match the search box (all of them when it is empty), the divider between the two groups. With the box
        empty a row under a closed one is left out (0.8.107); a search lists what it finds, with the rows above it."""
        q = self.query()
        matches = {i.id for i in CP.search(q, self.dev)}
        shown = {i.id for i in CP.visible(self.dev)}
        for iid in list(matches):                         # an item found under another brings the ones above it, so the list still reads as a tree
            matches |= {a for a in CP.ancestors(iid) if a in shown}
        dyn = set()
        for rid in self._dyn_order:                       # the configuration's rows: listed under an open row, or found by the search
            top = rid; n = 0
            while top in self._dyn and n < 8:
                top = self._dyn[top]["parent"]; n += 1
            if top not in shown:
                continue
            if (not q and not self._hidden(rid)) or (q and q.lower() in self._dyn[rid]["label"].lower()):
                dyn.add(rid)
                if q:
                    p = self._dyn[rid]["parent"]
                    while p in self._dyn:
                        dyn.add(p); p = self._dyn[p]["parent"]
                    matches.add(p)
        for w in self.list.winfo_children():
            w.pack_forget()
        def mark(iid):
            m = self._marks.get(iid)
            if m is not None:
                m.configure(text=("\u25be" if (iid in self._open or q) else "\u25b8") if self.folds(iid) else "")
        def pack_dyn(parent):
            for rid in self._dyn_order:
                if self._dyn[rid]["parent"] == parent and rid in dyn:
                    self._rows[rid][0].pack(fill="x", pady=1); mark(rid); self._paint(rid)
                    pack_dyn(rid)
        shown_above = shown_below = False
        for it in CP.ITEMS:
            if it.id not in matches or (not q and self._hidden(it.id)):
                continue
            if it.below and shown_above and not shown_below:
                self._sep.pack(fill="x", pady=6)
            self._rows[it.id][0].pack(fill="x", pady=1)
            mark(it.id)
            shown_above = shown_above or not it.below
            shown_below = shown_below or it.below
            self._paint(it.id)
            pack_dyn(it.id)
        if not matches:
            self._none.pack(fill="x", padx=8, pady=8)

    # ---- the application's side
    def set_mode(self, dev):
        """User mode lists Test and Monitor only."""
        self.dev = bool(dev)
        self.apply_filter()

    def select_page(self, page):
        self.sync_motors(redraw=False)
        it = CP.leaf_for_page(page)                       # the deepest item that opens the page: VN-100 for the Sensors page
        self._active = it.id if it else None
        show = self._active
        if show == "motors" and "motors" in self._open:   # the active motor's row under an open Motors (0.8.107)
            show = self._active_motor_row() or show
        elif show == "moves" and "moves" in self._open:   # the active motor, or the move picked, under an open Moves (0.8.108)
            show = self._active_move_row() or show
        while show is not None and show not in self._dyn and self._hidden(show):
            show = CP.BY_ID[show].parent or None           # under a closed item: that item is marked
        old, self._shown_active = self._shown_active, show
        self.apply_filter() if self._motor_sig_drawn() else None
        for iid in (old, show):
            if iid in self._rows:
                self._paint(iid)

    def _motor_sig_drawn(self):
        """True once when the motor rows were rebuilt and the list has to be laid out again."""
        if getattr(self, "_drawn_sig", None) != self._motor_sig:
            self._drawn_sig = self._motor_sig
            return True
        return False


# ---------------------------------------------------------------------------------------------- the line under the banner
class PageHeader(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.lbl = ttk.Label(self, text="", foreground=T.MUTED)
        self.lbl.pack(anchor="w")
        self.tabs = tk.Frame(self, bg=T.BG)
        self._tab = {}
        for name, page in CP.MOTOR_TABS:
            t = tk.Label(self.tabs, text=name, bg=T.BG, fg=T.TEXT, font=("TkDefaultFont", 11, "bold"), padx=18, pady=6, cursor="hand2",
                         highlightthickness=1, highlightbackground=T.EDGE)
            t.pack(side="left", padx=(0, 4))
            t.bind("<Button-1>", lambda e, p=page: self.app.goto(p))
            self._tab[page] = t

    def show(self, page):
        self.lbl.configure(text=CP.subtitle(page))
        if page in self._tab:
            self.tabs.pack(anchor="w", pady=(6, 0))
            for p, t in self._tab.items():
                t.configure(bg=T.ROW_ACTIVE if p == page else T.BG, highlightbackground=T.ACCENT if p == page else T.EDGE)
        else:
            self.tabs.pack_forget()


# ---------------------------------------------------------------------------------------------- pages built from parameters
class SectionFrame(ttk.Frame):
    """A section of the sidebar made of parameters (see config_pages.SECTIONS): intro, a row per parameter, and what is planned."""

    def __init__(self, parent, app, item_id):
        super().__init__(parent)
        self.app = app
        self.item = CP.BY_ID[item_id]
        self.sec = CP.SECTIONS[item_id]
        self.mgr = P.ParamManager(lambda: app.syscfg, on_dirty=self._dirty, journal=P.journal_of(app))
        self.mgr.add_listener(self._changed)
        self._motor_index = []
        self._rows = tk.Frame(self, bg=T.BG)
        self._vars = {}
        self._build()
        self.refresh()

    def _dirty(self):
        try:
            self.app._set_cfg_dirty()
        except Exception:
            pass

    def _changed(self, name, motor):
        self.app.param_changed(motor)

    def _build(self):
        if self.sec.coming_soon:
            tk.Label(self, text="Coming soon", bg=T.BG, fg=T.WARN, font=("TkDefaultFont", 13, "bold"), anchor="w").pack(fill="x", pady=(0, 4))
        ttk.Label(self, text=self.sec.intro, wraplength=900, justify="left").pack(anchor="w", pady=(0, 8))
        self.motor_row = ttk.Frame(self)
        self.has_motor_params = any(P.DEFS[n].scope == P.SCOPE_MOTOR for n in self.sec.params)
        if self.has_motor_params:
            self.motor_row.pack(anchor="w", pady=(0, 6))
            ttk.Label(self.motor_row, text="Motor").pack(side="left")
            self.cb = ttk.Combobox(self.motor_row, state="readonly", width=30)
            self.cb.pack(side="left", padx=6)
            self.cb.bind("<<ComboboxSelected>>", lambda e: self._draw_rows())
        self._rows.pack(fill="x")
        if self.sec.planned:
            tk.Label(self, text="PLANNED", bg=T.BG, fg=T.MUTED, font=("TkDefaultFont", 9, "bold"), anchor="w").pack(fill="x", pady=(14, 2))
            for s in self.sec.planned:
                tk.Label(self, text="\u2022  " + s, bg=T.BG, fg=T.MUTED, font=("TkDefaultFont", 10), anchor="w", justify="left", wraplength=860).pack(fill="x", padx=(8, 0))
        self.lbl_status = ttk.Label(self, text="", foreground=T.MUTED)
        self.lbl_status.pack(anchor="w", pady=(10, 0))

    def _motor(self):
        i = self.cb.current() if self.has_motor_params else -1
        return self._motor_index[i] if 0 <= i < len(self._motor_index) else None

    def refresh(self):
        """Called when the page is shown: the motors may have changed since."""
        if self.has_motor_params:
            keep = self._motor()
            ms = self.mgr.motors()
            self._motor_index = [m[0] for m in ms]
            self.cb.configure(values=["%s  (%s)" % (m[2], m[3]) for m in ms])
            if ms:
                self.cb.current(self._motor_index.index(keep) if keep in self._motor_index else 0)
        self._draw_rows()

    def _status(self, text, kind=None):
        color = {"ok": T.OK, "bad": T.BAD, "warn": T.WARN}.get(kind, T.MUTED)
        self.lbl_status.configure(text=text, foreground=color)

    def _draw_rows(self):
        for w in self._rows.winfo_children():
            w.destroy()
        self._vars = {}
        if not self.sec.params:
            return
        motor = self._motor()
        for name in self.sec.params:
            d = P.DEFS[name]
            if d.scope == P.SCOPE_MOTOR and motor is None:
                continue
            self._row(d, motor if d.scope == P.SCOPE_MOTOR else None)
        if self.has_motor_params and motor is None:
            tk.Label(self._rows, text="Connect and select the motors (Connection, then Select) to see their values here.", bg=T.BG, fg=T.MUTED,
                     font=("TkDefaultFont", 10), anchor="w").pack(fill="x", pady=6)

    def _row(self, d, motor):
        st = self.mgr.state(d.name, motor)
        value = self.mgr.value(d.name, motor)
        units = d.units_for(self.mgr._motor(motor).type if motor is not None else "rotary")
        col = {"unsaved": T.WARN, "changed": T.ACCENT, "fixed": T.MUTED}.get(st, T.TEXT)
        card = tk.Frame(self._rows, bg=T.FIELD, highlightthickness=1, highlightbackground=T.EDGE)
        card.pack(fill="x", pady=3)
        left = tk.Frame(card, bg=T.FIELD)
        left.pack(side="left", fill="x", expand=True, padx=10, pady=6)
        tk.Label(left, text=d.name, bg=T.FIELD, fg=T.TEXT, font=("TkDefaultFont", 10, "bold"), anchor="w").pack(fill="x")
        tk.Label(left, text=d.short, bg=T.FIELD, fg=T.MUTED, font=("TkDefaultFont", 9), anchor="w", justify="left", wraplength=520).pack(fill="x")
        right = tk.Frame(card, bg=T.FIELD)
        right.pack(side="right", padx=10, pady=6)
        if d.apply == "fixed":
            tk.Label(right, text="%s %s" % (_fmt(value), units), bg=T.FIELD, fg=T.MUTED, font=("TkFixedFont", 11)).pack(side="left")
            tk.Label(right, text="  fixed in the code", bg=T.FIELD, fg=T.MUTED, font=("TkDefaultFont", 9)).pack(side="left")
            return
        var = tk.StringVar(value=_fmt(value))
        self._vars[d.name] = var
        if d.ptype in ("bool", "enum"):
            w = ttk.Combobox(right, textvariable=var, values=("on", "off") if d.ptype == "bool" else d.choices, state="readonly", width=12)
            w.bind("<<ComboboxSelected>>", lambda e, n=d.name, m=motor: self._commit(n, m))
        else:
            w = ttk.Entry(right, textvariable=var, width=12, justify="right")
            w.bind("<Return>", lambda e, n=d.name, m=motor: self._commit(n, m))
            w.bind("<FocusOut>", lambda e, n=d.name, m=motor: self._commit(n, m))
        w.pack(side="left")
        tk.Label(right, text=" " + units, bg=T.FIELD, fg=T.MUTED, font=("TkDefaultFont", 10), width=9, anchor="w").pack(side="left")
        tk.Label(right, text="default %s" % _fmt(self.mgr.default(d.name, motor)), bg=T.FIELD, fg=col if st != "default" else T.MUTED,
                 font=("TkDefaultFont", 9)).pack(side="left", padx=(8, 0))

    def _commit(self, name, motor):
        var = self._vars.get(name)
        if var is None:
            return
        text = var.get().strip()
        if text == _fmt(self.mgr.value(name, motor)):
            return
        ok, msg = self.mgr.set(name, text, motor)
        self._status(msg, "ok" if ok else "bad")
        self._draw_rows()


# ---------------------------------------------------------------------------------------------- the summary page
class OverviewFrame(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.body = tk.Frame(self, bg=T.BG)
        self.body.pack(fill="both", expand=True)
        self._pics = {}
        self.refresh()

    def _panel(self, title):
        f = tk.Frame(self.body, bg=T.FIELD, highlightthickness=1, highlightbackground=T.EDGE)
        f.pack(fill="x", pady=(0, 8))
        tk.Label(f, text=title, bg=T.FIELD, fg=T.MUTED, font=("TkDefaultFont", 9, "bold"), anchor="w").pack(fill="x", padx=12, pady=(8, 2))
        return f

    def _line(self, parent, text, color=None, bold=False, size=10):
        tk.Label(parent, text=text, bg=T.FIELD, fg=color or T.TEXT, font=("TkDefaultFont", size, "bold" if bold else "normal"), anchor="w",
                 justify="left", wraplength=900).pack(fill="x", padx=12, pady=1)

    def _checks(self):
        a, cfg = self.app, self.app.syscfg
        lost = any(getattr(mo.get("master"), "link_lost_at", None) is not None for mo in a.motors) if a.motors else False
        saved = bool(cfg.path) and os.path.exists(cfg.path) and not cfg.dirty
        return [("Ethernet interfaces connected", bool(a.buses)),
                ("Motors selected and running", bool(a.motors)),
                ("Link healthy", bool(a.buses) and not lost),
                ("Robot chosen", bool(getattr(cfg, "robot", ""))),
                ("System configuration saved", saved)]

    def refresh(self):
        for w in self.body.winfo_children():
            w.destroy()
        from . import robots as R
        cfg = self.app.syscfg
        r = R.robot(getattr(cfg, "robot", ""))
        head = self._panel("ROBOT")
        row = tk.Frame(head, bg=T.FIELD)
        row.pack(fill="x", padx=12, pady=(0, 10))
        if RI is not None and ImageTk is not None:
            key = r.id if r else ""
            if key not in self._pics:
                self._pics[key] = ImageTk.PhotoImage(RI.render(key, 110, 88))
            pic = tk.Label(row, image=self._pics[key], bg="white", bd=0)
            pic.image = self._pics[key]
            pic.pack(side="left", padx=(0, 12))
        col = tk.Frame(row, bg=T.FIELD)
        col.pack(side="left", fill="x", expand=True)
        self._line(col, r.name if r else "Robot is not set", bold=True, size=16)
        path = cfg.path
        where = os.path.relpath(path) if path and os.path.exists(path) else "not saved yet"
        self._line(col, "System configuration: %s   -   %d motor%s found" % (where, len(cfg.motors), "" if len(cfg.motors) == 1 else "s"), T.MUTED)
        ready = self._panel("READINESS")
        for text, ok in self._checks():
            self._line(ready, ("\u25cf  " if ok else "\u25cb  ") + text, T.OK if ok else T.WARN)
        tk.Frame(ready, bg=T.FIELD, height=6).pack()
        motors = self._panel("MOTORS")
        if not cfg.motors:
            self._line(motors, "None found yet. Connect the EtherCAT interfaces on the Connection page.", T.MUTED)
        selected = {id(mo.get("cfg")) for mo in self.app.motors}
        for mc in cfg.motors:
            self._line(motors, "%s   %s %s   %s" % (mc.label(), mc.part or "-", "(%s)" % mc.type, "selected" if id(mc) in selected else "found, not selected"),
                       T.TEXT if id(mc) in selected else T.MUTED)
        tk.Frame(motors, bg=T.FIELD, height=6).pack()


# ---------------------------------------------------------------------------------------------- the sensors page
class JointFrame(ttk.Frame):
    """Joint: the coupled motor groups of the loaded configuration (members, allowed skew) and what is planned (config_pages.SECTIONS["joint"])."""
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.sec = CP.SECTIONS["joint"]
        ttk.Label(self, text=self.sec.intro, wraplength=900, justify="left").pack(anchor="w", pady=(0, 8))
        self.table = tk.Frame(self, bg=T.BG)
        self.table.pack(anchor="w", fill="x")
        if self.sec.planned:
            ttk.Label(self, text="Planned: " + "; ".join(self.sec.planned) + ".", foreground=T.MUTED, wraplength=900, justify="left").pack(anchor="w", pady=(12, 0))
        self.refresh()

    def refresh(self):
        for w in self.table.winfo_children():
            w.destroy()
        cfg = self.app.syscfg
        groups = {}
        for m in cfg.motors:
            if getattr(m, "group", ""):
                groups.setdefault(m.group, []).append(m)
        single = [m for m in cfg.motors if not getattr(m, "group", "")]
        heads = ("JOINT", "MOTORS", "TYPE", "ALLOWED SKEW", "TRAVEL")
        for c, h in enumerate(heads):
            tk.Label(self.table, text=h, bg=T.PANEL2, fg=T.MUTED, font=("TkDefaultFont", 9, "bold"), padx=10, pady=4, anchor="w").grid(row=0, column=c, sticky="ew")
        rows = []
        for g in sorted(groups):
            ms = groups[g]; cpl = (cfg.couplings or {}).get(g, {})
            unit = "mm" if ms[0].type == "linear" else "deg"
            rows.append(("coupled group %s" % g, ", ".join(m.label() for m in ms), ms[0].type, "%s %s" % (cpl.get("skew", "-"), unit if cpl.get("skew") is not None else ""), self._travel(ms[0])))
        for m in single:
            rows.append((m.label(), m.label(), m.type, "-", self._travel(m)))
        if not rows:
            tk.Label(self.table, text="No configuration loaded: connect, or load one on the Robots page.", bg=T.BG, fg=T.MUTED, padx=10, pady=6).grid(row=1, column=0, columnspan=5, sticky="w")
        for r, vals in enumerate(rows, start=1):
            for c, v in enumerate(vals):
                tk.Label(self.table, text=v, bg=T.FIELD, fg=T.TEXT, padx=10, pady=4, anchor="w").grid(row=r, column=c, sticky="ew", pady=1)
        for c in range(5):
            self.table.grid_columnconfigure(c, weight=1 if c == 1 else 0)

    @staticmethod
    def _travel(m):
        t = getattr(m, "travel", None) or {}
        if isinstance(t, dict) and t:
            return ", ".join("%s %s" % (k, v) for k, v in t.items())
        return "-"


class SensorsFrame(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.sec = CP.SECTIONS["sensors"]
        ttk.Label(self, text=self.sec.intro, wraplength=900, justify="left").pack(anchor="w", pady=(0, 8))
        self.table = tk.Frame(self, bg=T.BG)
        self.table.pack(fill="x")
        tk.Label(self, text="PLANNED", bg=T.BG, fg=T.MUTED, font=("TkDefaultFont", 9, "bold"), anchor="w").pack(fill="x", pady=(14, 2))
        for s in self.sec.planned:
            tk.Label(self, text="\u2022  " + s, bg=T.BG, fg=T.MUTED, font=("TkDefaultFont", 10), anchor="w", justify="left", wraplength=860).pack(fill="x", padx=(8, 0))
        self.refresh()

    def refresh(self):
        from .motion import spec_for
        for w in self.table.winfo_children():
            w.destroy()
        cfg = self.app.syscfg
        if not cfg.motors:
            tk.Label(self.table, text="Connect and select the motors to see their sensors.", bg=T.BG, fg=T.MUTED, anchor="w").pack(fill="x", pady=6)
            return
        for c, h in enumerate(("MOTOR", "PART", "MOTOR ENCODER", "ABSOLUTE POSITION SENSOR")):
            tk.Label(self.table, text=h, bg=T.PANEL2, fg=T.TEXT, font=("TkDefaultFont", 9, "bold"), anchor="w", padx=8, pady=4).grid(row=0, column=c, sticky="nsew", padx=1, pady=1)
        for r, mc in enumerate(cfg.motors, start=1):
            sp = spec_for(mc.part, mc.type)
            for c, text in enumerate((mc.label(), mc.part or "-", getattr(sp, "encoder", "-"), getattr(sp, "aps", "-"))):
                tk.Label(self.table, text=text, bg=T.FIELD, fg=T.TEXT, anchor="w", padx=8, pady=4).grid(row=r, column=c, sticky="nsew", padx=1, pady=1)
        for c in range(4):
            self.table.grid_columnconfigure(c, weight=1)
