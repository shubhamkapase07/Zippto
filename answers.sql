-- Query patterns for the cleaned outputs produced by analyze.py.
-- DuckDB can read each CSV with read_csv_auto('outputs/<file>.csv').

-- Q1: delivered clean orders, all 16 weeks
SELECT count(*) AS delivered_orders
FROM read_csv_auto('outputs/cleaned_orders.csv');

-- Q2: net GMV by city since launch, ranked
SELECT city_clean, sum(gmv) - sum(refund_gmv) AS net_gmv
FROM read_csv_auto('outputs/since_launch_orders.csv')
GROUP BY city_clean ORDER BY net_gmv DESC;

-- Q3: night share of delivered since-launch orders
SELECT 100.0 * count(*) FILTER (WHERE band='Night') / count(*) AS night_share_pct
FROM read_csv_auto('outputs/since_launch_orders.csv');

-- Q4: AOV by band
SELECT band, avg(gmv) AS aov
FROM read_csv_auto('outputs/since_launch_orders.csv') GROUP BY band;

-- Q5: on-time rate by band
SELECT band, 100.0 * avg((delivered_minutes <= promised_minutes)::INT) AS on_time_pct
FROM read_csv_auto('outputs/since_launch_orders.csv') GROUP BY band;

-- Q6: contribution margin per order by band (costs are allocated in analyze.py)
SELECT band, avg(contribution) AS contribution_per_order
FROM read_csv_auto('outputs/since_launch_orders.csv') GROUP BY band;

-- Q7: city with lowest night contribution per order
SELECT city_clean, avg(contribution) AS night_cm_per_order
FROM read_csv_auto('outputs/since_launch_orders.csv') WHERE band='Night'
GROUP BY city_clean ORDER BY night_cm_per_order LIMIT 1;

-- Q8: share of night-order customers with 2+ night orders
WITH n AS (SELECT customer_id, count(*) AS n FROM read_csv_auto('outputs/since_launch_orders.csv') WHERE band='Night' GROUP BY customer_id)
SELECT 100.0 * count(*) FILTER (WHERE n>=2) / count(*) AS repeat_pct FROM n;

-- Q9: refunded GMV as a share of GMV by band
SELECT band, 100.0 * sum(refund_gmv) / sum(gmv) AS refund_rate_pct
FROM read_csv_auto('outputs/since_launch_orders.csv') GROUP BY band;

-- Q10: sum excess occurrences beyond the retained first order row.
SELECT sum(n-1) AS duplicate_order_rows_removed
FROM (SELECT count(*) AS n FROM read_csv_auto('1797833337810-zippto_night_owl_v1.1/orders.csv') GROUP BY order_id HAVING count(*)>1);

-- Q11: raw timestamp rows stamped in UTC.
SELECT count(*) AS utc_rows
FROM read_csv_auto('1797833337810-zippto_night_owl_v1.1/orders.csv') WHERE ends_with(created_at,'Z');

-- Q12: all assigned users are retained, so users with zero night orders count in the mean.
SELECT experiment_group, avg(night_orders) AS night_orders_per_assigned_user
FROM read_csv_auto('outputs/experiment_users.csv') GROUP BY experiment_group;
