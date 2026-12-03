"""Equal-product demand and stratified participant cluster bootstrap."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .data import ARMS, tax_rate

CONTRASTS = ((1, 0), (3, 0), (3, 1))


def subject_curves(d: pd.DataFrame, prices: np.ndarray) -> tuple[dict, dict]:
    """One vector per participant; all products and both stages travel together.

    Full 20-product panels make mean(participant mean(product)) algebraically
    equal to mean(product mean(participant)). No item or price market weights.
    """
    arrays, ids = {}, {}
    for arm in ARMS:
        s = d.loc[d.taxsize == arm].sort_values(["id", "number"])
        if s.duplicated(["id", "number"]).any() or not (s.groupby("id").size() == 20).all():
            raise ValueError("Demand needs one response to each of 20 products per person")
        ids[arm] = s.id.unique()
        n = len(ids[arm])
        tau = tax_rate(s)
        vals = [s.p1.to_numpy()*(1+tau), s.p2.to_numpy(),
                s.up1.to_numpy()*(1+tau), s.up2.to_numpy()]
        arrays[arm] = np.stack([(v[:, None] >= prices).reshape(n, 20, len(prices)).mean(axis=1)
                               for v in vals] +
                              [(v[:, None] > prices).reshape(n, 20, len(prices)).mean(axis=1)
                               for v in vals[:2]], axis=1)
    return arrays, ids


def bootstrap_means(arrays: dict, repetitions: int, seed: int) -> dict:
    """Multinomial counts are exactly equivalent to resampling whole subjects."""
    rng = np.random.default_rng(seed)
    draws = {}
    for arm in ARMS:
        a = arrays[arm]
        n = len(a)
        flat = a.reshape(n, -1)
        boot = np.empty((repetitions, flat.shape[1]))
        for start in range(0, repetitions, 100):
            end = min(repetitions, start+100)
            counts = rng.multinomial(n, np.full(n, 1/n), size=end-start)
            boot[start:end] = counts @ flat / n
        draws[arm] = boot.reshape((repetitions, *a.shape[1:]))
    return draws


def simultaneous_band(est: np.ndarray, draws: np.ndarray, level: float = .95) -> tuple:
    """Centered max-standardized-error band, over all entries of est.

    Fixed bootstrap SD standardization; not a nested/studentized bootstrap-t.
    Family size is 3 arm contrasts x 27 prices for each sample/measure.
    """
    se = draws.std(axis=0, ddof=1)
    if np.any(se <= 0):
        raise ValueError("Zero bootstrap uncertainty: review band support")
    max_stat = np.max(np.abs((draws-est)/se).reshape(len(draws), -1), axis=1)
    critical = float(np.quantile(max_stat, level))
    return est-critical*se, est+critical*se, se, critical


def analyze_demand(d: pd.DataFrame, prices: np.ndarray, sample: str, reps: int, seed: int):
    arrays, ids = subject_curves(d, prices)
    draws = bootstrap_means(arrays, reps, seed)
    means = {arm: a.mean(axis=0) for arm, a in arrays.items()}
    rows, groups, capped = [], [], []
    measures = ["stage1_p", "stage2_p", "stage1_up", "stage2_up", "stage1_p_strict", "stage2_p_strict"]
    for k, measure in enumerate(measures):
        est = np.stack([means[a][k]-means[b][k] for a, b in CONTRASTS])
        boot = np.stack([draws[a][:, k]-draws[b][:, k] for a, b in CONTRASTS], axis=1)
        low, high, se, critical = simultaneous_band(est, boot)
        point = np.quantile(boot, [.025, .975], axis=0)
        for j, (a, b) in enumerate(CONTRASTS):
            for m, price in enumerate(prices):
                rows.append({"sample": sample, "measure": measure, "contrast": f"{a}-{b}", "price": price,
                             "difference_pp": 100*est[j, m], "se_pp": 100*se[j, m],
                             "point_low_pp": 100*point[0, j, m], "point_high_pp": 100*point[1, j, m],
                             "sim_low_pp": 100*low[j, m], "sim_high_pp": 100*high[j, m],
                             "sim_critical": critical, "family_size": est.size,
                             "n_arm_a": len(ids[a]), "n_arm_b": len(ids[b]), "bootstrap_reps": reps})
        for arm in ARMS:
            point_g = np.quantile(draws[arm][:, k], [.025, .975], axis=0)
            for m, price in enumerate(prices):
                groups.append({"sample": sample, "measure": measure, "arm": arm, "price": price,
                               "rate_pct": 100*means[arm][k, m],
                               "point_low_pct": 100*point_g[0, m], "point_high_pct": 100*point_g[1, m]})
    # Paired treatment of p/up within the same resampled subjects.
    for k, stage in [(0, "stage1"), (1, "stage2")]:
        for arm in ARMS:
            for m, price in enumerate(prices):
                boot = draws[arm][:, k+2, m]-draws[arm][:, k, m]
                lo, hi = np.quantile(100*boot, [.025, .975])
                capped.append({"sample": sample, "stage": stage, "arm": arm, "price": price,
                               "up_minus_p_pp": 100*(means[arm][k+2, m]-means[arm][k, m]),
                               "point_low_pp": lo, "point_high_pp": hi})
    return pd.DataFrame(rows), pd.DataFrame(groups), pd.DataFrame(capped)


def paper_curves(d: pd.DataFrame, price_grid: np.ndarray | None = None) -> pd.DataFrame:
    """Survival-function reconstruction of the four Figure 3 relationships.

    Use strict > for 1-F (paper); extension uses >= as specified. Tied bids are
    evaluated on a fixed grid, rather than exporting individual bid support points.
    """
    out = []
    c = d[d.taxsize == 0]
    grid = np.linspace(0, 15, 301) if price_grid is None else price_grid
    for panel in ["a_posted", "b_full_attention", "c_total", "d_stage2"]:
        for arm in ARMS:
            s = d[d.taxsize == arm]
            if panel == "a_posted":
                values = s.up1.to_numpy()
            elif panel == "b_full_attention":
                values = c.up1.to_numpy()/(1+arm*c.taxc.to_numpy()/100)
            elif panel == "c_total":
                values = s.up1.to_numpy()*(1+tax_rate(s))
            else:
                values = s.up2.to_numpy()
            values = np.sort(values)
            rate = 1-np.searchsorted(values, grid, side="right")/len(values)
            out.extend({"panel": panel, "arm": arm, "price": p, "rate": r} for p, r in zip(grid, rate))
    return pd.DataFrame(out)
