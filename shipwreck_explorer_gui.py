#!/usr/bin/env python3
"""Shipwreck Population Explorer - Python desktop GUI (tkinter + matplotlib).

Port of ShipwreckExplorer.m with a naval 'combat information center' theme and an added
Monte Carlo mode with a distribution per parameter.
Run:  python shipwreck_explorer_gui.py     (needs: python3 with tkinter, numpy, matplotlib)
"""
import copy, csv, json, tkinter as tk
from tkinter import ttk, filedialog, messagebox
import numpy as np
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from shipwreck_model import (default_scenario, compute_shipwreck, mode_default_anchor, relative_bounds,
                             ShipwreckError, PARAM_NAMES, STAGES, DEFINITIONS, UNITS)
from shipwreck_mc import monte_carlo, DISTS
from shipwreck_plots import THEME as T, draw_stage_plot, draw_hist, export_stage_figure

MEANINGS = ["Active-service fraction", "Mean exposure per active vessel", "Loss per exposure unit",
            "Preservation fraction", "Detectability fraction", "Discovery fraction", "Documentation fraction"]
MODES = {"Forward from B": "forward", "Centered on L": "centered", "Inverse from K": "inverse"}
BANNER = ("B > A > X > L > E > D > F > K  |  Illustrative scenario explorer. "
          "3,000,000 and 94,000 are unverified starting assumptions.")
STATUS = ("X = cumulative exposure, not vessels. Deterministic bounds are marginal extrema, not confidence intervals. "
          "Monte Carlo draws are joint scenarios from the chosen distributions.")


def fmt(x):
    return "0" if x == 0 else (f"{x:.6e}" if abs(x) >= 1e15 or abs(x) < 1e-3 else f"{x:,.2f}" if abs(x) >= 100 else f"{x:.5g}")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Shipwreck Population Explorer - CIC")
        self.geometry("1320x900"); self.configure(bg=T["bg"])
        self.S = default_scenario(); self.R = compute_shipwreck(self.S); self.MC = None
        self._style(); self._build(); self.sync(); self.refresh()

    # ---------- look ----------
    def _style(self):
        st = ttk.Style(self); st.theme_use("clam")
        st.configure(".", background=T["panel"], foreground=T["fg"], fieldbackground="#020a10", bordercolor=T["line"],
                     lightcolor=T["line"], darkcolor=T["line"], font=("Menlo", 10))
        st.configure("TFrame", background=T["panel"]); st.configure("TLabel", background=T["panel"], foreground=T["fg"])
        st.configure("Dim.TLabel", foreground=T["dim"]); st.configure("Hd.TLabel", foreground=T["acc"], font=("Menlo", 12, "bold"))
        st.configure("TButton", background=T["bg"], foreground=T["acc"], padding=4); st.map("TButton", background=[("active", T["line"])])
        st.configure("TNotebook", background=T["bg"]); st.configure("TNotebook.Tab", background=T["panel"], foreground=T["dim"], padding=(10, 4))
        st.map("TNotebook.Tab", foreground=[("selected", T["acc"])])
        st.configure("Treeview", background="#020a10", foreground=T["fg"], fieldbackground="#020a10", rowheight=24)
        st.configure("Treeview.Heading", background=T["line"], foreground=T["acc"])
        st.configure("TCheckbutton", background=T["panel"], foreground=T["fg"])
        st.configure("TLabelframe", background=T["panel"], bordercolor=T["line"]); st.configure("TLabelframe.Label", background=T["panel"], foreground=T["acc"])

    # ---------- layout ----------
    def _build(self):
        ttk.Label(self, text="SHIPWRECK POPULATION EXPLORER", style="Hd.TLabel").pack(anchor="w", padx=10, pady=(8, 0))
        ttk.Label(self, text=BANNER, style="Dim.TLabel").pack(anchor="w", padx=10)
        top = ttk.LabelFrame(self, text=" MISSION CONTROL "); top.pack(fill="x", padx=8, pady=6)
        ttk.Label(top, text="Model mode").grid(row=0, column=0, sticky="w", padx=4)
        self.mode = ttk.Combobox(top, values=list(MODES), state="readonly", width=16); self.mode.grid(row=1, column=0, padx=4, pady=2)
        self.mode.bind("<<ComboboxSelected>>", lambda e: self.change_mode())
        self.anc = []
        for j, lab in enumerate(["Anchor low", "Anchor nominal", "Anchor high"]):
            ttk.Label(top, text=lab).grid(row=0, column=1 + j, sticky="w", padx=4)
            v = tk.StringVar(); e = ttk.Entry(top, textvariable=v, width=14, justify="right"); e.grid(row=1, column=1 + j, padx=4)
            e.bind("<Return>", lambda ev: self.edit()); e.bind("<FocusOut>", lambda ev: self.edit()); self.anc.append(v)
        ttk.Label(top, text="Anchor distribution").grid(row=0, column=4, sticky="w", padx=4)
        self.anc_dist = ttk.Combobox(top, values=DISTS, state="readonly", width=11); self.anc_dist.set("fixed"); self.anc_dist.grid(row=1, column=4, padx=4)
        ttk.Label(top, text="Anchor provenance / scope").grid(row=0, column=5, sticky="w", padx=4)
        self.aprov = tk.StringVar(); e = ttk.Entry(top, textvariable=self.aprov, width=48); e.grid(row=1, column=5, padx=4)
        e.bind("<Return>", lambda ev: self.edit()); e.bind("<FocusOut>", lambda ev: self.edit())
        self.log = tk.BooleanVar(value=True); ttk.Checkbutton(top, text="Logarithmic scale", variable=self.log, command=self.refresh).grid(row=1, column=6, padx=8)
        ttk.Button(top, text="Reset defaults", command=lambda: self.commit(default_scenario())).grid(row=1, column=7, padx=4)

        pf = ttk.LabelFrame(self, text=" PARAMETERS - low / nominal / high uncertainty and Monte Carlo distribution "); pf.pack(fill="x", padx=8)
        for c, h in enumerate(["Param", "Meaning", "Low", "Nominal", "High", "Distribution", "Provenance / scope / rationale"]):
            ttk.Label(pf, text=h, style="Dim.TLabel").grid(row=0, column=c, sticky="w", padx=3)
        self.pv, self.dv, self.prv = [], [], []
        for i, n in enumerate(PARAM_NAMES):
            ttk.Label(pf, text=n, foreground=T["acc"]).grid(row=i + 1, column=0, sticky="w", padx=3)
            ttk.Label(pf, text=MEANINGS[i]).grid(row=i + 1, column=1, sticky="w", padx=3)
            row = []
            for c in range(3):
                v = tk.StringVar(); e = ttk.Entry(pf, textvariable=v, width=12, justify="right"); e.grid(row=i + 1, column=2 + c, padx=3, pady=1)
                e.bind("<Return>", lambda ev: self.edit()); e.bind("<FocusOut>", lambda ev: self.edit()); row.append(v)
            self.pv.append(row)
            d = ttk.Combobox(pf, values=DISTS, state="readonly", width=11); d.set("pert"); d.grid(row=i + 1, column=5, padx=3); self.dv.append(d)
            pr = tk.StringVar(); e = ttk.Entry(pf, textvariable=pr, width=52); e.grid(row=i + 1, column=6, padx=3, sticky="we")
            e.bind("<Return>", lambda ev: self.edit()); e.bind("<FocusOut>", lambda ev: self.edit()); self.prv.append(pr)

        mc = ttk.LabelFrame(self, text=" MONTE CARLO "); mc.pack(fill="x", padx=8, pady=6)
        self.nsamp = tk.StringVar(value="20000"); self.seed = tk.StringVar(value="12345"); self.kz = tk.StringVar(value="1.96")
        for c, (lab, var, w) in enumerate([("Samples", self.nsamp, 9), ("Seed", self.seed, 9), ("Normal/lognormal: bounds = +/- k sigma, k", self.kz, 6)]):
            ttk.Label(mc, text=lab).grid(row=0, column=2 * c, padx=4); ttk.Entry(mc, textvariable=var, width=w).grid(row=0, column=2 * c + 1, padx=4)
        ttk.Button(mc, text="Run Monte Carlo", command=self.run_mc).grid(row=0, column=6, padx=8)
        ttk.Button(mc, text="Clear MC", command=self.clear_mc).grid(row=0, column=7, padx=4)
        ttk.Label(mc, text="Histogram stage").grid(row=0, column=8, padx=4)
        self.hstage = ttk.Combobox(mc, values=STAGES, state="readonly", width=3); self.hstage.set("K"); self.hstage.grid(row=0, column=9)
        self.hstage.bind("<<ComboboxSelected>>", lambda e: self.refresh())
        ttk.Button(mc, text="Set all distributions...", command=self.set_all).grid(row=0, column=10, padx=8)
        self.setall = ttk.Combobox(mc, values=DISTS, state="readonly", width=11); self.setall.set("pert"); self.setall.grid(row=0, column=11)

        body = ttk.Frame(self); body.pack(fill="both", expand=True, padx=8)
        self.fig = Figure(figsize=(8, 3.6), facecolor=T["bg"]); self.ax1, self.ax2 = self.fig.subplots(1, 2, gridspec_kw={"width_ratios": [3, 2]})
        self.canvas = FigureCanvasTkAgg(self.fig, master=body); self.canvas.get_tk_widget().pack(side="left", fill="both", expand=True)
        cols = ("Stage", "Definition", "Unit", "Det Low", "Det Nominal", "Det High", "MC P2.5", "MC Median", "MC P97.5")
        self.tree = ttk.Treeview(body, columns=cols, show="headings", height=9)
        for c, w in zip(cols, (50, 150, 100, 100, 110, 100, 100, 100, 100)):
            self.tree.heading(c, text=c); self.tree.column(c, width=w, anchor="e" if c not in ("Stage", "Definition", "Unit") else "w")
        self.tree.pack(side="right", fill="y")
        bar = ttk.Frame(self); bar.pack(fill="x", padx=8, pady=4)
        for txt, cmd in [("Save scenario", self.save), ("Load scenario", self.load), ("Export CSV", self.export_csv),
                         ("Export plot", self.export_plot), ("Restore +/-15% bounds", self.rel)]:
            ttk.Button(bar, text=txt, command=cmd).pack(side="left", padx=3)
        self.status = ttk.Label(self, text=STATUS, style="Dim.TLabel", wraplength=1280); self.status.pack(anchor="w", padx=10, pady=(0, 6))

    # ---------- state <-> widgets ----------
    def sync(self):
        s = self.S; self.mode.set([k for k, v in MODES.items() if v == s["mode"]][0])
        for j in range(3): self.anc[j].set(repr(float(s["anchor"][j])))
        self.aprov.set(s["anchorProvenance"])
        for i in range(7):
            for c in range(3): self.pv[i][c].set(repr(float(s["parameters"][i][c])))
            self.prv[i].set(s["provenance"][i])

    def read(self):
        s = copy.deepcopy(self.S); s["mode"] = MODES[self.mode.get()]
        s["anchor"] = [float(v.get()) for v in self.anc]; s["anchorProvenance"] = self.aprov.get()
        s["parameters"] = np.array([[float(v.get()) for v in row] for row in self.pv]); s["provenance"] = [v.get() for v in self.prv]
        return s

    def commit(self, s):
        try:
            self.R = compute_shipwreck(s); self.S = s; self.MC = None
        except (ShipwreckError, ValueError) as e:
            messagebox.showerror("Invalid scenario", str(e))
        self.sync(); self.refresh()

    def edit(self):
        try: s = self.read()
        except ValueError:
            messagebox.showerror("Invalid input", "Enter finite numbers in every numeric field."); self.sync(); return
        if (np.allclose(s["parameters"], self.S["parameters"], rtol=0, atol=0) and s["anchor"] == list(self.S["anchor"])
                and s["provenance"] == self.S["provenance"] and s["anchorProvenance"] == self.S["anchorProvenance"]): return
        self.commit(s)

    def change_mode(self):
        try: s = self.read()
        except ValueError: s = copy.deepcopy(self.S); s["mode"] = MODES[self.mode.get()]
        s["anchor"] = mode_default_anchor(s["mode"]); s["anchorProvenance"] = "Illustrative starting assumption; source verification pending"
        self.commit(s)

    def rel(self):
        s = copy.deepcopy(self.S); s["parameters"] = relative_bounds(s); self.commit(s)

    def set_all(self):
        for d in self.dv: d.set(self.setall.get())
        self.anc_dist.set(self.setall.get())

    # ---------- Monte Carlo ----------
    def run_mc(self):
        try:
            self.edit(); n = int(float(self.nsamp.get())); seed = int(float(self.seed.get())); k = float(self.kz.get())
            if not (2 <= n <= 5_000_000): raise ValueError("Samples must be between 2 and 5,000,000.")
            self.MC = monte_carlo(self.S, [d.get() for d in self.dv] + [self.anc_dist.get()], n=n, seed=seed, k=k)
        except (ShipwreckError, ValueError) as e:
            messagebox.showerror("Monte Carlo failed", str(e)); self.MC = None
        self.refresh()

    def clear_mc(self): self.MC = None; self.refresh()

    # ---------- drawing ----------
    def refresh(self):
        use_log = draw_stage_plot(self.ax1, self.R["values"], self.log.get(), self.MC)
        self.log.set(use_log)
        if self.MC: draw_hist(self.ax2, self.MC, self.hstage.get(), self.R["values"])
        else:
            self.ax2.clear(); self.ax2.set_facecolor(T["bg"]); self.ax2.set_title("Run Monte Carlo to see the distribution", color=T["dim"], fontsize=10)
            self.ax2.tick_params(colors=T["line"])
        self.fig.tight_layout(); self.canvas.draw_idle()
        self.tree.delete(*self.tree.get_children())
        for i, r in enumerate(self.R["values"]):
            m = self.MC["summary"][STAGES[i]] if self.MC else None
            self.tree.insert("", "end", values=(STAGES[i], DEFINITIONS[i], UNITS[i], fmt(r[0]), fmt(r[1]), fmt(r[2]),
                                                fmt(m["p2.5"]) if m else "", fmt(m["p50"]) if m else "", fmt(m["p97.5"]) if m else ""))

    # ---------- files ----------
    def save(self):
        f = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("Scenario JSON", "*.json")])
        if not f: return
        try:
            s = copy.deepcopy(self.S); s["parameters"] = np.asarray(s["parameters"]).tolist()
            s["distributions"] = [d.get() for d in self.dv] + [self.anc_dist.get()]
            with open(f, "w") as fh: json.dump(s, fh)
        except OSError as e: messagebox.showerror("Save failed", str(e))

    def load(self):
        f = filedialog.askopenfilename(filetypes=[("Scenario JSON", "*.json")])
        if not f: return
        try:
            s = json.load(open(f)); s["parameters"] = np.array(s["parameters"], float); s["anchor"] = [float(x) for x in np.ravel(s["anchor"])]
            s["parameterNames"] = list(s["parameterNames"]); s["provenance"] = list(s["provenance"])
            if len(s["provenance"]) != 7 or not isinstance(s["anchorProvenance"], str): raise ValueError("Scenario provenance fields are invalid.")
            for d, name in zip(self.dv + [self.anc_dist], s.get("distributions", [])):
                if name in DISTS: d.set(name)
            self.commit(s)
        except (OSError, ValueError, KeyError, ShipwreckError) as e: messagebox.showerror("Load failed", str(e))

    def export_csv(self):
        f = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if not f: return
        try:
            with open(f, "w", newline="") as fh:
                w = csv.writer(fh); extra = ["MC_mean", "MC_sd", "MC_P2.5", "MC_P5", "MC_P25", "MC_P50", "MC_P75", "MC_P95", "MC_P97.5"] if self.MC else []
                w.writerow(["Stage", "Definition", "Unit", "Low", "Nominal", "High", "Mode", "BoundsMeaning", "AnchorProvenance"] + extra)
                for i, r in enumerate(self.R["values"]):
                    row = [STAGES[i], DEFINITIONS[i], UNITS[i], repr(float(r[0])), repr(float(r[1])), repr(float(r[2])), self.S["mode"],
                           "Deterministic marginal bounds, not confidence intervals", self.S["anchorProvenance"]]
                    if self.MC:
                        m = self.MC["summary"][STAGES[i]]; row += [repr(float(m[k])) for k in ("mean", "sd", "p2.5", "p5", "p25", "p50", "p75", "p95", "p97.5")]
                    w.writerow(row)
            base = f[:-4] if f.lower().endswith(".csv") else f
            with open(base + "_parameters.csv", "w", newline="") as fh:
                w = csv.writer(fh); w.writerow(["Parameter", "Low", "Nominal", "High", "Distribution", "Provenance"])
                for i, n in enumerate(PARAM_NAMES): w.writerow([n, *[repr(float(x)) for x in self.S["parameters"][i]], self.dv[i].get(), self.S["provenance"][i]])
        except OSError as e: messagebox.showerror("Export failed", str(e))

    def export_plot(self):
        """PlotShipwreck-style export: 178 x 130 mm, white, vector PDF or 300 dpi PNG."""
        f = filedialog.asksaveasfilename(defaultextension=".png", filetypes=[("300 dpi PNG", "*.png"), ("Vector PDF", "*.pdf")])
        if not f: return
        try: export_stage_figure(self.R["values"], self.log.get(), self.S["mode"], f, mc=self.MC)
        except (OSError, ValueError) as e: messagebox.showerror("Export failed", str(e))


if __name__ == "__main__":
    App().mainloop()
