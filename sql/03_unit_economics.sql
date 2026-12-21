-- by_hour_city: contribution build-up per order by hour band and city, since launch
SELECT city, hour_band, count(*) AS orders, round(avg(gmv),2) gmv, round(avg(discount),2) discount,
  round(avg(net_revenue),2) net_revenue, round(avg(rider_cost),2) rider, round(avg(packaging_cost),2) packaging,
  round(avg(store_cost),2) store, round(avg(contribution),2) contribution, round(avg(contribution-refunded),2) contribution_after_refunds
FROM orders WHERE since_launch GROUP BY 1,2 ORDER BY 1,2;

-- by_hour_band
SELECT hour_band, count(*) AS orders, round(avg(gmv),2) gmv, round(avg(discount),2) discount, round(avg(net_revenue),2) net_revenue,
  round(avg(rider_cost),2) rider, round(avg(packaging_cost),2) packaging, round(avg(store_cost),2) store,
  round(avg(contribution),2) contribution, round(avg(contribution-refunded),2) contribution_after_refunds
FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1;

-- by_hour
SELECT hr, count(*) orders, round(avg(contribution),2) contribution FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1;

-- night_day_group
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END period, experiment_group, count(*) orders, round(avg(gmv),2) gmv,
  round(avg(delivery_fee),2) delivery_fee, round(avg(net_revenue),2) net_revenue, round(avg(rider_cost),2) rider,
  round(avg(store_cost),2) store, round(avg(contribution),2) contribution, round(avg(contribution-refunded),2) contribution_after_refunds
FROM orders WHERE since_launch GROUP BY 1,2 ORDER BY 1 DESC,2;

-- night_totals
SELECT count(*) night_orders, sum(net_revenue) net_revenue, sum(rider_cost) rider, sum(packaging_cost) packaging,
  (SELECT sum(store_cost) FROM store_nights) store, sum(net_revenue-rider_cost-packaging_cost)-(SELECT sum(store_cost) FROM store_nights) contribution,
  sum(refunded) refunded FROM orders WHERE is_night;

-- night_store
SELECT store_id, city, count(*) orders, round(count(*)/56.0,1) orders_per_night, round(avg(contribution),2) contribution
FROM orders WHERE is_night GROUP BY 1,2 ORDER BY contribution;
