from pathlib import Path
import pandas as pd, matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import *
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
R=Path(__file__).resolve().parents[1]; O=R/'outputs'; D=R/'reports'
csv=lambda n: pd.read_csv(O/f'{n}.csv')
for name,w in [('DV','normal'),('DVB','bold')]:
    pdfmetrics.registerFont(TTFont(name,font_manager.findfont(font_manager.FontProperties(family='DejaVu Sans',weight=w))))
pdfmetrics.registerFontFamily('DV',normal='DV',bold='DVB',italic='DV',boldItalic='DVB')
ss=getSampleStyleSheet()
for s in ss.byName.values(): s.fontName='DV'
for n in ['Title','Heading1','Heading2','Heading3']: ss[n].fontName='DVB'
ss['BodyText'].fontSize=10; ss['BodyText'].leading=14
ss['Title'].fontSize=15; ss['Heading2'].fontSize=12; ss['Heading2'].spaceBefore=8
small=ss['BodyText'].clone('small',fontSize=8.5,leading=11)
P=lambda t,s='BodyText': Paragraph(t,ss[s] if isinstance(s,str) else s)
B=lambda items: [Paragraph(i,ss['BodyText'],bulletText='•') for i in items]
def T(rows,widths=None):
    data=[[Paragraph(f'<b>{c}</b>' if i==0 else str(c),small) for c in r] for i,r in enumerate(rows)]
    t=Table(data,colWidths=[w*mm for w in widths] if widths else None,repeatRows=1)
    t.setStyle(TableStyle([('GRID',(0,0),(-1,-1),0.4,colors.HexColor('#bbbbbb')),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e8eef5')),('VALIGN',(0,0),(-1,-1),'TOP')]))
    return t
def doc(path,story,m=18):
    SimpleDocTemplate(str(path),pagesize=A4,leftMargin=m*mm,rightMargin=m*mm,topMargin=15*mm,bottomMargin=15*mm,title=path.stem).build(story)
rs=lambda x: f"{'−' if x<0 else ''}₹{abs(x):,.1f}"
lk=lambda x: f"{'−' if x<0 else '+'}₹{abs(x)/1e5:.2f} lakh"

# charts
wk=csv('exp_weekly'); city=csv('econ_by_hour_city'); night=city[city.hour_band=='00-04 Night']
def save(fig,n): fig.tight_layout(); fig.savefig(D/n,dpi=170); plt.close(fig)
fig,ax=plt.subplots(figsize=(7,2.8)); x=range(len(night))
ax.bar([i-.2 for i in x],night.contribution,.4,label='Per cost sheet'); ax.bar([i+.2 for i in x],night.contribution_after_refunds,.4,label='After refunds')
ax.set_xticks(list(x),night.city); ax.axhline(0,color='black',lw=.8); ax.set_ylabel('₹ per night order'); ax.legend(frameon=False); ax.set_title('Night contribution per order by city'); save(fig,'fig_city.png')
fig,ax=plt.subplots(figsize=(7,2.8)); ax.errorbar(wk.week,wk.lift_pct,yerr=[wk.lift_pct-wk.lift_ci_low,wk.lift_ci_high-wk.lift_pct],marker='o',capsize=3)
ax.axhline(0,color='black',lw=.8); ax.set_xlabel('Week'); ax.set_ylabel('Lift, %'); ax.set_title('Free delivery: lift in night orders per user, 95% CI'); save(fig,'fig_novelty.png')
fc=csv('forecast_daily'); hist=pd.read_parquet(R/'dashboard/data/orders.parquet').query('is_night and since_launch').groupby('order_date').size()
tot=fc.groupby('date').forecast.sum(); fig,ax=plt.subplots(figsize=(7,2.6)); ax.plot(pd.to_datetime(hist.index),hist.values,label='Actual'); ax.plot(pd.to_datetime(tot.index),tot.values,label='Forecast')
ax.set_title('Night orders per day, all cities'); ax.legend(frameon=False); ax.set_ylim(0); fig.autofmt_xdate(); save(fig,'fig_forecast.png')
img=lambda n,h: Image(str(D/n),width=170*mm,height=h*mm)

sp=csv('scenarios_pricing'); co=csv('scenarios_city_options').set_index('city')
nt=csv('econ_night_totals').iloc[0]
bm=co.loc[['Bengaluru','Mumbai']]; keep=bm.total_inr.sum(); keep_r=bm.total_after_refunds_inr.sum()
now=nt.contribution; now_r=nt.contribution-nt.refunded
opts=[['Option (8 weeks, night orders only)','Contribution','After refunds'],
 ['Today: half of users free, 4 cities',lk(now),lk(now_r)],
 ['Everyone gets free delivery, 4 cities',lk(sp.total_inr[1]),lk(sp.total_after_refunds_inr[1])],
 ['Everyone pays ₹25, 4 cities',lk(sp.total_inr[0]),lk(sp.total_after_refunds_inr[0])],
 ['<b>Everyone pays ₹25, Bengaluru + Mumbai only</b>',f'<b>{lk(keep)}</b>',f'<b>{lk(keep_r)}</b>']]
gapB=-bm.total_after_refunds_inr['Bengaluru']/csv('scenarios_city_fee').set_index('city').night_orders['Bengaluru']
gapM=-bm.total_after_refunds_inr['Mumbai']/csv('scenarios_city_fee').set_index('city').night_orders['Mumbai']

# ---------- CFO memo (one page) ----------
memo=[P('To: CFO, Zippto &nbsp;&nbsp;|&nbsp;&nbsp; Subject: Night delivery (00:00 to 04:00)','Heading3'),
 P('Decision: keep nights in Bengaluru and Mumbai, charge everyone the ₹25 fee, and pause nights in Gurugram and Hyderabad','Title'),
 P(f'You are right that nights lose money today: <b>{rs(-21.5)} per order, {lk(now)} over the first 8 weeks</b> (days earn ₹97.2 per order). The loss is concentrated and partly self-inflicted. The recommended set-up is about break-even, not yet a profit maker.'),
 P('Evidence','Heading2'),
 *B([f'<b>Two cities drive the loss.</b> Night margin per order is {rs(-52.1)} in Hyderabad and {rs(-50.7)} in Gurugram, against {rs(-9.4)} in Mumbai and {rs(-1.8)} in Bengaluru. Their stores average about 23 night orders per store per night; break-even with the fee is about 37.',
  '<b>Free delivery stopped working.</b> In a randomised test it lifted night orders per user by 14.9% (95% CI 10.0 to 19.7), but the weekly lift fell from 37% to 0% by week 16. It did not bring in significantly more night users, and it cost ₹14.2 of contribution per assigned user.',
  '<b>Night users return, but night demand is not growing.</b> 85.7% of night customers ordered at night at least twice. Weekly night orders went from about 3,900 in week 9 to 3,500 in week 16. Night users did not order more in the day.']),
 Spacer(1,6),T(opts,[104,33,33]),
 P('Scenarios reprice the observed 8 weeks using the behaviour of the fee-paying (control) group. They are estimates, not measured results.',small),
 P('Risks and conditions','Heading2'),
 *B([f'<b>Refunds.</b> Night refunds are 2.72% of GMV against 1.81% by day. After refunds, Bengaluru and Mumbai still lose about ₹{gapB:.0f} and ₹{gapM:.0f} per order. Close that gap (refund causes first, then a small fee test) within 8 weeks or review again.',
  '<b>Lost customers.</b> Pausing two cities gives up about 45 lakh of night GMV per 8 weeks. Some of those customers may also cut day orders; track them weekly against Bengaluru and Mumbai.',
  '<b>The alternative was two night stores per city instead of four.</b> It only breaks even if 89% (Gurugram) or 85% (Hyderabad) of night demand survives, which is untested.',
  '<b>Test limits.</b> Users share stores and riders, the test ran 8 weeks, and there is no group without night delivery, so it cannot show what the launch itself caused.'])]
doc(D/'cfo_memo.pdf',memo,m=16)

# ---------- Report ----------
dq=csv('data_quality'); st_=csv('data_quality_by_status'); at=csv('answer_table')
ans=[['#','Question','Answer'],
 ['1','Delivered orders, 16 weeks','316,981'],
 ['2','Net GMV since launch, by city','1. Bengaluru ₹32,123,772; 2. Mumbai ₹29,164,027; 3. Gurugram ₹17,017,373; 4. Hyderabad ₹16,815,853'],
 ['3','Night share of orders since launch','16.89% (29,343 of 173,726)'],
 ['4','AOV night / day','₹475.08 / ₹575.30'],
 ['5','On-time night / day','80.31% / 66.58%'],
 ['6','Contribution per order night / day','−₹21.52 / ₹97.17'],
 ['7','Most negative city per night order','Hyderabad, −₹52.14'],
 ['8','Night repeat rate','85.72% (7,687 of 8,968)'],
 ['9','Refund rate night / day','2.719% / 1.810%'],
 ['10','Duplicate rows removed','3,702'],
 ['11','Raw rows stamped in UTC','102,224'],
 ['12','Night orders per assigned user','Free 0.7467, control 0.6501, lift 14.85%']]
hb=csv('econ_by_hour_band'); eff=csv('exp_effects'); bal=csv('exp_balance'); rob=csv('exp_robustness'); ot=csv('ontime_check'); bt=csv('forecast_backtest'); fw=csv('forecast_weekly'); bd=csv('bonus_day_behaviour'); did=csv('bonus_day_did').iloc[0]; hab=csv('bonus_habit')
pv=lambda p: '<0.001' if p<0.001 else f'{p:.3f}'
story=[P('Zippto Night Owl: analysis report','Title'),
 P('<b>Bottom line.</b> Night orders are margin-negative (−₹21.52 per order). Restore the night fee for everyone, keep Bengaluru and Mumbai, pause Gurugram and Hyderabad. Data: 3 Aug to 22 Nov 2026; night launched 28 Sep.'),
 P('1. Data quality','Heading2'),T([['Check','Rows','Fix']]+[[r.check,f'{r.rows:,}',r.action] for r in dq.itertuples()],[85,22,63]),Spacer(1,6),
 T([['Status','Raw rows','After de-duplication','After removing tests']]+[[r.status,f'{r.raw_rows:,}',f'{r.after_dedup:,}',f'{r.after_test_removal:,}'] for r in st_.itertuples()],[50,40,40,40]),
 P('Duplicates are the same order_id and status appearing twice, often once per source system. Every pair agrees on all fields after fixing city and time zone. Without the UTC fix, legacy orders would land 5h30m early and the night window would be wrong. Refunds (all 6 hours after the order, about 60% of its value) are counted against the original order. No store-night since launch was empty (minimum 10 orders).'),
 P('2. The 12 questions','Heading2'),T(ans,[10,65,95]),P('Queries: sql/02_questions.sql and outputs/answer_table.md. Recomputed independently in scripts/verify.py.',small),
 P('3. Unit economics','Heading2'),
 P('Contribution = 22% × (GMV − discount) + delivery fee − rider cost by hour − ₹7 packaging − store cost. Store cost is ₹2,300 per night-enabled store per night, spread over that store-night’s orders. Refunds are not in the cost-sheet formula; the last column deducts them in full.'),
 T([['Hour band','Orders','Net revenue','Rider','Packaging','Store','Contribution','After refunds']]+[[r.hour_band,f'{r.orders:,}',rs(r.net_revenue),rs(r.rider),rs(r.packaging),rs(r.store),rs(r.contribution),rs(r.contribution_after_refunds)] for r in hb.itertuples()],[31,17,20,16,23,17,26,20]),
 Spacer(1,6),img('fig_city.png',68),P('City by hour-band detail: outputs/econ_by_hour_city.csv. Every day band is positive in every city.',small),Spacer(1,4),T(opts,[104,33,33]),
 P('On-time caveat: night looks better only because it promises 15 minutes, not 10. Average delivery is '+f'{ot.actual_minutes[1]:.1f} minutes at night and {ot.actual_minutes[0]:.1f} by day; within 10 minutes, night is {ot.pct_within_10[1]:.1f}% and day {ot.pct_within_10[0]:.1f}%.'),
 P('4. Experiment: free night delivery','Heading2'),
 P('Night fee was ₹0 for treatment and ₹25 for control; the day fee stayed ₹15 for both. Analysis is intention-to-treat over all 42,000 assigned users, weeks 9 to 16.'),
 T([['Randomisation check','Control','Free','p-value','Std. diff']]+[[r.check,'' if pd.isna(r.control) else f'{r.control:,.2f}','' if pd.isna(r.free_delivery) else f'{r.free_delivery:,.2f}',pv(r.p_value),'' if pd.isna(r.std_diff) else f'{r.std_diff:.3f}'] for r in bal.itertuples()],[74,28,28,20,20]),
 P('Tenure differs slightly (p=0.009) but by only 0.03 standard deviations; adjusting for tenure, pre-launch orders and city leaves the effect unchanged.'),
 T([['Metric','Control','Free','Difference (95% CI)','p']]+[[r.metric,f'{r.control:,.4g}',f'{r.free_delivery:,.4g}',f'{r.diff:,.3g} ({r.ci_low:,.3g} to {r.ci_high:,.3g})',pv(r.p_value)] for r in eff.itertuples()],[68,22,22,42,16]),
 Spacer(1,6),img('fig_novelty.png',68),
 P('The lift faded to zero while control stayed flat, which points to a novelty effect. The 8-week average therefore overstates what the waiver will do next. Weeks 15 to 16 alone: '+f'{rob.effect[3]:.4f} night orders per user (CI {rob.ci_low[3]:.4f} to {rob.ci_high[3]:.4f}), not significant.'),
 P('<b>Could the result be wrong?</b> Yes in these ways: both groups share stores and riders, so one can affect the other; many metrics were tested, so treat marginal p-values with care; the fade may not be permanent or may have a cause the data does not record; users who never heard of the waiver dilute the effect.'),
 P('5. Habit, night users and forecast (bonus)','Heading2'),
 *B([f'Of night users in weeks 9 to 12, {100*hab.share_back_in_weeks_13_16[0]:.1f}% (control) and {100*hab.share_back_in_weeks_13_16[1]:.1f}% (free) ordered at night again in weeks 13 to 16.',
  f'Night users do not order more in the day. Their day orders changed {did["diff"]:+.3f} per user against non-night users (95% CI {did.ci_low:.3f} to {did.ci_high:.3f}), comparing the 8 weeks after with the 8 before. This is observational: users chose whether to order at night.',
  'Day orders stayed at about 18,000 a week after launch (17,900 before), so night orders look additional rather than moved from the day. There is no control group for the launch, so this is not proof.']),
 Spacer(1,6),img('fig_forecast.png',63),
 T([['Week (from 23 Nov)']+list(fw.columns[1:])+['Total']]+[[int(r[0])]+[f'{v:,.0f}' for v in r[1:]]+[f'{sum(r[1:]):,.0f}'] for r in fw.itertuples(index=False)],[40,28,28,28,28,18]),
 P(f'Model: mean of the last 28 days per city (flat). Backtest (train weeks 9 to 12, test 13 to 16): {bt.daily_mape_pct.min():.1f}% daily error, {bt.total_error_pct[0]:+.1f}% on the total. It assumes pricing and store network stay as they are.',small),
 P('6. Limits','Heading2'),
 *B(['Only 8 weeks of night data; no seasonality can be measured.','Scenarios assume behaviour and volumes like the control group, and that pausing two cities does not change day ordering.','Costs are flat rates from the cost sheet; rider idle time and capacity are not modelled.']),
 P('7. AI use','Heading2'),P('Claude wrote the code and drafts. Answers were recomputed a second way. It was wrong in one rough estimate (nights profitable once the fee returns) because it used the all-day order value for night orders. Full log: AI_LOG.md.')]
doc(D/'report.pdf',story)
