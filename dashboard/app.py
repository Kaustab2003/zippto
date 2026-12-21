"""Zippto Night Owl dashboard. Run: streamlit run dashboard/app.py"""
from pathlib import Path
import duckdb, pandas as pd, plotly.express as px, streamlit as st
HERE = Path(__file__).parent
st.set_page_config(page_title="Zippto Night Owl", layout="wide")

@st.cache_data
def load():
    return pd.read_parquet(HERE/'data/orders.parquet'), pd.read_parquet(HERE/'data/assignment.parquet')
orders, assignment = load()
OUT = HERE.parent/'outputs'
BANDS = ['00-04 Night','04-12 Morning','12-17 Afternoon','17-22 Evening','22-24 Late']

st.title("Zippto Night Owl: do night orders pay?")
s = st.sidebar
s.header("Filters")
cities = s.multiselect("City", sorted(orders.city.unique()), placeholder="All cities")
bands = s.multiselect("Hour band", BANDS, placeholder="All hours")
weeks = s.slider("Week (night launched in week 9)", 1, 16, (9, 16))
groups = s.multiselect("Experiment group", ['control','free_delivery'], placeholder="Both groups")
refunds = s.checkbox("Deduct refunds from margin", False)

f = orders[orders.week.between(*weeks)]
if cities: f = f[f.city.isin(cities)]
if bands: f = f[f.hour_band.isin(bands)]
if groups: f = f[f.experiment_group.isin(groups)]
if f.empty:
    st.warning("No orders match these filters."); st.stop()
f = f.assign(margin=f.contribution - (f.refunded if refunds else 0), net_gmv=f.gmv - f.refunded)

def metrics(df):
    per_cust = df.groupby('customer_id').size()
    return dict(orders=len(df), gmv=df.gmv.sum(), aov=df.gmv.mean(), margin=df.margin.mean(),
                repeat=100*(per_cust>=2).mean(), ontime=100*df.on_time.mean())

def table(df, by):
    g = df.groupby(by)
    t = g.agg(orders=('order_id','size'), gmv=('gmv','sum'), aov=('gmv','mean'), margin_per_order=('margin','mean'), on_time_pct=('on_time','mean'))
    t['on_time_pct'] *= 100
    c = df.groupby([by,'customer_id']).size()
    t['repeat_pct'] = 100*(c>=2).groupby(level=0).mean()
    return t.reset_index().round(2)

tab1, tab2, tab3, tab4 = st.tabs(["Overview", "Drill-down", "Experiment", "Ask the data"])
with tab1:
    m = metrics(f)
    for col,(label,val) in zip(st.columns(6), [("Orders",f"{m['orders']:,}"),("GMV",f"₹{m['gmv']/1e7:.2f} cr"),("AOV",f"₹{m['aov']:,.0f}"),
            ("Margin / order",f"₹{m['margin']:,.1f}"),("Repeat rate",f"{m['repeat']:.1f}%"),("On-time",f"{m['ontime']:.1f}%")]):
        col.metric(label,val)
    st.caption("Repeat rate = share of customers in this selection with 2+ orders. On-time is against the promise (10 min day, 15 min night). "
               "Margin includes each store-night's ₹2,300 cost spread over its night orders.")
    pick = st.selectbox("Weekly trend of", ['orders','gmv','aov','margin_per_order','repeat_pct','on_time_pct'], index=3)
    split = st.radio("Split by", ['is_night','city','experiment_group'], horizontal=True)
    w = pd.concat([table(g,'week').assign(**{split:('night' if k else 'day') if split=='is_night' else k}) for k,g in f.groupby(split)])
    st.plotly_chart(px.line(w, x='week', y=pick, color=split, markers=True), width='stretch')
    st.plotly_chart(px.bar(table(f,'hour_band'), x='hour_band', y='margin_per_order', title="Margin per order by hour band (₹)"), width='stretch')
with tab2:
    st.write("Choose a city, then a store, to go deeper.")
    st.dataframe(table(f,'city'), hide_index=True, width='stretch')
    c = st.selectbox("City", ['(choose)']+sorted(f.city.unique()))
    if c != '(choose)':
        fc = f[f.city==c]; st.dataframe(table(fc,'store_id'), hide_index=True, width='stretch')
        sid = st.selectbox("Store", ['(choose)']+sorted(fc.store_id.unique()))
        if sid != '(choose)':
            fs = fc[fc.store_id==sid]; st.dataframe(table(fs,'hr'), hide_index=True, width='stretch')
            st.download_button("Download these orders", fs.to_csv(index=False), f"{sid}.csv")
with tab3:
    st.write("Intention-to-treat, per assigned user, weeks 9-16. These tables are fixed and ignore the sidebar filters.")
    st.subheader("Randomisation checks"); st.dataframe(pd.read_csv(OUT/'exp_balance.csv'), hide_index=True)
    st.subheader("Effects with 95% confidence intervals"); st.dataframe(pd.read_csv(OUT/'exp_effects.csv').round(4), hide_index=True)
    wk = pd.read_csv(OUT/'exp_weekly.csv')
    fig = px.line(wk, x='week', y='lift_pct', markers=True, title="Novelty check: weekly lift in night orders per user (%)",
                  error_y=wk.lift_ci_high-wk.lift_pct, error_y_minus=wk.lift_pct-wk.lift_ci_low)
    st.plotly_chart(fig, width='stretch')

with tab4:
    st.write("Ask in plain words (keyword matching over prepared queries, not a language model).")
    n = "since_launch AND is_night"
    FAQ = [
      (('how many','order'), "SELECT count(*) delivered_orders FROM orders"),
      (('gmv','city'), "SELECT city, round(sum(gmv-refunded)) net_gmv FROM orders WHERE since_launch GROUP BY 1 ORDER BY 2 DESC"),
      (('share','night'), "SELECT round(100*avg(is_night::INT),2) night_share_pct FROM orders WHERE since_launch"),
      (('average order value',), "SELECT is_night, round(avg(gmv),2) aov FROM orders WHERE since_launch GROUP BY 1"),
      (('aov',), "SELECT is_night, round(avg(gmv),2) aov FROM orders WHERE since_launch GROUP BY 1"),
      (('on time',), "SELECT is_night, round(100*avg(on_time),2) on_time_pct FROM orders WHERE since_launch GROUP BY 1"),
      (('on-time',), "SELECT is_night, round(100*avg(on_time),2) on_time_pct FROM orders WHERE since_launch GROUP BY 1"),
      (('margin','city'), f"SELECT city, round(avg(contribution),2) night_margin_per_order FROM orders WHERE {n} GROUP BY 1 ORDER BY 2"),
      (('margin',), "SELECT is_night, round(avg(contribution),2) margin_per_order FROM orders WHERE since_launch GROUP BY 1"),
      (('repeat',), f"SELECT round(100*avg((c>=2)::INT),2) night_repeat_pct FROM (SELECT customer_id, count(*) c FROM orders WHERE {n} GROUP BY 1)"),
      (('refund',), "SELECT is_night, round(100*sum(refunded)/sum(gmv),3) refund_rate_pct FROM orders WHERE since_launch GROUP BY 1"),
      (('free delivery',), f"SELECT a.experiment_group, round(count(o.order_id)/count(DISTINCT a.customer_id),4) night_orders_per_user FROM assignment a LEFT JOIN orders o ON o.customer_id=a.customer_id AND {n} GROUP BY 1"),
    ]
    def run(sql):
        con = duckdb.connect(config={'enable_external_access': False})
        con.register('orders', orders); con.register('assignment', assignment)
        return con.execute(sql).df()
    question = st.text_input("Question", placeholder="e.g. What is the night margin by city?")
    if question:
        hit = next((sql for keys,sql in FAQ if all(k in question.lower() for k in keys)), None)
        if hit: st.dataframe(run(hit), hide_index=True); st.code(hit, language='sql')
        else: st.info("I don't have a prepared query for that. Try words like margin, city, repeat, refund, on time, free delivery, or write SQL below.")
    sql = st.text_area("Or run your own SELECT on the tables `orders` and `assignment`")
    if sql:
        if not sql.strip().lower().startswith(('select','with')): st.error("Only SELECT queries are allowed.")
        else:
            try: st.dataframe(run(sql).head(1000), hide_index=True)
            except Exception as e: st.error(str(e))
