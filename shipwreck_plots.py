"""Matplotlib drawing helpers shared by the GUIs (no pyplot / no GUI toolkit, so they run headless)."""
import numpy as np

THEME = dict(bg="#03080d", panel="#07131c", line="#1b4a5c", fg="#a8f0d0", dim="#5f9a8c",
             acc="#4fd1ff", ok="#5dff9d", warn="#ffb347", bad="#ff6b5e")
STAGES = ["B", "A", "X", "L", "E", "D", "F", "K"]


def style_axes(ax):
    ax.set_facecolor(THEME["bg"])
    for sp in ax.spines.values(): sp.set_color(THEME["line"])
    ax.tick_params(colors=THEME["dim"])
    ax.xaxis.label.set_color(THEME["dim"]); ax.yaxis.label.set_color(THEME["dim"])
    ax.title.set_color(THEME["acc"])
    ax.grid(True, color=THEME["line"], alpha=.35, linestyle=":")


def draw_stage_plot(ax, values, use_log=True, mc=None, idx=(0, 1, 3, 4, 5, 6, 7), title=None):
    """values: (8,3) low/nominal/high. mc: output of monte_carlo() or None. X is omitted by default."""
    ax.clear(); style_axes(ax)
    idx = list(idx); x = np.arange(len(idx)); y = np.asarray(values)[idx]
    if use_log and (y <= 0).any(): use_log = False
    ax.fill_between(x, y[:, 0], y[:, 2], color=THEME["acc"], alpha=.16, label="Deterministic low-high bounds")
    ax.plot(x, y[:, 0], "--", color=THEME["acc"], lw=1, alpha=.7); ax.plot(x, y[:, 2], "--", color=THEME["acc"], lw=1, alpha=.7)
    if mc is not None:
        S = mc["summary"]
        q = lambda key: np.array([S[STAGES[i]][key] for i in idx])
        ax.fill_between(x, q("p5"), q("p95"), color=THEME["warn"], alpha=.28, label="Monte Carlo 5-95%")
        ax.fill_between(x, q("p25"), q("p75"), color=THEME["warn"], alpha=.45, label="Monte Carlo 25-75%")
        ax.plot(x, q("p50"), "-s", color=THEME["warn"], lw=1.6, ms=4, label="Monte Carlo median")
    ax.plot(x, y[:, 1], "-o", color=THEME["ok"], lw=2.4, ms=5, label="Nominal")
    ax.set_xticks(x); ax.set_xticklabels([STAGES[i] for i in idx], fontweight="bold", color=THEME["acc"])
    ax.set_yscale("log" if use_log else "linear")
    ax.set_ylabel("Vessels / loss events / wrecks"); ax.set_xlabel("Ordered model stages (X exposure omitted)")
    ax.set_title(title or "Population implied by scenario assumptions")
    leg = ax.legend(loc="best", facecolor=THEME["panel"], edgecolor=THEME["line"], fontsize=8)
    for t in leg.get_texts(): t.set_color(THEME["fg"])
    return use_log


def draw_hist(ax, mc, stage="K", values=None):
    ax.clear(); style_axes(ax)
    i = STAGES.index(stage); y = mc["samples"][i]
    ax.hist(y, bins=60, color=THEME["warn"], alpha=.75, edgecolor=THEME["bg"])
    S = mc["summary"][stage]
    for key, c, ls in (("p2.5", THEME["acc"], "--"), ("p50", THEME["ok"], "-"), ("p97.5", THEME["acc"], "--")):
        ax.axvline(S[key], color=c, ls=ls, lw=1.4)
    if values is not None:
        ax.axvline(values[i][1], color="white", ls=":", lw=1.4)
        ax.axvspan(values[i][0], values[i][2], color=THEME["acc"], alpha=.08)
    ax.set_title(f"Monte Carlo distribution of {stage} (n={mc['n']:,})", fontsize=10)
    ax.set_xlabel(stage); ax.set_ylabel("Draws")


def draw_drake_envelopes(fig, res, use_log=False):
    """Mirror of plots 1-4,5-6,7 in shipwreck_drake_uncertainty.m on a 2x2 grid."""
    fig.clear(); fig.set_facecolor(THEME["bg"])
    axs = fig.subplots(2, 2)
    def env(ax, order, data, title):
        ax.clear(); style_axes(ax)
        x = np.arange(len(order)); lo = np.array([data[s][0] for s in order]); nm = np.array([data[s][1] for s in order]); hi = np.array([data[s][2] for s in order])
        ax.fill_between(x, lo, hi, color=THEME["acc"], alpha=.2, label="Full uncertainty range")
        ax.plot(x, lo, "--", color=THEME["acc"], lw=1.3, label="Lower bound"); ax.plot(x, hi, "--", color=THEME["warn"], lw=1.3, label="Upper bound")
        ax.plot(x, nm, "-o", color=THEME["ok"], lw=3, ms=6, label="Nominal")
        ax.set_xticks(x); ax.set_xticklabels(order, color=THEME["acc"], fontweight="bold"); ax.set_yscale("log" if use_log else "linear")
        ax.set_title(title, fontsize=9); ax.set_ylabel("Estimated number")
        leg = ax.legend(fontsize=7, facecolor=THEME["panel"], edgecolor=THEME["line"])
        for t in leg.get_texts(): t.set_color(THEME["fg"])
    env(axs[0, 0], ["L", "E", "D", "F", "K"], res["right"], "L to K: observation pathway")
    env(axs[0, 1], ["L", "X", "A", "B"], res["left"], "L to B: historical maritime population")
    env(axs[1, 0], ["B", "A", "L", "E", "D", "F", "K"], res["stages"], "Complete pathway (X omitted)")
    ax = axs[1, 1]; ax.clear(); style_axes(ax)
    names = [k for k in res["params"] if k != "V"]; lo = np.array([res["params"][k][0] for k in names]); nm = np.array([res["params"][k][1] for k in names]); hi = np.array([res["params"][k][2] for k in names])
    ax.errorbar(np.arange(len(names)), nm, yerr=[nm - lo, hi - nm], fmt="o", color=THEME["ok"], ecolor=THEME["acc"], elinewidth=2, capsize=4, ms=7)
    ax.set_xticks(np.arange(len(names))); ax.set_xticklabels(names, color=THEME["acc"]); ax.set_ylim(0, 1); ax.set_ylabel("Probability")
    ax.set_title("Probability parameters: nominal and ranges (V in table)", fontsize=9)
    fig.tight_layout()


def export_stage_figure(values, use_log, mode, path, mc=None, dpi=300, extra_note=""):
    """PlotShipwreck-style publication export (port of ShipwreckExplorer.exportPlot + plotShipwreck.m).
    White background, 17.8 x 13 cm, axes at [.16 .34 .80 .55], bold nominal over shaded low-high bounds,
    explanatory caption. .pdf = vector, .png = `dpi` (default 300)."""
    import os
    from matplotlib.figure import Figure
    ext = os.path.splitext(path)[1].lower()
    if ext not in (".pdf", ".png"):
        raise ValueError("Choose a .pdf or .png extension.")
    fig = Figure(figsize=(17.8 / 2.54, 13 / 2.54), facecolor="white")
    ax = fig.add_axes([.16, .34, .80, .55])
    idx = [0, 1, 3, 4, 5, 6, 7]; x = np.arange(1, 8); y = np.asarray(values, float)[idx]
    if use_log and (y <= 0).any(): use_log = False           # MATLAB errors here; the GUI falls back to linear
    from matplotlib import font_manager
    have = {f.name for f in font_manager.fontManager.ttflist}
    fam = next((f for f in ("Arial", "Helvetica", "DejaVu Sans") if f in have), "sans-serif")
    font = {"family": fam, "size": 10}
    green = (.12, .44, .37)
    ax.fill_between(x, y[:, 0], y[:, 2], color=(.86, .92, .90), lw=0, label="Deterministic low-high bounds")
    if mc is not None:
        S = mc["summary"]; q = lambda key: np.array([S["BAXLEDFK"[i]][key] for i in idx])
        ax.fill_between(x, q("p5"), q("p95"), color=(.99, .85, .55), alpha=.65, lw=0, label="Monte Carlo 5-95%")
        ax.fill_between(x, q("p25"), q("p75"), color=(.96, .68, .25), alpha=.75, lw=0, label="Monte Carlo 25-75%")
    ax.plot(x, y[:, 1], "-o", color=green, lw=2, ms=5, label="Nominal")
    ax.set_xticks(x); ax.set_xticklabels(["BAXLEDFK"[i] for i in idx], fontdict=font)
    ax.tick_params(labelsize=10); ax.set_xlim(.7, 7.3)
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    ax.set_yscale("log" if use_log else "linear")
    ax.set_ylabel("Vessels / loss events / wrecks", fontdict=font)
    ax.set_xlabel("Ordered model stages (X exposure shown in results table)", fontdict=font)
    ax.set_title("Population implied by scenario assumptions", fontdict=font)
    ax.grid(True, alpha=.12)
    ax.legend(loc="upper center", bbox_to_anchor=(.5, -.20), ncol=3, frameon=False, fontsize=8)
    cap = (f"Mode: {mode}. Inputs are illustrative assumptions.\n"
           "Shading: deterministic marginal bounds" + (" and Monte Carlo percentile bands" if mc is not None else "") +
           ", not confidence intervals.\nX has exposure units and is omitted; see exported tables.")
    if mc is not None: cap += f"\nMonte Carlo: n = {mc['n']:,}, seed {mc['seed']}; bands follow the chosen distributions."
    if extra_note: cap += "\n" + extra_note
    fig.text(.04, .01, cap, fontsize=8, va="bottom", ha="left", family=font["family"])
    if ext == ".pdf": fig.savefig(path, format="pdf")
    else: fig.savefig(path, dpi=dpi, facecolor="white")
    return use_log
