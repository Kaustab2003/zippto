"""Independent pandas recomputation of the 12 answers (does not use the SQL)."""
from pathlib import Path
import json, pandas as pd
R = Path(__file__).resolve().parents[1]/'data/raw'
raw = pd.concat([pd.read_csv(R/f'orders_part_{i}.csv') for i in (1,2)], ignore_index=True)
utc = raw.created_at.str.endswith('Z')
ts = pd.to_datetime(raw.created_at.str.replace('T',' ').str.rstrip('Z'))
raw['ist'] = ts + pd.to_timedelta(utc*330, unit='min')
raw['city'] = raw.city.str.strip().str.lower().map({'mumbai':'Mumbai','bombay':'Mumbai','bengaluru':'Bengaluru','bangalore':'Bengaluru','blr':'Bengaluru','gurugram':'Gurugram','gurgaon':'Gurugram','hyderabad':'Hyderabad','hyd':'Hyderabad'})
assert raw.city.notna().all()
d = raw.drop_duplicates(['order_id','status'])
ref = d[d.status=='REFUNDED']; ref = (-ref.gmv).groupby(ref.order_id.str.removesuffix('-R')).sum()
o = d[(d.status=='DELIVERED') & ~d.is_test].copy()
o['refunded'] = o.order_id.map(ref).fillna(0)
o['night'] = o.ist.dt.hour<4
p = o[o.ist>='2026-09-28'].copy()
cost = json.load(open(R/'cost_sheet.json'))
rider = pd.read_csv(R/'cost_rider_by_hour.csv').set_index('hour').rider_cost_per_order
p['m'] = cost['gross_margin_on_goods']*(p.gmv-p.discount)+p.delivery_fee-p.ist.dt.hour.map(rider)-cost['packaging_cost_per_order']
s = pd.read_csv(R/'stores.csv'); nights = (p.ist.max().normalize()-pd.Timestamp('2026-09-28')).days+1
store_cost = s[s.night_enabled].groupby('city').size()*nights*cost['night_store_cost_per_store_per_night_inr']
n = p[p.night]
print('Q1', len(o))
print('Q2', (p.gmv-p.refunded).groupby(p.city).sum().sort_values(ascending=False).round(2).to_dict())
print('Q3', round(100*p.night.mean(),2))
print('Q4', p.groupby('night').gmv.mean().round(2).to_dict())
print('Q5', (100*(p.delivered_minutes<=p.promised_minutes).groupby(p.night).mean()).round(2).to_dict())
tot = p.groupby('night').m.sum(); tot[True] -= store_cost.sum()
print('Q6', (tot/p.groupby('night').size()).round(2).to_dict())
print('Q7', ((n.groupby('city').m.sum()-store_cost)/n.groupby('city').size()).round(2).sort_values().to_dict())
c = n.groupby('customer_id').size(); print('Q8', round(100*(c>=2).mean(),2))
print('Q9', (100*p.groupby('night').refunded.sum()/p.groupby('night').gmv.sum()).round(3).to_dict())
print('Q10', len(raw)-len(d))
print('Q11', int(utc.sum()))
a = pd.read_csv(R/'experiment_assignment.csv')
r = n.customer_id.map(a.set_index('customer_id').experiment_group).value_counts()/a.experiment_group.value_counts()
print('Q12', r.round(4).to_dict(), 'lift', round(100*(r['free_delivery']/r['control']-1),2))
