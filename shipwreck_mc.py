"""Monte Carlo complement to the deterministic marginal bounds.

Each parameter (and the anchor) gets a distribution; the nested populations are
propagated sample-by-sample with the SAME stage logic as computeShipwreck.m
(forward products, backward divisions), so every draw is one *joint* scenario.

Distributions (per parameter), defined from the low / nominal / high triple:
  fixed        constant at nominal
  uniform      U(low, high)
  triangular   Tri(low, nominal, high)                     (mode = nominal)
  pert         modified-PERT/Beta on [low,high], mode=nominal, lambda=4
  normal       mean=nominal, low/high = +/- k sigma (k default 1.96), truncated to [low,high]
  lognormal    median=nominal, low/high = +/- k sigma in log space (needs low>0), truncated
"""
import numpy as np
from shipwreck_model import MODE_INDEX, PARAM_NAMES, ShipwreckError, compute_shipwreck

DISTS = ["fixed", "uniform", "triangular", "pert", "normal", "lognormal"]
PCTS = (2.5, 5, 25, 50, 75, 95, 97.5)


def sample(dist, lo, nom, hi, n, rng, k=1.96):
    if hi < lo or not (lo <= nom <= hi):
        raise ShipwreckError("Shipwreck:Order", "Require low <= nominal <= high for every input.")
    if dist == "fixed" or hi == lo:
        return np.full(n, float(nom))
    if dist == "uniform":
        return rng.uniform(lo, hi, n)
    if dist == "triangular":
        if nom == lo == hi: return np.full(n, nom)
        return rng.triangular(lo, nom, hi, n)
    if dist == "pert":
        lam = 4.0
        a = 1 + lam * (nom - lo) / (hi - lo)
        b = 1 + lam * (hi - nom) / (hi - lo)
        return lo + (hi - lo) * rng.beta(a, b, n)
    if dist == "normal":
        sd = (hi - lo) / (2 * k)
        out = rng.normal(nom, sd, n)
        for _ in range(100):                       # truncate by resampling
            bad = (out < lo) | (out > hi)
            if not bad.any(): break
            out[bad] = rng.normal(nom, sd, bad.sum())
        return np.clip(out, lo, hi)
    if dist == "lognormal":
        if lo <= 0:
            raise ShipwreckError("Shipwreck:Dist", "Lognormal needs a strictly positive lower bound.")
        sd = (np.log(hi) - np.log(lo)) / (2 * k)
        out = np.exp(rng.normal(np.log(nom), sd, n))
        for _ in range(100):
            bad = (out < lo) | (out > hi)
            if not bad.any(): break
            out[bad] = np.exp(rng.normal(np.log(nom), sd, bad.sum()))
        return np.clip(out, lo, hi)
    raise ShipwreckError("Shipwreck:Dist", f"Unknown distribution {dist!r}.")


def monte_carlo(s, dists, n=20000, seed=12345, k=1.96):
    """s: scenario dict (same schema as compute_shipwreck). dists: list of 7 names + anchor name.
    Returns dict: samples (8,n), summary {stage: {mean, sd, pXX...}}, deterministic values."""
    det = compute_shipwreck(s)["values"]            # validates scenario (raises on bad input)
    if len(dists) != 8:
        raise ShipwreckError("Shipwreck:Dist", "Need 7 parameter distributions plus one for the anchor.")
    rng = np.random.default_rng(seed)
    p = np.asarray(s["parameters"], float); an = np.asarray(s["anchor"], float)
    draws = np.column_stack([sample(dists[i], *p[i], n, rng, k) for i in range(7)])   # (n,7)
    anchor = sample(dists[7], *an, n, rng, k)
    a = MODE_INDEX[s["mode"]]
    y = np.zeros((8, n)); y[a - 1] = anchor
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        for i in range(a, 8):
            y[i] = y[i - 1] * draws[:, i - 1]
        for i in range(a - 1, 0, -1):
            y[i - 1] = y[i] / draws[:, i - 1]
    if not np.all(np.isfinite(y)):
        raise ShipwreckError("Shipwreck:Overflow",
                             "Draws produced nonfinite values (a divisor sampled as 0). Raise the lower bounds.")
    summ = {}
    for i, st in enumerate("BAXLEDFK"):
        row = {"mean": float(y[i].mean()), "sd": float(y[i].std(ddof=1)) if n > 1 else 0.0}
        for q, v in zip(PCTS, np.percentile(y[i], PCTS)):
            row[f"p{q:g}"] = float(v)
        summ[st] = row
    return {"samples": y, "summary": summ, "deterministic": det, "n": n, "seed": seed}
