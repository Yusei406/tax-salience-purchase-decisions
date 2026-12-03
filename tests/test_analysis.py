"""Small artificial data test mathematical invariants; real-data benchmarks test replication."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from numpy.testing import assert_allclose
from scipy.optimize import root as numerical_root

from tax_salience.data import tax_rate, select_sample, validate_panel, SUBJECT_COLUMNS, load_data
from tax_salience.estimation import fit_theta
from tax_salience.demand import subject_curves, bootstrap_means, simultaneous_band, paper_curves


@pytest.fixture
def synthetic():
    rows = []
    for arm in [0, 1, 3]:
        for i in range(12):
            for k in range(1,21):
                row = {c: 0 for c in SUBJECT_COLUMNS}
                noise = (i-5.5)*.003 + (k-10.5)*.001
                tau = .08*arm
                y = -.04 + {0:0,1:.3,3:.6}[arm]*tau + noise
                bid = 2 + i*.7 + k*.03
                row.update(id=100*arm+i, number=k, taxsize=arm, taxc=8.,
                           p1=bid, p2=bid*np.exp(y), up1=bid, up2=bid*np.exp(y),
                           order=k, orderb=21-k, **{"pass":1, "pass2":1})
                rows.append(row)
    return pd.DataFrame(rows)


def test_tax_units_and_subject_selection(synthetic):
    assert_allclose(np.unique(tax_rate(synthetic)), [0, .08, .24])
    d = synthetic.copy()
    d.loc[d.id==0,"pass"] = 0
    d.loc[d.id==101,"pass2"] = 0
    assert len(select_sample(d,"primary")) == len(d)-20
    assert len(select_sample(d,"expanded")) == len(d)
    assert len(select_sample(d,"bdm_pass")) == len(d)-40


def test_panel_validation_rejects_missing_duplicate_and_inconsistent(synthetic):
    validate_panel(synthetic)
    for broken in [synthetic.iloc[1:], pd.concat([synthetic, synthetic.iloc[[0]]])]:
        with pytest.raises(ValueError):
            validate_panel(broken)
    d = synthetic.copy();d.loc[0,"taxc"] = 9
    with pytest.raises(ValueError):
        validate_panel(d)


def test_known_model_and_independent_numerical_moments(synthetic):
    result = fit_theta(synthetic)
    expected = np.array([-.04,.3,.6])
    assert_allclose([result[k] for k in ["alpha","theta_1","theta_3"]], expected, atol=1e-12)
    # Separately define the original equations without using estimator design matrices.
    def moments(b):
        out = []
        for arm in [0,1,3]:
            s = synthetic[synthetic.taxsize==arm]
            y = np.log(s.up2/s.up1)
            out.append((y-b[0]).mean() if arm==0 else ((y-b[0])/(s.taxc*arm/100)).mean()-b[1 if arm==1 else 2])
        return out
    other = numerical_root(moments, [0,0,0])
    assert other.success
    assert_allclose(other.x, expected, atol=1e-10)
    assert result["moment_max_abs"] < 1e-12


def test_cluster_covariance_row_duplication_and_control_uncertainty(synthetic):
    a=fit_theta(synthetic)
    same_clusters=fit_theta(pd.concat([synthetic,synthetic]))
    independent=synthetic.copy();independent.id += 10000
    new_clusters=fit_theta(pd.concat([synthetic,independent]))
    assert_allclose(a['covariance'],same_clusters['covariance'],atol=1e-12)
    assert_allclose(np.array(a['covariance'])/2,new_clusters['covariance'],atol=1e-12)
    # A shared estimated alpha induces positive covariance between the two theta estimates.
    assert np.array(a['covariance'])[1,2] > 0
    control=synthetic[synthetic.taxsize==0].groupby('id').apply(lambda s: np.log(s.up2/s.up1).mean(), include_groups=False)
    assert_allclose(a['alpha_se']**2,control.var(ddof=0)/len(control),rtol=1e-10)


def test_zero_bid_rejected_for_logs_but_allowed_for_demand(synthetic):
    d=synthetic.copy();d.loc[0,['up1','p1']]=0
    with pytest.raises(ValueError):fit_theta(d)
    arrays,_=subject_curves(d,np.array([1.,5.,10.]))
    assert np.isfinite(arrays[0]).all()


def test_total_conversion_equality_boundary_and_equal_product_weights(synthetic):
    d=synthetic.copy();d['p1']=5;d['p2']=5;d['up1']=5;d['up2']=5
    prices=np.array([5.,5.4,6.2,7.])
    arrays,_=subject_curves(d,prices)
    assert_allclose(arrays[0][0,0],[1,0,0,0])
    assert_allclose(arrays[1][0,0],[1,1,0,0])
    assert_allclose(arrays[3][0,0],[1,1,1,0])
    assert arrays[0][0,4,0]==0  # strict comparison excludes an exactly tied $5 bid
    d=synthetic.copy()
    arrays,_=subject_curves(d,prices)
    for arm in [0,1,3]:
        s=d[d.taxsize==arm]
        product_first=s.assign(buy=(s.p1*(1+tax_rate(s))>=5)).groupby('number').buy.mean().mean()
        assert_allclose(arrays[arm][:,0,0].mean(),product_first)
        assert (np.diff(arrays[arm],axis=-1)<=0).all()


def test_cap_followup_does_not_change_main_supported_threshold(synthetic):
    d=synthetic.copy();d.loc[0,['p1','up1']]=[15,1000]
    a,_=subject_curves(d,np.array([1.,5.,14.]))
    assert_allclose(a[0][0,0],a[0][0,2])
    d.loc[0,'up1']=1  # observed kind of contradictory hypothetical response
    b,_=subject_curves(d,np.array([1.,5.,14.]))
    assert_allclose(a[0][0,0],b[0][0,0])
    assert b[0][0,2,1] < b[0][0,0,1]


def test_bootstrap_resamples_paired_subject_vectors_and_is_reproducible(synthetic):
    d=synthetic.copy();d['p2']=d.p1;d['up1']=d.p1;d['up2']=d.p1
    arrays,_=subject_curves(d,np.array([3.,5.,7.]))
    a=bootstrap_means(arrays,300,24);b=bootstrap_means(arrays,300,24)
    for arm in [0,1,3]:assert_allclose(a[arm],b[arm],atol=0)
    assert_allclose(a[0][:,0],a[0][:,1],atol=0) # same draws for both stages
    assert_allclose(a[0][:,0],a[0][:,2],atol=0) # same draws for cap sensitivity
    assert_allclose(a[0].mean(axis=0),arrays[0].mean(axis=0),atol=.04)


def test_simultaneous_band_uses_joint_maximum():
    rng=np.random.default_rng(3)
    est=np.zeros((3,27));draws=rng.normal(size=(5000,3,27))
    lo,hi,se,q=simultaneous_band(est,draws)
    assert q>1.96
    assert_allclose(hi,-lo)
    coverage=((draws>=lo)&(draws<=hi)).all(axis=(1,2)).mean()
    assert abs(coverage-.95)<.002


def test_paper_survival_curves_are_monotone(synthetic):
    q=paper_curves(synthetic)
    for _,g in q.groupby(['panel','arm']):
        assert (np.diff(g.rate)<=1e-12).all()
        assert g.rate.between(0,1).all()


def test_real_data_reproduces_all_published_coefficients_se_and_counts():
    root=Path(__file__).resolve().parents[1]
    if not (root/'data/raw/Data packet/Data with appends.dta').exists():
        pytest.skip('Real data not downloaded; run the acquisition step for integration checks')
    d=load_data(root)
    benchmarks=pd.read_csv(root/'configs/published_benchmarks.csv')
    for _,b in benchmarks.iterrows():
        r=fit_theta(select_sample(d,b['sample']),b.lower_bound)
        assert r['n_rows']==b.n_rows
        for k in ['theta_1','theta_1_se','theta_3','theta_3_se']:
            assert abs(r[k]-b[k])<.000500001
