"""Command-line entry point; all substantive analysis lives in importable modules."""
from __future__ import annotations

import argparse
import json
import platform
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
import matplotlib

from .data import download, load_data, select_sample
from .audit import run_audit
from .estimation import fit_theta, balance, diagnostics
from .demand import analyze_demand, paper_curves


def run(root: Path, command: str = "all"):
    config = json.loads((root / "configs/analysis.json").read_text())
    if config["confidence_level"] != .95:
        raise ValueError("Only 95% inference is implemented; update methods/reporting before changing the confidence level.")
    for folder in ["results/tables", "results/figures", "reports"]:
        (root/folder).mkdir(parents=True, exist_ok=True)
    download(root, config)
    if command == "download":
        return
    d = load_data(root)
    run_audit(root, d)
    print(f"Audit complete: {len(d):,} rows / {d.id.nunique():,} participants", flush=True)
    if command == "audit":
        return
    tables = root / "results/tables"
    theta, balances, diag, contrasts, rates, cap = [], [], [], [], [], []
    prices = np.arange(config["price_min"], config["price_max"]+config["price_step"]/2, config["price_step"])
    for idx, sample in enumerate(config["samples"]):
        s = select_sample(d, sample)
        for bound in config["theta_lower_bounds"]:
            theta.append({"sample": sample, **fit_theta(s, bound)})
        balances.append(balance(s, sample))
        diag.extend(diagnostics(s, sample))
        print(f"Bootstrap: {sample}, {s.id.nunique():,} participants, {config['bootstrap_repetitions']:,} draws", flush=True)
        a, b, c = analyze_demand(s, prices, sample, config["bootstrap_repetitions"], config["seed"]+idx)
        contrasts.append(a);rates.append(b);cap.append(c)
    cov = [{"sample": r["sample"], "lower_bound": r["lower_bound"], "parameter_order": ["alpha", "theta_1", "theta_3"],
            "covariance": r.pop("covariance")} for r in theta]
    (tables/"theta_covariances.json").write_text(json.dumps(cov, indent=2)+"\n")
    t = pd.DataFrame(theta)
    t.to_csv(tables/"theta_estimates.csv", index=False)
    benchmarks = pd.read_csv(root/"configs/published_benchmarks.csv")
    checked = t.merge(benchmarks, on=["sample", "lower_bound"], suffixes=("_python", "_paper"))
    flags = []
    for field in ["theta_1", "theta_1_se", "theta_3", "theta_3_se"]:
        checked[field+"_difference"] = checked[field+"_python"]-checked[field+"_paper"]
        checked[field+"_matches"] = abs(checked[field+"_difference"]) < .000500001
        flags.append(field+"_matches")
    checked["n_rows_matches"] = checked.n_rows_python == checked.n_rows_paper
    checked["all_match"] = checked[flags+["n_rows_matches"]].all(axis=1)
    checked.to_csv(tables/"replication_comparison.csv", index=False)
    pd.concat(balances).to_csv(tables/"balance.csv", index=False)
    pd.DataFrame(diag).to_csv(tables/"stage_diagnostics.csv", index=False)
    pd.concat(contrasts).to_csv(tables/"demand_contrasts.csv", index=False)
    pd.concat(rates).to_csv(tables/"demand_rates.csv", index=False)
    pd.concat(cap).to_csv(tables/"cap_sensitivity.csv", index=False)
    figure_grid = np.linspace(config["figure3_price_min"], config["figure3_price_max"],
                              round((config["figure3_price_max"]-config["figure3_price_min"])/config["figure3_price_step"])+1)
    paper_curves(select_sample(d, "primary"), figure_grid).to_csv(tables/"figure3_curves.csv", index=False)
    meta = {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__,
            "scipy": scipy.__version__, "matplotlib": matplotlib.__version__, "config": config,
            "all_published_rounding_checks_pass": bool(checked.all_match.all()),
            "stata_executed": False, "seed_note": "Each sample uses seed + its index in configs.samples."}
    (root/"reports/run_metadata.json").write_text(json.dumps(meta, indent=2)+"\n")
    from .plots import make_plots
    make_plots(root)
    from .reporting import write_reports
    write_reports(root)
    print(f"Completed. Published coefficient/SE/count checks: {checked.all_match.sum()}/{len(checked)} specifications.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["download", "audit", "all"], nargs="?", default="all")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="Repository root containing configs/")
    args = parser.parse_args()
    run(args.root.resolve(), args.command)


if __name__ == "__main__":
    main()
