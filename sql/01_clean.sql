-- DuckDB. Run from the repo root (python scripts/run_analysis.py does this).
CREATE OR REPLACE TABLE raw AS
SELECT * FROM read_csv(['data/raw/orders_part_1.csv','data/raw/orders_part_2.csv'], header=true, all_varchar=true);

-- Fix types, city spellings and time zones.
-- legacy_pos stamps UTC ("...Z"); app stamps IST. IST = UTC + 5h30m.
CREATE OR REPLACE TABLE typed AS
SELECT order_id, regexp_replace(order_id,'-R$','') AS base_order_id, customer_id, store_id, rider_id,
  CASE lower(trim(city))
    WHEN 'mumbai' THEN 'Mumbai' WHEN 'bombay' THEN 'Mumbai'
    WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru'
    WHEN 'gurugram' THEN 'Gurugram' WHEN 'gurgaon' THEN 'Gurugram'
    WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd' THEN 'Hyderabad' END AS city,
  CASE WHEN source_system='legacy_pos'
    THEN strptime(created_at,'%Y-%m-%dT%H:%M:%SZ') + INTERVAL 330 MINUTE
    ELSE strptime(created_at,'%Y-%m-%d %H:%M:%S') END AS created_ist,
  source_system, status, gmv::DOUBLE AS gmv, discount::DOUBLE AS discount, delivery_fee::DOUBLE AS delivery_fee,
  promo_code, promised_minutes::INT AS promised_minutes, delivered_minutes::DOUBLE AS delivered_minutes,
  lower(is_test)='true' AS is_test
FROM raw;

-- One row per (order_id, status). Copies agree on every field once city and time zone are fixed.
CREATE OR REPLACE TABLE dedup AS
SELECT * FROM typed QUALIFY row_number() OVER (PARTITION BY order_id, status ORDER BY source_system)=1;

CREATE OR REPLACE TABLE stores  AS SELECT * FROM read_csv('data/raw/stores.csv');
CREATE OR REPLACE TABLE customers AS SELECT * FROM read_csv('data/raw/customers.csv');
CREATE OR REPLACE TABLE assignment AS SELECT * FROM read_csv('data/raw/experiment_assignment.csv');
CREATE OR REPLACE TABLE rider_cost AS SELECT * FROM read_csv('data/raw/cost_rider_by_hour.csv');
CREATE OR REPLACE TABLE cost AS SELECT * FROM read_json('data/raw/cost_sheet.json');

-- Refunds linked to the original order (they are attributed to the ORDER's time, not the refund's).
CREATE OR REPLACE TABLE refunds AS
SELECT base_order_id, sum(-gmv) AS refunded FROM dedup WHERE status='REFUNDED' AND NOT is_test GROUP BY 1;

-- Night store cost: every night-enabled store, every night since launch, even with no orders.
CREATE OR REPLACE TABLE store_nights AS
SELECT s.store_id, s.city, d::DATE AS night,
  (SELECT night_store_cost_per_store_per_night_inr FROM cost) AS store_cost
FROM stores s, range(DATE '2026-09-28', (SELECT max(created_ist)::DATE + 1 FROM dedup WHERE status='DELIVERED'), INTERVAL 1 DAY) t(d)
WHERE s.night_enabled;

-- Order-level fact table (delivered, non-test).
CREATE OR REPLACE TABLE orders AS
WITH o AS (
  SELECT *, hour(created_ist) AS hr, created_ist::DATE AS order_date,
    hour(created_ist)<4 AS is_night, created_ist>=TIMESTAMP '2026-09-28' AS since_launch,
    date_diff('day', DATE '2026-08-03', created_ist::DATE)//7+1 AS week
  FROM dedup WHERE status='DELIVERED' AND NOT is_test),
per_night AS (SELECT store_id, order_date, count(*) AS n FROM o WHERE is_night GROUP BY 1,2)
SELECT o.order_id, o.customer_id, o.store_id, o.city, o.created_ist, o.order_date, o.week, o.hr, o.is_night, o.since_launch,
  CASE WHEN o.hr<4 THEN '00-04 Night' WHEN o.hr<12 THEN '04-12 Morning' WHEN o.hr<17 THEN '12-17 Afternoon'
       WHEN o.hr<22 THEN '17-22 Evening' ELSE '22-24 Late' END AS hour_band,
  a.experiment_group, o.gmv, o.discount, o.delivery_fee, o.promised_minutes, o.delivered_minutes,
  (o.delivered_minutes<=o.promised_minutes)::INT AS on_time,
  coalesce(f.refunded,0) AS refunded,
  c.gross_margin_on_goods*(o.gmv-o.discount) + o.delivery_fee AS net_revenue,
  r.rider_cost_per_order AS rider_cost, c.packaging_cost_per_order AS packaging_cost,
  CASE WHEN o.is_night AND o.since_launch THEN c.night_store_cost_per_store_per_night_inr/p.n ELSE 0 END AS store_cost
FROM o CROSS JOIN cost c
JOIN rider_cost r ON r.hour=o.hr
JOIN assignment a USING (customer_id)
LEFT JOIN refunds f ON f.base_order_id=o.order_id
LEFT JOIN per_night p ON p.store_id=o.store_id AND p.order_date=o.order_date;
ALTER TABLE orders ADD COLUMN contribution DOUBLE;
UPDATE orders SET contribution = net_revenue - rider_cost - packaging_cost - store_cost;
