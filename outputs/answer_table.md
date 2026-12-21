# Answer table

All money in INR. "Since launch" = from 28 Sep 2026 00:00 IST. Queries run on the tables built by `01_clean.sql`.

## Q1: Delivered orders after cleaning (16 weeks)

|   delivered_orders |
|-------------------:|
|             316981 |

```sql
SELECT count(*) AS delivered_orders FROM orders
```

## Q2: Net GMV (GMV minus refunds) by city since launch, ranked

|   rank | city      |   net_gmv_inr |
|-------:|:----------|--------------:|
|      1 | Bengaluru |   32123771.74 |
|      2 | Mumbai    |   29164027.49 |
|      3 | Gurugram  |   17017372.66 |
|      4 | Hyderabad |   16815852.52 |

```sql
SELECT rank() OVER (ORDER BY sum(gmv-refunded) DESC) AS rank, city, round(sum(gmv-refunded),2) AS net_gmv_inr
FROM orders WHERE since_launch GROUP BY city ORDER BY rank
```

## Q3: Night share of orders since launch (%)

|   night_share_pct |   night_orders |   all_orders |
|------------------:|---------------:|-------------:|
|             16.89 |          29343 |       173726 |

```sql
SELECT round(100*avg(is_night::INT),2) AS night_share_pct, count(*) FILTER (WHERE is_night) AS night_orders, count(*) AS all_orders
FROM orders WHERE since_launch
```

## Q4: AOV (GMV) night vs day since launch

| period   |   aov_inr |
|:---------|----------:|
| night    |    475.08 |
| day      |    575.3  |

```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, round(avg(gmv),2) AS aov_inr
FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC
```

## Q5: On-time % night vs day since launch

| period   |   on_time_pct |
|:---------|--------------:|
| night    |         80.31 |
| day      |         66.58 |

```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, round(100*avg(on_time),2) AS on_time_pct
FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC
```

## Q6: Contribution margin per order, night vs day since launch (store cost of EVERY store-night counted)

| period   |   contribution_per_order_inr |
|:---------|-----------------------------:|
| night    |                       -21.52 |
| day      |                        97.17 |

```sql
WITH x AS (SELECT is_night, count(*) n, sum(net_revenue-rider_cost-packaging_cost) before_store FROM orders WHERE since_launch GROUP BY 1)
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period,
  round((before_store - CASE WHEN is_night THEN (SELECT sum(store_cost) FROM store_nights) ELSE 0 END)/n,2) AS contribution_per_order_inr
FROM x ORDER BY 1 DESC
```

## Q7: Night contribution margin per order by city (most negative first)

| city      |   night_contribution_per_order_inr |   night_orders |
|:----------|-----------------------------------:|---------------:|
| Hyderabad |                             -52.14 |           5061 |
| Gurugram  |                             -50.65 |           5239 |
| Mumbai    |                              -9.41 |           8973 |
| Bengaluru |                              -1.77 |          10070 |

```sql
WITH o AS (SELECT city, count(*) n, sum(net_revenue-rider_cost-packaging_cost) m FROM orders WHERE since_launch AND is_night GROUP BY 1),
s AS (SELECT city, sum(store_cost) sc FROM store_nights GROUP BY 1)
SELECT city, round((m-sc)/n,2) AS night_contribution_per_order_inr, n AS night_orders FROM o JOIN s USING (city) ORDER BY 2
```

## Q8: Night repeat rate

|   night_repeat_pct |   repeat_customers |   night_customers |
|-------------------:|-------------------:|------------------:|
|              85.72 |               7687 |              8968 |

```sql
SELECT round(100*avg((n>=2)::INT),2) AS night_repeat_pct, count(*) FILTER (WHERE n>=2) AS repeat_customers, count(*) AS night_customers
FROM (SELECT customer_id, count(*) n FROM orders WHERE since_launch AND is_night GROUP BY 1)
```

## Q9: Refund rate (refunded GMV / GMV), night vs day since launch

| period   |   refund_rate_pct |
|:---------|------------------:|
| night    |             2.719 |
| day      |             1.81  |

```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, round(100*sum(refunded)/sum(gmv),3) AS refund_rate_pct
FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC
```

## Q10: Duplicate rows removed

|   duplicate_rows_removed |
|-------------------------:|
|                     3702 |

```sql
SELECT (SELECT count(*) FROM typed)-(SELECT count(*) FROM dedup) AS duplicate_rows_removed
```

## Q11: Raw rows stamped in UTC

|   utc_rows |
|-----------:|
|     102224 |

```sql
SELECT count(*) AS utc_rows FROM raw WHERE created_at LIKE '%Z'
```

## Q12: Night orders per assigned user since launch, by group, and % lift

| experiment_group   |   users |   night_orders |   night_orders_per_user |   lift_vs_control_pct |
|:-------------------|--------:|---------------:|------------------------:|----------------------:|
| control            |   20902 |          13589 |                  0.6501 |                  0    |
| free_delivery      |   21098 |          15754 |                  0.7467 |                 14.85 |

```sql
WITH g AS (
  SELECT a.experiment_group, count(DISTINCT a.customer_id) AS users, count(o.order_id) AS night_orders
  FROM assignment a LEFT JOIN orders o ON o.customer_id=a.customer_id AND o.is_night AND o.since_launch
  GROUP BY 1)
SELECT experiment_group, users, night_orders, round(night_orders/users,4) AS night_orders_per_user,
  round(100*((night_orders/users) / (SELECT night_orders/users FROM g WHERE experiment_group='control') - 1),2) AS lift_vs_control_pct
FROM g ORDER BY 1
```
