"""The Settings window: how AxonDrive starts and looks - default mode, units, color theme. See appsettings.py.

These are settings of the program on this computer, not parameters of a robot: the robot's gains, limits, home and hardware setup are
in Configure, and are saved with its system configuration. A setting that differs from its default is shown bold in the accent color,
the same way the Parameters page shows a changed parameter.
"""
import tkinter as tk
from tkinter import ttk, messagebox

from . import appsettings as A
from . import theme as T
from .theme import ACCENT, MUTED, TEXT


class SettingsFrame(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.vars, self.rows = {}, {}
        ttk.Label(self, text="Settings", font=("TkDefaultFont", 15, "bold")).pack(anchor="w", padx=16, pady=(14, 0))
        ttk.Label(self, foreground=MUTED, wraplength=760, justify="left",
                  text="How AxonDrive starts and looks on this computer. These are not robot parameters: gains, limits, home and the motor and "
                       "sensor setup are in Configure and are saved with the robot's system configuration.").pack(anchor="w", padx=16, pady=(2, 10))
        body = ttk.Frame(self); body.pack(fill="both", expand=True, padx=16)
        for group in A.GROUPS:
            box = ttk.LabelFrame(body, text=group); box.pack(fill="x", pady=(0, 10))
            for s in [x for x in A.SETTINGS if x.group == group]:
                self._build_row(box, s)
        bar = ttk.Frame(self); bar.pack(fill="x", padx=16, pady=(0, 6))
        self.btn_reset = ttk.Button(bar, text="Reset all to defaults", command=self.reset_all); self.btn_reset.pack(side="left")
        self.btn_restart = ttk.Button(bar, text="Restart now to apply the theme", command=self.restart)
        self.lbl_msg = ttk.Label(self, text="", foreground=MUTED, wraplength=760, justify="left"); self.lbl_msg.pack(anchor="w", padx=16, pady=(0, 10))
        self.refresh()

    def _build_row(self, box, s):
        row = ttk.Frame(box); row.pack(fill="x", padx=10, pady=6)
        lab = ttk.Label(row, text=s.label, width=16); lab.pack(side="left", anchor="n")
        mid = ttk.Frame(row); mid.pack(side="left", fill="x", expand=True)
        var = tk.StringVar(value=A.get(s.key)); self.vars[s.key] = var
        line = ttk.Frame(mid); line.pack(anchor="w")
        for c in s.choices:
            ttk.Radiobutton(line, text=c.capitalize() if len(c) > 3 else c, value=c, variable=var, command=lambda k=s.key: self._chose(k)).pack(side="left", padx=(0, 14))
        mark = ttk.Label(line, text=""); mark.pack(side="left", padx=(8, 0))
        ttk.Label(mid, text=s.short, foreground=MUTED, wraplength=640, justify="left").pack(anchor="w", pady=(2, 0))
        self.rows[s.key] = (lab, mark)

    def _chose(self, key):
        ok, msg = A.set_value(key, self.vars[key].get())
        if ok:
            self.app.apply_setting(key, self.vars[key].get())
        self.lbl_msg.configure(text=msg, foreground=TEXT if ok else "red")
        self.refresh()

    def refresh(self):
        for s in A.SETTINGS:
            v = A.get(s.key)
            self.vars[s.key].set(v)
            lab, mark = self.rows[s.key]
            if A.is_default(s.key):
                lab.configure(font=("TkDefaultFont", 10)); mark.configure(text="default", foreground=MUTED)
            else:
                lab.configure(font=("TkDefaultFont", 10, "bold")); mark.configure(text="changed from default (%s)" % s.default, foreground=ACCENT)
        if A.get("theme") != T.NAME:
            self.btn_restart.pack(side="left", padx=10)
        else:
            self.btn_restart.pack_forget()

    def reset_all(self):
        n = A.reset_all()
        for s in A.SETTINGS:
            self.app.apply_setting(s.key, A.get(s.key))
        self.lbl_msg.configure(text="%d setting%s reset to the default." % (n, "" if n == 1 else "s") if n else "Every setting is already at its default.", foreground=TEXT)
        self.refresh()

    def restart(self):
        self.app.restart_app()
