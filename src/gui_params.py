"""The Parameters page: AxonDrive's parameter manager screen, in the style of QGroundControl's Parameters view.

Left, the groups (with how many parameters each holds, and the ones you have modified); right, the table: name, value,
default, saved value, units and a short explanation. Under the table, the long explanation of the selected parameter.
Double-click a value to change it. A motor's parameters are chosen from the motor list at the top; the first entry is the
application's own parameters. The values are the ones the other pages use: the page of the active motor is reloaded when
a value here changes.

The registry and every rule live in params.py (tested without Tk); this file is only the screen.
"""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from . import params as P
from . import theme as T

APP_ITEM = "Application (not motor specific)"
PARAMS_DIR = "params"


def _fmt(v):
    if isinstance(v, bool):
        return "on" if v else "off"
    if isinstance(v, float):
        return "%.6g" % v
    return str(v)


class ParameterManagerFrame(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.mgr = P.ParamManager(lambda: app.syscfg, on_dirty=self._dirty)
        self.mgr.add_listener(self._changed)
        self._motor_index = []                       # combobox position -> index into syscfg.motors (None = the application)
        self._groups = []                            # listbox position -> group key ("All", "Modified", "Limits", ...)
        self._rows = {}
        self._edit = None
        self._building = False
        self._build()
        self.refresh()

    # ---------------------------------------------------------------- layout
    def _build(self):
        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(0, 6))
        ttk.Label(bar, text="Parameters for").pack(side="left")
        self.cb_motor = ttk.Combobox(bar, state="readonly", width=36)
        self.cb_motor.pack(side="left", padx=(6, 14))
        self.cb_motor.bind("<<ComboboxSelected>>", lambda e: self._motor_changed())
        ttk.Label(bar, text="Search").pack(side="left")
        self.var_search = tk.StringVar()
        ent = ttk.Entry(bar, textvariable=self.var_search, width=22)
        ent.pack(side="left", padx=(6, 8))
        self.var_search.trace_add("write", lambda *a: self._fill())
        self.var_mod = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text="Modified only", variable=self.var_mod, command=self._fill).pack(side="left", padx=(0, 14))
        for text, cmd in (("Save", self._save), ("Revert", self._revert), ("Reset selected", self._reset_selected),
                          ("Reset group", self._reset_group), ("Export ...", self._export), ("Import ...", self._import)):
            ttk.Button(bar, text=text, command=cmd).pack(side="left", padx=3)

        body = ttk.Panedwindow(self, orient="horizontal")
        body.pack(fill="both", expand=True)
        left = ttk.Frame(body)
        body.add(left, weight=0)
        self.lst = tk.Listbox(left, exportselection=False, activestyle="none", width=24, font=("TkDefaultFont", 11), bd=0, highlightthickness=1)
        self.lst.pack(fill="both", expand=True, padx=(0, 6))
        self.lst.bind("<<ListboxSelect>>", lambda e: self._group_changed())
        right = ttk.Frame(body)
        body.add(right, weight=1)
        cols = (("name", "NAME", 170, "w"), ("value", "VALUE", 110, "e"), ("default", "DEFAULT", 100, "e"), ("saved", "SAVED", 100, "e"),
                ("units", "UNITS", 80, "w"), ("short", "DESCRIPTION", 560, "w"))
        self.tree = ttk.Treeview(right, columns=[c[0] for c in cols], show="headings", selectmode="browse")
        for key, head, width, anchor in cols:
            self.tree.heading(key, text=head)
            self.tree.column(key, width=width, anchor=anchor, stretch=(key == "short"))
        sb = ttk.Scrollbar(right, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.tag_configure("unsaved", foreground=T.WARN)
        self.tree.tag_configure("changed", foreground=T.ACCENT)
        self.tree.tag_configure("fixed", foreground=T.MUTED)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._show_detail())
        self.tree.bind("<Double-Button-1>", self._begin_edit)

        self.txt_detail = tk.Text(self, height=7, wrap="word", font=("TkDefaultFont", 10), bd=0, highlightthickness=1, state="disabled")
        self.txt_detail.pack(fill="x", pady=(6, 0))
        self.lbl_status = ttk.Label(self, text="", foreground=T.MUTED)
        self.lbl_status.pack(anchor="w", pady=(4, 0))

    # ---------------------------------------------------------------- selection state
    def _motor(self):
        i = self.cb_motor.current()
        return self._motor_index[i] if 0 <= i < len(self._motor_index) else None

    def _group(self):
        sel = self.lst.curselection()
        return self._groups[sel[0]] if sel else "All"

    def _status(self, text, kind=None):
        color = {"ok": T.OK, "bad": T.BAD, "warn": T.WARN}.get(kind, T.MUTED)
        self.lbl_status.configure(text=text, foreground=color)

    # ---------------------------------------------------------------- filling
    def refresh(self):
        """Rebuild everything from the system configuration (called when the page is shown, and after motors are selected)."""
        self._end_edit(False)
        cur = self.cb_motor.current()
        keep = self._motor_index[cur] if 0 <= cur < len(self._motor_index) else "none"      # "none": nothing chosen yet (None means Application)
        items, self._motor_index = [APP_ITEM], [None]
        for i, mid, label, mtype in self.mgr.motors():
            items.append("%s  (%s)" % (label, mtype))
            self._motor_index.append(i)
        self._building = True
        self.cb_motor.configure(values=items)
        self.cb_motor.current(self._motor_index.index(keep) if keep != "none" and keep in self._motor_index else (1 if len(items) > 1 else 0))
        self._building = False
        self._rebuild_groups()
        self._fill()
        if len(items) == 1:
            self._status("No motors in the system configuration yet: connect and select motors to see their parameters.")

    def _rebuild_groups(self):
        motor = self._motor()
        counts = self.mgr.counts(motor)
        keep = self._group()
        self._groups = ["All", "Modified"] + self.mgr.groups(P.SCOPE_MOTOR if motor is not None else P.SCOPE_APP)
        self.lst.delete(0, "end")
        for g in self._groups:
            self.lst.insert("end", "%s  (%d)" % (g, counts.get(g, 0)))
        self.lst.selection_set(self._groups.index(keep) if keep in self._groups else 0)

    def _fill(self):
        if self._building:
            return
        motor, g = self._motor(), self._group()
        rows = self.mgr.rows(motor, None if g in ("All", "Modified") else g, self.var_search.get(), self.var_mod.get() or g == "Modified")
        keep = self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        self._rows = {r.name: r for r in rows}
        for r in rows:
            self.tree.insert("", "end", iid=r.name, tags=(r.state,),
                             values=(r.name, _fmt(r.value), _fmt(r.default), _fmt(r.saved), r.units, r.short))
        if keep and keep[0] in self._rows:
            self.tree.selection_set(keep[0])
        self._show_detail()

    def _show_detail(self):
        sel = self.tree.selection()
        text = self.mgr.describe(sel[0], self._motor()) if sel and sel[0] in self._rows else "Select a parameter to read about it. Double-click its value to change it."
        self.txt_detail.configure(state="normal")
        self.txt_detail.delete("1.0", "end")
        self.txt_detail.insert("1.0", text)
        self.txt_detail.configure(state="disabled")

    def _motor_changed(self):
        self._rebuild_groups()
        self._fill()
        self._status("")

    def _group_changed(self):
        self._fill()

    # ---------------------------------------------------------------- editing
    def _begin_edit(self, event):
        iid = self.tree.identify_row(event.y)
        if not iid or self.tree.identify_column(event.x) != "#2" or iid not in self._rows:
            return
        if not self._rows[iid].editable:
            self._status("%s is fixed in the code for now; it is shown so it can be read." % iid, "warn")
            return
        self._end_edit(False)
        d = P.DEFS[iid]
        var = tk.StringVar(value=_fmt(self._rows[iid].value))
        box = self.tree.bbox(iid, "value")
        if not box:                                  # scrolled out of sight
            return
        x, y, w, h = box
        if d.ptype in ("bool", "enum"):
            w_ = ttk.Combobox(self.tree, textvariable=var, values=("on", "off") if d.ptype == "bool" else d.choices, state="readonly")
            w_.bind("<<ComboboxSelected>>", lambda e: self._end_edit(True))
        else:
            w_ = ttk.Entry(self.tree, textvariable=var)
        w_.place(x=x, y=y, width=max(w, 90), height=h)
        w_.focus_set()
        if isinstance(w_, ttk.Entry):
            w_.select_range(0, "end")
        w_.bind("<Return>", lambda e: self._end_edit(True))
        w_.bind("<Escape>", lambda e: self._end_edit(False))
        w_.bind("<FocusOut>", lambda e: self._end_edit(True))
        self._edit = (iid, var, w_)

    def _end_edit(self, commit):
        if not self._edit:
            return
        iid, var, w_ = self._edit
        self._edit = None                           # first, so the FocusOut that destroying the widget causes does nothing
        text = var.get()
        try:
            w_.destroy()
        except tk.TclError:
            pass
        if commit and iid in self._rows and text.strip() != _fmt(self._rows[iid].value):
            ok, msg = self.mgr.set(iid, text, self._motor())
            self._status(msg, "ok" if ok else "bad")
            self._rebuild_groups()
            self._fill()

    # ---------------------------------------------------------------- buttons
    def _selected(self):
        sel = self.tree.selection()
        return sel[0] if sel and sel[0] in self._rows else None

    def _reset_selected(self):
        name = self._selected()
        if not name:
            self._status("Select a parameter first.", "warn")
            return
        ok, msg = self.mgr.reset(name, self._motor())
        self._status(msg, "ok" if ok else "bad")
        self._rebuild_groups()
        self._fill()

    def _reset_group(self):
        g = self._group()
        if g in ("All", "Modified"):
            if not messagebox.askyesno("Reset to defaults", "Reset every parameter shown for this motor to its default?", parent=self):
                return
            n = self.mgr.reset_all(self._motor())
        else:
            if not messagebox.askyesno("Reset to defaults", "Reset the %s group to its defaults?" % g, parent=self):
                return
            n = self.mgr.reset_group(g, self._motor())
        self._status("%d parameter(s) reset to their defaults (not saved yet)." % n, "ok")
        self._rebuild_groups()
        self._fill()

    def _save(self):
        """The application's own save: it first takes the values from the pages, checks the Move settings, and asks for a name when there is none."""
        self.app._save_syscfg()
        self._rebuild_groups()
        self._fill()
        self._status("System configuration saved." if not self.app.syscfg.dirty else "Not saved.", "ok" if not self.app.syscfg.dirty else "warn")

    def _revert(self):
        try:
            n = self.mgr.revert()
        except ValueError as e:
            self._status(str(e), "warn")
            return
        self._rebuild_groups()
        self._fill()
        self._status("Reverted %d motor(s) to the saved file." % n, "ok")

    def _export(self):
        import os
        os.makedirs(PARAMS_DIR, exist_ok=True)
        p = filedialog.asksaveasfilename(parent=self, title="Export parameters", initialdir=os.path.abspath(PARAMS_DIR),
                                         initialfile="axondrive_params.json", defaultextension=".json", filetypes=[("JSON", "*.json")])
        if p:
            n = self.mgr.export_json(p)
            self._status("Exported %d parameter value(s) to %s" % (n, p), "ok")

    def _import(self):
        import os
        p = filedialog.askopenfilename(parent=self, title="Import parameters", initialdir=os.path.abspath(PARAMS_DIR), filetypes=[("JSON", "*.json")])
        if not p:
            return
        try:
            applied, problems = self.mgr.import_json(p)
        except (ValueError, OSError) as e:
            self._status("Import failed: %s" % e, "bad")
            return
        self._rebuild_groups()
        self._fill()
        self._status("Imported %d change(s) from %s%s" % (applied, p, ("; %d problem(s)" % len(problems)) if problems else ""), "warn" if problems else "ok")
        if problems:
            messagebox.showwarning("Import", "Some values were not applied:\n\n" + "\n".join("- " + s for s in problems[:20]) +
                                   ("\n..." if len(problems) > 20 else ""), parent=self)

    # ---------------------------------------------------------------- hooks
    def _dirty(self):
        try:
            self.app._set_cfg_dirty()
        except Exception:
            pass

    def _changed(self, name, motor):
        """A value changed: show it on the pages."""
        self.app.param_changed(motor)
