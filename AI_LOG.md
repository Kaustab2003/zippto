# AI judgment log

**Tool used:** Claude (Anthropic). It wrote the SQL, Python, dashboard, report and memo drafts in this repo.

## Where AI helped
- Profiling the raw files and finding the data issues (duplicates, city spellings, mixed time zones, refund and test rows).
- Writing the DuckDB cleaning script and the 12 queries, the experiment statistics and the Streamlit app.

## How the output was checked
- All 12 answers were recomputed with a second implementation in pandas (`scripts/verify.py`); they match.
  Both were written by the same AI, so this catches coding slips, not a wrong definition.
- Time-zone fix: after adding 5h30m, the duplicate pairs from the two source systems have identical timestamps,
  and no night order appears before the 28 Sep launch.
- Dashboard numbers were compared with the query results; its SQL box was tested against reading server files.

## Where AI was wrong
1. **Night margin without free delivery.** A rough estimate during the work suggested nights would turn slightly profitable
   if everyone paid the ₹25 fee. It used the all-day average order value (about ₹560) for night orders.
   The real night value is ₹475, and the computed result is a loss of about ₹13.5 per order. The estimate was discarded.
2. **Weekday pattern in the forecast.** The first forecast design assumed day-of-week effects mattered.
   The backtest showed a flat average was slightly better (8.7% vs 9.2% daily error), so the flat model is used.

## Judgment calls a person should confirm
- Margin follows `cost_sheet.json`, which does not subtract refunds; the after-refund view is shown beside it.
- City = the city on the order (it matches the store's city on every cleaned row).
- Refunds count against the time and city of the original order, not of the refund.
