# Zippto Night Owl

- **Live dashboard:** https://zippto-ytjudutw3h9jevvcuqpmyw.streamlit.app/
- **Report:** https://drive.google.com/file/d/13QQ5nGmAO0X2O1AJDDFaIlKV8mghWkSC/view?usp=sharing
- **CFO memo:** [reports/cfo_memo.pdf](reports/cfo_memo.pdf)
- **12 answers with queries:** [outputs/answer_table.md](outputs/answer_table.md)
- **AI log:** [AI_LOG.md](AI_LOG.md)

## Run
Put the organiser's data files in `data/raw/` (this repo's copy splits orders into `orders_part_1.csv` and `orders_part_2.csv`;
if you have a single `orders.csv`, change the file list in `sql/01_clean.sql` and `scripts/verify.py`).

```
pip install -r requirements.txt
python scripts/run_analysis.py           # cleaning, 12 answers, unit economics
python scripts/experiment_and_bonus.py   # experiment, scenarios, habit, forecast
python scripts/build_docs.py             # report and memo PDFs
python scripts/verify.py                 # independent check of the 12 answers
streamlit run dashboard/app.py
```

## Layout
`sql/` cleaning, questions, unit economics (DuckDB) · `scripts/` · `dashboard/` Streamlit app and its data · `outputs/` result tables · `reports/`

## Deploy the dashboard
On share.streamlit.io choose this repo, main file `dashboard/app.py`. It uses `dashboard/requirements.txt`.
