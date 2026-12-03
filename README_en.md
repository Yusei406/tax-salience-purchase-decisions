# Does “price plus tax” change purchase decisions at the same total cost?

Python replication of **Taubinsky & Rees-Jones (2018)**, with an extension examining equal-total-payment purchase intentions and uncertainty.
[日本語](README.md) · [Methods](reports/methods.md) · [Replication checks](reports/replication_check.md)

## Research question

“$11 with no added tax” and “$10 plus $1 tax” cost the same. Would consumers make the same purchase decision? These amounts are an illustration, not an experimental treatment pair.

This project asks whether consumers fully account for added taxes, and whether differences at a common total payment persist across prices and definitions of the analysis sample.
It uses released U.S. experimental data for 4,223 participants, who reported the highest posted price at which they would buy each of 20 products under different tax conditions.
We convert those responses to total-payment thresholds and calculate purchase-intention rates. This is not a store experiment changing only price labels, and these rates are not recorded sales.

The contribution is a verified Python replication followed by uncertainty and sensitivity checks on the original study's demand comparison.

## Main findings

- Added taxes receive less than full weight in purchase decisions in the primary replication sample. Baseline model-based tax-response indices are **0.250** (standard) and **0.475** (triple), where 1 is the full-response reference. All 9 specifications in Tables 2, 4, and Appendix A9 reproduce coefficients and clustered SEs to published three-decimal precision and observation counts exactly.
- At a $10 total payment, primary-sample differences versus no tax are **+3.38 pp [0.98, 5.79]** and **+5.36 pp [2.77, 7.95]**. Brackets are 95% simultaneous bands covering 27 prices and all 3 pairwise arm comparisons within a sample. Positive differences at $10 persist in all three sample definitions.
- Precision at $5 depends on sample selection; $2 is inconclusive under the planned inclusive threshold. Excluding exactly tied bids changes differences by up to **1.78 pp** in the primary sample. Hypothetical cap follow-ups change differences by at most **0.081 pp** over this grid.

![Equal-total-payment differences](results/figures/total_payment_differences.png)

## Design and interpretation

Random assignment to no, standard residential, or triple residential tax in stage 1; all subjects face no added tax in stage 2. Same 20 products, randomized product order, fixed stage order. Some BDM decisions are implemented as purchases. These are bid-derived purchase intentions, not observed sales.

The released file contains 4,223 people / 84,460 participant-product rows. Primary sample: 2,998 people; BDM-pass sample: 2,327. The paper's 4,328 completers cannot be fully reconstructed. Differential post-assignment quiz selection prevents treating the primary contrast as an unqualified full-sample randomized effect. The expanded sample is not full ITT.

GMM uses the original moments, a common stage-effect correction, and subject-clustered covariance including the estimated correction. The extension uses original capped bids over $1–$14 and 5,000 within-arm subject bootstrap draws. Products are fixed and equally weighted. Simultaneous bands are separate for each sample/measure, not across every robustness exercise. Strict-threshold sensitivity was added after viewing the first results; the planned main definition is unchanged.

Figure 3's four relationships are reconstructed, with documented differences in tied-bid rendering and the counterfactual display range. The reported 42-cent no-tax stage decline is not exactly reproduced in the primary uncensored sample (a 37.47-cent decline); sample dependence is disclosed. Stata itself was not run.

This does not estimate realized revenue, profit, retention, optimal fees, or effects in Japanese retail. It is a replication and an uncertainty/sensitivity extension, not a new experiment.

## Reproduce

From the repository root, Python 3.11+:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-lock.txt
python -m pip install --no-deps -e .
OPENBLAS_NUM_THREADS=1 python -m tax_salience.pipeline all
python -m pytest -q
python scripts/verify_outputs.py
```

The pipeline downloads the author-hosted archive and verifies checksums. See [manual data instructions](data/README.md), [validation](reports/validation.md), and [published contents](reports/publication.md).
No raw data, original Stata files, papers, product images, or individual IDs are distributed. MIT covers newly written code/documentation only. [Attribution and rights](THIRD_PARTY.md).

Original study: https://doi.org/10.1093/restud/rdx069 · Author/data links: https://www.dmitrytaubinsky.com/
