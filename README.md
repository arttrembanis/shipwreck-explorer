# Shipwreck Explorer (Python)

Python port of the MATLAB Shipwreck Explorer: a nested-population model B > A > X > L > E > D > F > K
(ships built, active vessels, cumulative exposure, ships lost, extant, detectable, found, documented wrecks).
Parameters (P_A, V, P_L, P_S, P_D, P_F, P_K) are low / nominal / high triples; results are deterministic
marginal bounds, not confidence intervals. Three modes: forward (anchor B), centered (anchor L), inverse (anchor K).

| File | Purpose |
|---|---|
| shipwreck_model.py | Port of computeShipwreck.m and defaultScenario.m |
| shipwreck_mc.py | Monte Carlo engine: fixed, uniform, triangular, pert, normal, lognormal per parameter |
| shipwreck_plots.py | Matplotlib helpers, including the PlotShipwreck-style publication export |
| shipwreck_explorer_gui.py | Desktop GUI (tkinter + matplotlib) |
| verify_python.py | Port of testComputeShipwreck.m plus the MATLAB tes01.csv export values (9 checks) |
| gui_smoke_test.py | GUI callbacks run headless with tkinter stubbed |
| shipwreck_explorer.html | Self-contained copy of the Claude artifact (naval command-center interface) |

## Run
Python 3.9+, numpy, matplotlib, tkinter (Debian/Ubuntu: `sudo apt install python3-tk`).

    python shipwreck_explorer_gui.py
    python verify_python.py && python gui_smoke_test.py

## Monte Carlo
Each parameter and the anchor takes a distribution built from its low / nominal / high triple (normal and lognormal
use low/high = +/- k sigma, default k = 1.96, truncated). Every draw is one joint scenario, so it lies inside the
deterministic bounds. Percentile bands describe the chosen distributions; they are not confidence intervals.

## Export plot
Follows PlotShipwreck.m: 17.8 x 13 cm, white background, shaded bounds, bold nominal line, X omitted, caption below the
axes; vector PDF or 300 dpi PNG (Monte Carlo band added after a run).

## Validation status
Executed: both test scripts pass; Python and the artifact's JavaScript agree on 400 random scenarios; MC means match
analytic values. Not executed: the tkinter window itself (built without a display) and MATLAB (the reference is the
exported tes01.csv and the MATLAB README arithmetic). Open the GUI once on a desktop before relying on it.

Companion project: shipwreck-drake (bidirectional model anchored on ships lost).
