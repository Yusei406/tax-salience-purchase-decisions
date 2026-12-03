"""Just-identified GMM and subject-level diagnostics."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm, ks_2samp, ttest_rel, f as f_dist

from .data import tax_rate, ARMS


def fit_theta(d: pd.DataFrame, lower: float = 0) -> dict:
    """Solve Z'(y/d - X beta)=0 with all three moments jointly.

    beta = (alpha, theta_1, theta_3), X=(1/d, I_1, I_3).
    The asymptotic clustered sandwich includes the uncertainty in alpha.
    No finite-sample correction is added, matching the published GMM formula.
    """
    s = d.loc[d.up2 >= lower].copy()
    if (s[["up1", "up2"]] <= 0).any().any() or s[["up1", "up2"]].isna().any().any():
        raise ValueError("Log estimator requires positive complete up1/up2")
    g = s.taxsize.to_numpy()
    den = np.where(g == 0, 1., tax_rate(s))
    if np.any(den <= 0) or any(np.sum(g == arm) == 0 for arm in ARMS):
        raise ValueError("Need all three arms and positive tax rates in taxed arms")
    y = np.log(s.up2.to_numpy(dtype=float)) - np.log(s.up1.to_numpy(dtype=float))
    z = np.column_stack([g == arm for arm in ARMS]).astype(float)
    x = np.column_stack([1 / den, g == 1, g == 3])
    h = z.T @ x
    beta = np.linalg.solve(h, z.T @ (y / den))
    residual = y / den - x @ beta
    scores = pd.DataFrame(z * residual[:, None]).groupby(s.id.to_numpy()).sum().to_numpy()
    inv = np.linalg.inv(h)
    cov = inv @ (scores.T @ scores) @ inv.T
    se = np.sqrt(np.diag(cov))
    contrast = np.array([0., -1., 1.])
    delta = float(contrast @ beta)
    delta_se = float(np.sqrt(contrast @ cov @ contrast))
    zcrit = norm.ppf(.975)
    result = {"lower_bound": lower, "n_rows": len(s), "n_subjects": s.id.nunique(),
              "moment_max_abs": float(np.max(np.abs(z.T @ residual / len(s)))),
              "difference": delta, "difference_se": delta_se,
              "difference_low": delta - zcrit * delta_se, "difference_high": delta + zcrit * delta_se,
              "difference_p": float(2 * norm.sf(abs(delta / delta_se))),
              "covariance": cov.tolist()}
    for j, name in enumerate(["alpha", "theta_1", "theta_3"]):
        result.update({name: beta[j], name + "_se": se[j], name + "_low": beta[j] - zcrit * se[j],
                       name + "_high": beta[j] + zcrit * se[j]})
    for arm in ARMS:
        result[f"n_subjects_{arm}"] = s.loc[s.taxsize == arm, "id"].nunique()
        result[f"n_rows_{arm}"] = int((s.taxsize == arm).sum())
    return result


def balance(d: pd.DataFrame, sample: str) -> pd.DataFrame:
    """Basic balance only; preserve and label the marital-code conflict."""
    s = d.drop_duplicates("id").copy()
    s["income_capped_500k"] = s.income.clip(upper=500)
    s["male_original_code"] = s.gender.isin(["Male  ", "M"]).astype(float)
    s["marital_code_1"] = (s.marital == 1).astype(float)
    rows = []
    for var in ["age", "taxc", "income_capped_500k", "householdsize", "male_original_code", "marital_code_1"]:
        q = s.loc[s[var].notna()]
        g = q.taxsize.to_numpy()
        x = np.column_stack([np.ones(len(q)), g == 1, g == 3])
        y = q[var].to_numpy(dtype=float)
        inv = np.linalg.inv(x.T @ x)
        b = inv @ x.T @ y
        e = y - x @ b
        v = len(q)/(len(q)-3) * inv @ ((x * e[:, None]).T @ (x * e[:, None])) @ inv
        w = float(b[1:] @ np.linalg.solve(v[1:, 1:], b[1:]) / 2)
        p = float(f_dist.sf(w, 2, len(q)-3))
        for arm in ARMS:
            a = q.loc[q.taxsize == arm, var]
            rows.append({"sample": sample, "variable": var, "arm": arm, "n": len(a),
                         "mean": a.mean(), "sd": a.std(), "robust_F_p": p,
                         "n_missing": int(((s.taxsize == arm) & s[var].isna()).sum())})
    return pd.DataFrame(rows)


def diagnostics(d: pd.DataFrame, sample: str) -> list[dict]:
    s = d.groupby(["id", "taxsize"])[["up1", "up2", "p1", "p2"]].mean().reset_index()
    out = []
    for a, b in [(1, 0), (3, 0), (3, 1)]:
        # Stata egen stores the mean as float by default. Preserve that tie convention
        # only for the paper's KS diagnostic, not for estimation or demand calculations.
        x = s.loc[s.taxsize == a, "up2"].to_numpy().astype(np.float32)
        y = s.loc[s.taxsize == b, "up2"].to_numpy().astype(np.float32)
        v = ks_2samp(x, y, method="asymp")
        z = np.sqrt(len(x)*len(y)/(len(x)+len(y)))*v.statistic
        j = np.arange(1, 6)
        p_stata = np.clip(2*np.sum((-1.)**(j-1)*np.exp(-2*j*j*z*z)), 0, 1)
        out.append({"sample": sample, "diagnostic": "stage2_subject_mean_KS", "comparison": f"{a}-{b}",
                    "estimate": v.statistic, "p_value": p_stata, "scipy_asymp_p": v.pvalue,
                    "n_subjects": len(x)+len(y)})
    c = s[s.taxsize == 0]
    for prefix in ["p", "up"]:
        v = ttest_rel(c[prefix + "2"], c[prefix + "1"])
        diff = c[prefix + "2"] - c[prefix + "1"]
        out.append({"sample": sample, "diagnostic": f"no_tax_mean_stage2_minus_stage1_{prefix}",
                    "comparison": "within-person", "estimate": diff.mean(), "p_value": v.pvalue,
                    "se": diff.std(ddof=1) / np.sqrt(len(diff)), "n_subjects": len(diff)})
    return out
