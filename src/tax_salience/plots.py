"""Publication-ready vector and raster figures from saved aggregate tables."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import numpy as np
import pandas as pd

COLORS = {0: "#4D5663", 1: "#0072B2", 3: "#D55E00"}
LABELS = {0: "No tax", 1: "Standard tax", 3: "Triple tax"}


def save(fig, root: Path, name: str):
    fig.savefig(root / f"{name}.png", dpi=180, bbox_inches="tight", facecolor="white")
    fig.savefig(root / f"{name}.svg", bbox_inches="tight", facecolor="white", metadata={"Date": None})
    plt.close(fig)


def make_plots(root: Path):
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.titleweight": "bold", "axes.labelcolor": "#263238", "text.color": "#263238",
                         "svg.hashsalt": "tax-salience", "figure.dpi": 120})
    out, tables = root / "results/figures", root / "results/tables"
    theta = pd.read_csv(tables / "theta_estimates.csv")
    rates = pd.read_csv(tables / "demand_rates.csv")
    diff = pd.read_csv(tables / "demand_contrasts.csv")
    flow = pd.read_csv(tables / "sample_flow.csv").set_index("step")
    n_primary = int(flow.loc["pass==1 (primary)", "participants"])
    n_raw = int(flow.loc["released", "participants"])
    n_bdm = int(flow.loc["pass2==1 (BDM)", "participants"])
    n_arms = {a: int(flow.loc["pass==1 (primary)", f"arm_{a}"]) for a in [0, 1, 3]}
    reps = int(diff.bootstrap_reps.iloc[0])
    n_prices = diff.price.nunique()

    fig, ax = plt.subplots(figsize=(9, 4.5))
    s = theta[theta['sample'] == "primary"]
    for arm, offset in [(1, -.12), (3, .12)]:
        x = np.arange(len(s)) + offset
        y = s[f"theta_{arm}"].to_numpy()
        err = np.vstack([y-s[f"theta_{arm}_low"], s[f"theta_{arm}_high"]-y])
        ax.errorbar(x, y, yerr=err, fmt="o", capsize=4, color=COLORS[arm], label=LABELS[arm])
    ax.axhline(0, color="#888", lw=.7)
    ax.axhline(1, color="#888", ls="--", lw=.8, label="Full-response reference (1)")
    ax.set(xticks=np.arange(len(s)), xticklabels=[f"All responses\nN={int(s.iloc[0].n_rows):,}",
                                                               f"up2 >= $1\nN={int(s.iloc[1].n_rows):,}",
                                                               f"up2 >= $5\nN={int(s.iloc[2].n_rows):,}"],
           ylabel=r"Tax-response index $\theta$", title="Paper replication: stronger response to triple taxes", ylim=(-.04, 1.12))
    ax.legend(loc="upper right", frameon=False)
    fig.text(.02, -.02, f"Primary sample: {n_primary:,} participants. 95% normal CIs; participant-clustered GMM, including order-effect uncertainty.\nN counts participant-product responses. The lower-bound restrictions change the response sample.", fontsize=8.5)
    fig.tight_layout()
    save(fig, out, "theta_replication")

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.7), sharey=True)
    for ax, arm in zip(axes, [1, 3]):
        q = diff[(diff['sample'] == "primary") & (diff.measure == "stage1_p") & (diff.contrast == f"{arm}-0")]
        ax.fill_between(q.price, q.sim_low_pp, q.sim_high_pp, color=COLORS[arm], alpha=.18, label="95% simultaneous band")
        ax.plot(q.price, q.difference_pp, color=COLORS[arm], lw=2.3, label="Estimated difference")
        ax.axhline(0, color="#555", lw=.8)
        for p in [2, 5, 10]:
            v = q[q.price == p].iloc[0]
            ax.scatter(p, v.difference_pp, color=COLORS[arm], s=30, zorder=4)
        ax.set(title=f"{LABELS[arm]} minus no tax", xlabel="Common total payment (USD)", xlim=(1,14))
        ax.grid(axis="y", alpha=.15)
    axes[0].set_ylabel("Purchase-intention difference (percentage points)")
    axes[0].legend(frameon=False, fontsize=9, loc="upper left")
    fig.suptitle("At the same total payment, the difference depends on the price", fontweight="bold", y=1.02)
    fig.text(.02, -.03, f"Original slider bids; primary sample; equal weights for 20 products. {reps:,} stratified participant bootstrap draws.\nBand covers all {n_prices} prices AND all 3 pairwise arm contrasts in this sample/stage. Dots: planned $2 / $5 / $10 comparisons.", fontsize=8.5)
    fig.tight_layout()
    save(fig, out, "total_payment_differences")

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), sharey=True)
    for ax, measure, title in zip(axes, ["stage1_p", "stage2_p"], ["Stage 1: common total payment", "Stage 2: all arms have no added tax"]):
        for arm in [0, 1, 3]:
            q = rates[(rates['sample']=="primary") & (rates.measure==measure) & (rates.arm==arm)]
            ax.plot(q.price, q.rate_pct, color=COLORS[arm], lw=2, label=LABELS[arm], ls={0:"-",1:"--",3:"-."}[arm])
        ax.set(title=title, xlabel="Total payment (USD)", xlim=(1,14), ylim=(0,100))
        ax.grid(alpha=.15)
    axes[0].set_ylabel("Purchase-intention rate (%)")
    axes[0].legend(frameon=False)
    fig.text(.02, -.02, f"Primary sample: no tax {n_arms[0]:,} / standard {n_arms[1]:,} / triple {n_arms[3]:,} participants; 20 products with equal weights.\nCurves are constructed from bids, not realized sales. Stage-2 similarity does not prove the absence of order effects.", fontsize=8.5)
    fig.tight_layout()
    save(fig, out, "purchase_intention_curves")

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8), sharey=True)
    offsets = {"primary":-.18, "expanded":0, "bdm_pass":.18}
    for ax, arm in zip(axes, [1, 3]):
        for sample, color, label in [("primary", "#0072B2", f"Primary ({n_primary:,})"), ("expanded", "#009E73", f"Expanded ({n_raw:,})"), ("bdm_pass", "#CC79A7", f"BDM pass ({n_bdm:,})")]:
            q = diff[(diff['sample']==sample) & (diff.measure=="stage1_p") & (diff.contrast==f"{arm}-0") & diff.price.isin([2,5,10])]
            y=q.difference_pp.to_numpy()
            ax.errorbar(np.arange(3)+offsets[sample], y, yerr=np.vstack([y-q.sim_low_pp, q.sim_high_pp-y]),
                        color=color, fmt="o", capsize=3, label=label)
        ax.axhline(0, color="#555", lw=.8)
        ax.set(xticks=range(3), xticklabels=["$2", "$5", "$10"], xlabel="Common total payment (USD)", title=f"{LABELS[arm]} minus no tax")
        ax.grid(axis="y", alpha=.15)
    axes[0].set_ylabel("Purchase-intention difference (percentage points)")
    axes[0].legend(frameon=False, fontsize=8.5)
    fig.suptitle("Sample selection changes the estimated size of the difference", fontweight="bold", y=1.02)
    fig.text(.02, -.03, f"95% simultaneous bands, computed separately for each sample over all {n_prices} prices and all 3 arm contrasts.\nExpanded sample restores available tax-quiz failures; it is not a full ITT sample. Overlapping samples are not independent studies.", fontsize=8.5)
    fig.tight_layout()
    save(fig, out, "sample_robustness")

    fig, axes = plt.subplots(2, 2, figsize=(10, 8), sharex=True, sharey=True)
    pc = pd.read_csv(tables / "figure3_curves.csv")
    titles = ["(a) Stage 1: posted price", "(b) Full-response counterfactual", "(c) Stage 1: total payment", "(d) Stage 2: no added tax"]
    for ax, panel, title in zip(axes.flat, ["a_posted", "b_full_attention", "c_total", "d_stage2"], titles):
        for arm in [0,1,3]:
            q = pc[(pc.panel==panel)&(pc.arm==arm)]
            ax.plot(q.rate, q.price, color=COLORS[arm], ls={0:"-",1:"--",3:"-."}[arm], label=LABELS[arm], lw=1.6)
        ax.set(title=title, xlabel="Mean purchase-intention rate", ylabel="Price / payment (USD)", ylim=(0,15), xlim=(0,1))
        ax.grid(alpha=.15)
    axes[0,0].legend(frameon=False, fontsize=9)
    fig.suptitle("Figure 3 relationships reconstructed from the author's data", fontweight="bold")
    fig.text(.02, -.02, "Primary sample; 20 equally weighted products; original up1/up2 including hypothetical cap follow-ups.\n1-F uses strict > at tied bids; extension uses >=. Step representation differs from Stata's ranked-tie line plotting.\nCounterfactual uses no-tax participants' up1 divided by 1 + their residential tax rate (or three times that rate).", fontsize=8.5)
    fig.tight_layout()
    save(fig, out, "figure3_reconstruction")

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.set(xlim=(0,10), ylim=(0,5));ax.axis("off")
    ax.text(5,4.8,"One randomized arm per participant; two stages in a fixed order",ha="center",fontsize=14,weight="bold")
    ax.text(5,4.35,f"Released data: {n_raw:,} people  |  Primary sample: {n_primary:,} people",ha="center",fontsize=10)
    for i, arm in enumerate([0,1,3]):
        x=.2+i*3.35
        for y, height in [(2.25,1.45),(.35,1.25)]:
            ax.add_patch(FancyBboxPatch((x,y),2.9,height,boxstyle="round,pad=0.12",fc="#F5F7F9",ec=COLORS[arm],lw=1.5))
        ax.text(x+1.45,3.32,LABELS[arm],ha="center",weight="bold",color=COLORS[arm],fontsize=12)
        arm_text={0:"Stage 1: no added tax",1:"Stage 1: own local tax rate",3:"Stage 1: 3 x own local rate"}[arm]
        ax.text(x+1.45,2.75,f"{arm_text}\n{n_arms[arm]:,} primary participants",ha="center",va="center",linespacing=1.7)
        ax.annotate("",xy=(x+1.45,1.72),xytext=(x+1.45,2.1),arrowprops={"arrowstyle":"->","color":COLORS[arm],"lw":1.5})
        ax.text(x+1.45,.98,"Stage 2: no added tax\nSame 20 products",ha="center",va="center",linespacing=1.7)
    fig.text(.05,-.03,"Product order is randomized independently within each stage. BDM links some decisions to purchases and delivery.\nSlider cap: $15; above-cap follow-up is hypothetical. The no-tax arm measures stage-to-stage change.",fontsize=9)
    save(fig,out,"experimental_design")
