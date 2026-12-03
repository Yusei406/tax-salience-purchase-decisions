"""Check saved aggregates, generated prose and repository-relative Markdown links."""
from pathlib import Path
import json
import re

import numpy as np
import pandas as pd

root=Path(__file__).resolve().parents[1]
t=root/'results/tables'
checks=pd.read_csv(t/'replication_comparison.csv')
assert checks.all_match.all()
theta=pd.read_csv(t/'theta_estimates.csv')
assert theta.moment_max_abs.max()<1e-10
d=pd.read_csv(t/'demand_contrasts.csv')
r=pd.read_csv(t/'demand_rates.csv')
assert not d.isna().any().any()
assert d.bootstrap_reps.min()>=2000
assert (d.sim_low_pp<d.difference_pp).all() and (d.sim_high_pp>d.difference_pp).all()
for _,v in r.groupby(['sample','measure','arm']):
    assert (np.diff(v.sort_values('price').rate_pct)<=1e-10).all()
    assert v.rate_pct.between(0,100).all()
for (sample,measure,price),v in d.groupby(['sample','measure','price']):
    values=v.set_index('contrast').difference_pp
    assert np.isclose(values['3-0']-values['1-0'],values['3-1'],atol=1e-10)
    rates=r[(r['sample']==sample)&(r.measure==measure)&(r.price==price)].set_index('arm').rate_pct
    for a,b in [(1,0),(3,0),(3,1)]:
        assert np.isclose(values[f'{a}-{b}'],rates[a]-rates[b],atol=1e-10)
audit=json.loads((root/'reports/audit.json').read_text())
assert audit['rows']==84460 and audit['participants']==4223 and audit['products']==20
assert audit['duplicate_id_product']==0
assert audit['both_stages_complete'] and audit['participant_attributes_consistent'] and audit['all_20_products']
assert all(audit['presentation_orders_are_permutations'].values())
assert audit['stata_value_labels']=={}
assert all(set(tags)<= {'.'} for tags in audit['stata_missing_tags'].values())
readme=(root/'README.md').read_text()
b=theta[(theta['sample']=='primary')&(theta.lower_bound==1)].iloc[0]
for value in [b.theta_1,b.theta_3]:assert f'{value:.3f}' in readme
for contrast in ['1-0','3-0']:
    v=d[(d['sample']=='primary')&(d.measure=='stage1_p')&(d.price==10)&(d.contrast==contrast)].iloc[0]
    assert f'{v.difference_pp:+.2f}' in readme
broken=[]
for path in list(root.glob('*.md'))+list((root/'reports').glob('*.md'))+list((root/'data').glob('*.md')):
    for target in re.findall(r'\]\(([^)]+)\)',path.read_text()):
        if target.startswith(('https://','http://','#','mailto:')):continue
        local=target.split('#')[0]
        if not (path.parent/local).exists():broken.append((str(path.relative_to(root)),target))
assert not broken,broken
print('PASS: published benchmarks, moment residuals, bootstrap metadata, monotone rates, contrast identities, audit assertions, README numbers, and Markdown file links.')
