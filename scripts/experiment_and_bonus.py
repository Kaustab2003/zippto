"""Experiment readout (intention-to-treat, unit = assigned user) and bonus analyses."""
from common import *
import numpy as np, pandas as pd
from scipy import stats
con = connect(); OUT = ROOT/'outputs'
u = con.execute("""
SELECT a.customer_id, a.experiment_group g, c.city, date_diff('day', c.signup_date, DATE '2026-09-28') tenure_days,
 count(o.order_id) FILTER (WHERE NOT since_launch) pre_orders,
 coalesce(sum(gmv) FILTER (WHERE NOT since_launch),0) pre_gmv,
 count(o.order_id) FILTER (WHERE since_launch) orders,
 count(o.order_id) FILTER (WHERE since_launch AND is_night) night_orders,
 count(o.order_id) FILTER (WHERE since_launch AND NOT is_night) day_orders,
 coalesce(sum(gmv) FILTER (WHERE since_launch),0) gmv,
 coalesce(sum(gmv) FILTER (WHERE since_launch AND is_night),0) night_gmv,
 coalesce(sum(net_revenue-rider_cost-packaging_cost) FILTER (WHERE since_launch),0) contrib_var,
 coalesce(sum(contribution) FILTER (WHERE since_launch),0) contrib_alloc,
 coalesce(sum(contribution) FILTER (WHERE since_launch AND is_night),0) night_contrib_alloc,
 coalesce(sum(net_revenue-rider_cost-packaging_cost-refunded) FILTER (WHERE since_launch),0) contrib_var_refunds
FROM assignment a JOIN customers c USING(customer_id) LEFT JOIN orders o USING(customer_id) GROUP BY ALL ORDER BY 1""").df()
u['converted'] = (u.night_orders>0).astype(float)
T, C = u[u.g=='free_delivery'], u[u.g=='control']

# 1. Randomisation checks
bal=[]
n=[len(C),len(T)]
bal.append(('Group size (sample ratio test vs 50/50)', len(C), len(T), stats.chisquare(n).pvalue, np.nan))
bal.append(('City mix (chi-square)', np.nan, np.nan, stats.chi2_contingency(pd.crosstab(u.g,u.city))[1], np.nan))
for col,label in [('tenure_days','Days since signup'),('pre_orders','Pre-launch orders per user'),('pre_gmv','Pre-launch GMV per user')]:
    sd=np.sqrt((C[col].var()+T[col].var())/2)
    bal.append((label, C[col].mean(), T[col].mean(), stats.ttest_ind(T[col],C[col],equal_var=False).pvalue, (T[col].mean()-C[col].mean())/sd))
pd.DataFrame(bal,columns=['check','control','free_delivery','p_value','std_diff']).to_csv(OUT/'exp_balance.csv',index=False)

# 2. Effects
def row(label, mc, vc, mt, vt):
    d=mt-mc; se=np.sqrt(vc+vt); z=d/se
    lift=mt/mc-1 if mc>0 else np.nan
    lse=np.sqrt(vt/mc**2+mt**2*vc/mc**4)
    return dict(metric=label, control=mc, free_delivery=mt, diff=d, ci_low=d-1.96*se, ci_high=d+1.96*se,
                lift_pct=100*lift, lift_ci_low=100*(lift-1.96*lse), lift_ci_high=100*(lift+1.96*lse), p_value=2*stats.norm.sf(abs(z)))
def mean_row(label,col,a=C,b=T): return row(label,a[col].mean(),a[col].var()/len(a),b[col].mean(),b[col].var()/len(b))
def ratio(df,num,den):           # ratio metric clustered by user (delta method)
    x,y=df[num].to_numpy(float),df[den].to_numpy(float); R=x.sum()/y.sum()
    return R, np.var(x-R*y,ddof=1)/(len(df)*y.mean()**2)
eff=[mean_row('Night conversion (share of users with a night order)','converted'),
     mean_row('Night orders per assigned user','night_orders'),
     mean_row('Day orders per assigned user','day_orders'),
     mean_row('All orders per assigned user','orders'),
     row('Night AOV (INR)',*ratio(C,'night_gmv','night_orders'),*ratio(T,'night_gmv','night_orders')),
     row('AOV, all orders (INR)',*ratio(C,'gmv','orders'),*ratio(T,'gmv','orders')),
     mean_row('GMV per assigned user (INR)','gmv'),
     mean_row('Contribution per user, before store cost (INR)','contrib_var'),
     mean_row('Contribution per user, store cost allocated (INR)','contrib_alloc'),
     mean_row('Contribution per user, after refunds, before store cost (INR)','contrib_var_refunds'),
     row('Night contribution per night order, store allocated (INR)',*ratio(C,'night_contrib_alloc','night_orders'),*ratio(T,'night_contrib_alloc','night_orders'))]
# CUPED: remove variance explained by pre-launch behaviour
for col,pre,label in [('orders','pre_orders','All orders per user (CUPED)'),('gmv','pre_gmv','GMV per user (CUPED)')]:
    th=np.cov(u[col],u[pre])[0,1]/u[pre].var(); u[col+'_c']=u[col]-th*(u[pre]-u[pre].mean())
    eff.append(mean_row(label,col+'_c',u[u.g=='control'],u[u.g=='free_delivery']))
eff=pd.DataFrame(eff); eff.to_csv(OUT/'exp_effects.csv',index=False)

# by city
pd.DataFrame([mean_row(c,'night_orders',C[C.city==c],T[T.city==c]) for c in sorted(u.city.unique())]).to_csv(OUT/'exp_by_city.csv',index=False)

# 3. Novelty: weekly lift in night orders per assigned user
w=con.execute("SELECT customer_id, week, count(*) n FROM orders WHERE is_night AND since_launch GROUP BY ALL").df()
M=w.pivot_table(index='customer_id',columns='week',values='n',fill_value=0).reindex(u.customer_id,fill_value=0).to_numpy(float)
isT=(u.g=='free_delivery').to_numpy()
wk=pd.DataFrame([row(str(k),M[~isT,i].mean(),M[~isT,i].var(ddof=1)/(~isT).sum(),M[isT,i].mean(),M[isT,i].var(ddof=1)/isT.sum()) for i,k in enumerate(range(9,17))]).rename(columns={'metric':'week'})
wk.to_csv(OUT/'exp_weekly.csv',index=False)
u['late_minus_early']=M[:,4:].sum(1)-M[:,:4].sum(1)
nov=mean_row('Change in night orders per user, weeks 13-16 minus 9-12','late_minus_early',u[~isT],u[isT])
pd.DataFrame([nov]).drop(columns=['lift_pct','lift_ci_low','lift_ci_high']).to_csv(OUT/'exp_novelty.csv',index=False)

# 4. Pricing scenarios for all 42,000 users over the same 8 weeks
store=con.execute("select sum(store_cost) from store_nights").fetchone()[0]
sc=[]
for name,df in [('Everyone pays the night fee (behaves like control)',C),('Everyone gets free night delivery (behaves like treatment)',T)]:
    no=df.night_orders.mean()*len(u)
    var=con.execute("select avg(net_revenue-rider_cost-packaging_cost), avg(refunded) from orders where is_night and experiment_group=?",[df.g.iloc[0]]).fetchone()
    sc.append(dict(scenario=name,night_orders=no,per_order_before_store=var[0],store_cost_per_order=store/no,
                   per_order=var[0]-store/no,total_inr=no*var[0]-store,total_after_refunds_inr=no*(var[0]-var[1])-store))
pd.DataFrame(sc).to_csv(OUT/'scenarios_pricing.csv',index=False)
city=con.execute("""with o as (select city, count(*) n, avg(net_revenue-rider_cost-packaging_cost) v from orders where is_night and experiment_group='control' group by 1),
 us as (select c.city, count(*) users, count(*) filter (where experiment_group='control') cu from assignment a join customers c using(customer_id) group by 1),
 s as (select city, sum(store_cost) sc from store_nights group by 1)
 select city, n*users/cu as night_orders, v as per_order_before_store, v - sc*cu/(n*users) as per_order, n*users/cu*v - sc as total_inr,
  sc/(v*56*4) as breakeven_orders_per_store_night, n*users/cu/(56*4) as orders_per_store_night from o join us using(city) join s using(city) order by city""").df()
city.to_csv(OUT/'scenarios_city_fee.csv',index=False)

# ---------- Bonus 1: do night users also order more in the day? ----------
u['adopter']=np.where(u.night_orders>0,'night user','never ordered at night')
u['chg']=u.day_orders-u.pre_orders
b=u.groupby('adopter')[['pre_orders','day_orders','chg']].mean(); b['users']=u.groupby('adopter').size(); b.to_csv(OUT/'bonus_day_behaviour.csv')
did=mean_row('DiD: change in day orders, night users minus others','chg',u[u.adopter!='night user'],u[u.adopter=='night user'])
pd.DataFrame([did]).drop(columns=['lift_pct','lift_ci_low','lift_ci_high']).to_csv(OUT/'bonus_day_did.csv',index=False)
con.execute("""select case when since_launch then 'weeks 9-16' else 'weeks 1-8' end period, count(*) filter(where not is_night)/8.0 day_orders_per_week,
 count(*) filter(where is_night)/8.0 night_orders_per_week from orders group by 1 order by 1""").df().to_csv(OUT/'bonus_prepost.csv',index=False)
habit=con.execute("""with a as (select customer_id, bool_or(week between 9 and 12) e, bool_or(week between 13 and 16) l, experiment_group g from orders where is_night and since_launch group by customer_id, experiment_group)
 select g, count(*) filter(where e) early_night_users, avg(l::int) filter(where e) share_back_in_weeks_13_16 from a group by 1 order by 1""").df()
habit.to_csv(OUT/'bonus_habit.csv',index=False)
# on-time against the same 10-minute bar
con.execute("""select case when is_night then 'night' else 'day' end period, avg(promised_minutes) promised, avg(delivered_minutes) actual_minutes,
 100*avg((delivered_minutes<=10)::int) pct_within_10, 100*avg((delivered_minutes<=15)::int) pct_within_15 from orders where since_launch group by 1 order by 1""").df().to_csv(OUT/'ontime_check.csv',index=False)

# ---------- Bonus 2: 4-week night demand forecast ----------
d=con.execute("select order_date d, city, count(*) n from orders where is_night and since_launch group by all order by 2,1").df()
d['d']=pd.to_datetime(d.d); d['dow']=d.d.dt.dayofweek
def predict(train,dates,method):
    lvl=train[train.d>train.d.max()-pd.Timedelta(days=28)].n.mean()
    f=train.groupby('dow').n.mean()/train.n.mean()
    if method=='mean_x_weekday': return lvl*f.reindex(dates.dayofweek).to_numpy()
    if method=='flat_mean': return np.repeat(lvl,len(dates))
    x=(train.d-train.d.min()).dt.days; s,i=np.polyfit(x,train.n,1)
    return i+s*(dates-train.d.min()).days.to_numpy()
cut=pd.Timestamp('2026-10-26'); bt=[]
for m in ['flat_mean','mean_x_weekday','linear_trend']:
    a=[];p=[];
    for c,g in d.groupby('city'):
        tr,te=g[g.d<cut],g[g.d>=cut]; a+=list(te.n); p+=list(predict(tr,pd.DatetimeIndex(te.d),m))
    a,p=np.array(a),np.array(p); bt.append(dict(method=m,daily_mape_pct=100*np.mean(abs(a-p)/a),total_error_pct=100*(p.sum()/a.sum()-1),sd_resid_pct=np.std((a-p)/p)))
bt=pd.DataFrame(bt); bt.to_csv(OUT/'forecast_backtest.csv',index=False)
best=bt.sort_values('daily_mape_pct').iloc[0]
dates=pd.date_range(d.d.max()+pd.Timedelta(days=1),periods=28); fc=[]
for c,g in d.groupby('city'):
    p=predict(g,dates,best.method)
    fc.append(pd.DataFrame(dict(date=dates,city=c,forecast=p,low=p*(1-1.96*best.sd_resid_pct),high=p*(1+1.96*best.sd_resid_pct))))
fc=pd.concat(fc); fc.to_csv(OUT/'forecast_daily.csv',index=False)
fc['week']=17+(fc.date-dates[0]).dt.days//7
fc.pivot_table(index='week',columns='city',values='forecast',aggfunc='sum').round(0).to_csv(OUT/'forecast_weekly.csv')

pd.set_option('display.width',250)
for f in ['exp_balance','exp_effects','exp_by_city','exp_weekly','exp_novelty','scenarios_pricing','scenarios_city_fee','bonus_day_behaviour','bonus_day_did','bonus_prepost','bonus_habit','ontime_check','forecast_backtest','forecast_weekly']:
    print('\n##',f);print(pd.read_csv(OUT/f'{f}.csv').round(4).to_string(index=False))

# ---------- Robustness ----------
rb=[]
def ols(y,cols,label):
    X=np.column_stack([np.ones(len(u))]+cols); b=np.linalg.lstsq(X,y,rcond=None)[0]; e=y-X@b
    XtXi=np.linalg.inv(X.T@X); V=XtXi@(X.T*e**2)@X@XtXi; se=np.sqrt(V[1,1])
    rb.append(dict(check=label,effect=b[1],ci_low=b[1]-1.96*se,ci_high=b[1]+1.96*se))
t=(u.g=='free_delivery').to_numpy(float)
ols(u.night_orders.to_numpy(float),[t],'Night orders per user, unadjusted')
ols(u.night_orders.to_numpy(float),[t,u.tenure_days.to_numpy(float),u.pre_orders.to_numpy(float),pd.get_dummies(u.city,drop_first=True).to_numpy(float)],'Adjusted for tenure, pre-launch orders, city')
ols(M[:,4:].sum(1),[t],'Weeks 13-16 only, night orders per user')
ols(M[:,6:].sum(1),[t],'Weeks 15-16 only, night orders per user')
pd.DataFrame(rb).to_csv(OUT/'exp_robustness.csv',index=False)
cr=con.execute("""with o as (select city, avg(net_revenue-rider_cost-packaging_cost) v, avg(refunded) r from orders where is_night and experiment_group='control' group by 1)
 select city, v, r from o""").df()
x=city.merge(cr,on='city'); sc_city=con.execute("select city,sum(store_cost) sc from store_nights group by 1").df(); x=x.merge(sc_city,on='city')
x['total_after_refunds_inr']=x.total_inr-x.night_orders*x.r
x['extra_fee_needed_per_order']=(-x.per_order).clip(lower=0)
x['total_2_stores_if_all_demand_kept']=x.night_orders*x.v-x.sc/2
x['demand_to_keep_for_2_stores_to_break_even_pct']=100*(x.sc/2)/(x.night_orders*x.v)
x[['city','total_inr','total_after_refunds_inr','extra_fee_needed_per_order','total_2_stores_if_all_demand_kept','demand_to_keep_for_2_stores_to_break_even_pct']].to_csv(OUT/'scenarios_city_options.csv',index=False)
for f in ['exp_robustness','scenarios_city_options']: print('\n##',f); print(pd.read_csv(OUT/f'{f}.csv').round(4).to_string(index=False))
