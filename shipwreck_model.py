"""Python port of computeShipwreck.m / defaultScenario.m (Shipwreck Population Explorer).

Stages: B > A > X > L > E > D > F > K, linked by the 7 parameters
P_A, V, P_L, P_S, P_D, P_F, P_K.  Columns are low / nominal / high marginal bounds
(deterministic box extrema, not confidence intervals).
"""
import math
import numpy as np

PARAM_NAMES = ["P_A", "V", "P_L", "P_S", "P_D", "P_F", "P_K"]
STAGES = ["B", "A", "X", "L", "E", "D", "F", "K"]
DEFINITIONS = ["Ships built", "Active vessels", "Cumulative exposure", "Loss events",
               "Extant wrecks", "Detectable wrecks", "Found wrecks", "Documented wrecks"]
UNITS = ["vessels", "vessels", "exposure units", "events", "wrecks", "wrecks", "wrecks", "wrecks"]
MODE_INDEX = {"forward": 1, "centered": 4, "inverse": 8}   # MATLAB 1-based anchor row


class ShipwreckError(Exception):
    def __init__(self, ident, msg):
        super().__init__(msg)
        self.ident = ident


def default_scenario():
    n = np.array([.85, 20, .015, .4, .6, .5, .8])
    p = np.column_stack([n * .85, n, n * 1.15])
    for i in [0, 2, 3, 4, 5, 6]:                      # MATLAB rows [1 3:7]
        p[i, 2] = min(1.0, p[i, 2])
    return {"schemaVersion": 1, "mode": "centered", "anchor": [3e6, 3e6, 3e6],
            "anchorProvenance": "Illustrative starting assumption; source verification pending",
            "parameterNames": list(PARAM_NAMES), "parameters": p,
            "provenance": ["Illustrative; replace with citation, scope and rationale"] * 7}


def compute_shipwreck(s):
    if s["schemaVersion"] != 1:
        raise ShipwreckError("Shipwreck:Schema", "Unsupported scenario schema version; expected 1.")
    if list(s["parameterNames"]) != PARAM_NAMES:
        raise ShipwreckError("Shipwreck:Schema", "Parameter order must be P_A,V,P_L,P_S,P_D,P_F,P_K.")
    p = np.asarray(s["parameters"], float)
    anc = np.asarray(s["anchor"], float)
    if p.shape != (7, 3) or anc.shape != (3,) or not np.all(np.isfinite(p)) or not np.all(np.isfinite(anc)) \
            or (p < 0).any() or (anc < 0).any():
        raise ShipwreckError("Shipwreck:Schema", "Parameters/anchor must be finite, nonnegative, 7x3 and 1x3.")
    if np.any((p[:, 0] > p[:, 1]) | (p[:, 1] > p[:, 2])) or np.any(np.diff(anc) < 0):
        raise ShipwreckError("Shipwreck:Order", "Require low <= nominal <= high for every input.")
    if np.any(p[[0, 2, 3, 4, 5, 6], :] > 1):
        raise ShipwreckError("Shipwreck:Probability", "Probabilities must be between zero and one.")
    if s["mode"] not in MODE_INDEX:
        raise ShipwreckError("Shipwreck:Mode", "Unknown model mode.")
    a = MODE_INDEX[s["mode"]]                          # 1-based
    if np.any(p[0:a - 1, 0] <= 0):
        raise ShipwreckError("Shipwreck:ZeroDivision",
                             "Backward inference requires strictly positive lower bounds for every divisor.")
    y = np.zeros((8, 3))
    y[a - 1, :] = anc
    with np.errstate(over="ignore", invalid="ignore"):
        for i in range(a, 8):                          # forward: y(i+1)=y(i).*p(i)
            y[i, :] = y[i - 1, :] * p[i - 1, :]
        for i in range(a - 1, 0, -1):                  # backward: y(i)=y(i+1)./p(i,[3 2 1])
            y[i - 1, :] = y[i, :] / p[i - 1, ::-1]
    if not np.all(np.isfinite(y)):
        raise ShipwreckError("Shipwreck:Overflow", "Inputs produce nonfinite outputs; reduce their magnitude.")
    return {"values": y, "anchorIndex": a}


def mode_default_anchor(mode):
    n = {"forward": 3_000_000 / (.85 * 20 * .015), "centered": 3_000_000.0, "inverse": 94_000.0}[mode]
    return [n, n, n]


def relative_bounds(s, frac=.15):
    p = np.asarray(s["parameters"], float)
    n = p[:, 1]
    q = np.column_stack([n * (1 - frac), n, n * (1 + frac)])
    for i in [0, 2, 3, 4, 5, 6]:
        q[i, 2] = min(1.0, q[i, 2])
    return q


# ---------------------------------------------------------------------------
# Drake-uncertainty model (shipwreck_drake_uncertainty.m)
#   L fixed; one relative uncertainty u for the probabilities; V fixed by default.
#   min = max(0|eps, nom*(1-u)), max = min(1, nom*(1+u)); P_L and P_A mins are floored at eps.
# The bounds are then propagated exactly like the 'centered' Explorer mode, so the
# Explorer engine is reused (and cross-checked against a literal transcription below).
# ---------------------------------------------------------------------------
EPS = float(np.finfo(float).eps)
DRAKE_NOMINAL = {"P_A": .85, "V": 20.0, "P_L": .015, "P_S": .4, "P_D": .6, "P_F": .5, "P_K": .8}


def drake_ranges(nominal, u=0.15, overrides=None):
    """Return 7x3 [min, nom, max]. overrides: {param: relative uncertainty}; V defaults to 0 (fixed)."""
    ov = {"V": 0.0, **(overrides or {})}
    out = []
    for name in PARAM_NAMES:
        n, uu = float(nominal[name]), float(ov.get(name, u))
        lo, hi = n * (1 - uu), n * (1 + uu)
        if name != "V":
            floor = EPS if name in ("P_L", "P_A") else 0.0
            lo, hi = max(floor, lo), min(1.0, hi)
        out.append([lo, n, hi])
    return np.array(out)


def drake_scenario(L=3_000_000.0, nominal=None, u=0.15, overrides=None):
    s = default_scenario()
    s["mode"] = "centered"
    s["anchor"] = [float(L)] * 3
    s["parameters"] = drake_ranges(nominal or DRAKE_NOMINAL, u, overrides)
    s["anchorProvenance"] = "L fixed (Drake uncertainty model)"
    return s


def drake_literal(L, nom, u):
    """Literal transcription of shipwreck_drake_uncertainty.m sections 3-7 (independent of the engine)."""
    mn = lambda x: max(0, x * (1 - u)); mx = lambda x: min(1, x * (1 + u))
    PS0, PS1 = mn(nom["P_S"]), mx(nom["P_S"]); PD0, PD1 = mn(nom["P_D"]), mx(nom["P_D"])
    PF0, PF1 = mn(nom["P_F"]), mx(nom["P_F"]); PK0, PK1 = mn(nom["P_K"]), mx(nom["P_K"])
    PL0, PL1 = max(EPS, nom["P_L"] * (1 - u)), min(1, nom["P_L"] * (1 + u))
    PA0, PA1 = max(EPS, nom["P_A"] * (1 - u)), min(1, nom["P_A"] * (1 + u))
    V = nom["V"]
    E = [L * PS0, L * nom["P_S"], L * PS1]
    D = [E[0] * PD0, E[1] * nom["P_D"], E[2] * PD1]
    F = [D[0] * PF0, D[1] * nom["P_F"], D[2] * PF1]
    K = [F[0] * PK0, F[1] * nom["P_K"], F[2] * PK1]
    X = [L / PL1, L / nom["P_L"], L / PL0]
    A = [X[0] / V, X[1] / V, X[2] / V]
    B = [A[0] / PA1, A[1] / nom["P_A"], A[2] / PA0]
    return {"B": B, "A": A, "X": X, "L": [L] * 3, "E": E, "D": D, "F": F, "K": K}
