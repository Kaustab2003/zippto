from common import *
import pandas as pd
con = connect(); OUT = ROOT/'outputs'
qs = blocks(ROOT/'sql/02_questions.sql'); rows=[]; md=['# Answer table','','All money in INR. "Since launch" = from 28 Sep 2026 00:00 IST. Queries run on the tables built by `01_clean.sql`.','']
for k,(title,sql) in qs.items():
    df = con.execute(sql).df(); ans = '; '.join(', '.join(f'{c}={v}' for c,v in r.items()) for r in df.to_dict('records'))
    rows.append({'question':title,'answer':ans,'query':sql})
    md += [f'## {title}','',df.to_markdown(index=False, floatfmt='.10g'),'','```sql',sql,'```','']
    print(title,'\n',df.to_string(index=False))
pd.DataFrame(rows).to_csv(OUT/'answer_table.csv',index=False); (OUT/'answer_table.md').write_text('\n'.join(md))
for k,(title,sql) in blocks(ROOT/'sql/03_unit_economics.sql').items():
    df=con.execute(sql).df(); df.to_csv(OUT/f'econ_{k}.csv',index=False)
    if k!='by_hour_city': print('\n',k,'\n',df.to_string(index=False))
# data quality log
q=lambda s: con.execute(s).fetchone()[0]
dq = [
 ('Raw rows loaded (two files)', q("select count(*) from raw"), 'Merged'),
 ('Duplicate rows (same order_id and status)', q("select count(*) from typed")-q("select count(*) from dedup"), 'Kept one copy'),
 ('City rows not in standard spelling (raw)', q("select count(*) from raw where city not in ('Mumbai','Bengaluru','Gurugram','Hyderabad')"), 'Mapped to 4 cities'),
 ('UTC-stamped rows (legacy_pos, raw)', q("select count(*) from raw where created_at like '%Z'"), 'Added 5h30m'),
 ('Refund rows (after dedup, non-test)', q("select count(*) from dedup where status='REFUNDED' and not is_test"), 'Linked to order; netted off GMV'),
 ('Test order rows (after dedup)', q("select count(*) from dedup where is_test"), 'Excluded'),
 ('Cancelled rows (after dedup, non-test)', q("select count(*) from dedup where status='CANCELLED' and not is_test"), 'Excluded'),
 ('Clean delivered orders', q("select count(*) from orders"), 'Analysis base')]
pd.DataFrame(dq,columns=['check','rows','action']).to_csv(OUT/'data_quality.csv',index=False)
for d in dq: print(d)
con.execute("""select status, count(*) as raw_rows, count(distinct order_id) as after_dedup,
  count(distinct order_id) filter (where lower(is_test)<>'true') as after_test_removal from raw group by 1 order by 1""").df().to_csv(OUT/'data_quality_by_status.csv',index=False)
print(pd.read_csv(OUT/'data_quality_by_status.csv'))
con.execute("copy (select * from orders order by created_ist) to 'dashboard/data/orders.parquet' (format parquet, compression zstd)")
con.execute("copy store_nights to 'dashboard/data/store_nights.parquet' (format parquet)")
con.execute("copy (select customer_id, experiment_group from assignment) to 'dashboard/data/assignment.parquet' (format parquet)")
