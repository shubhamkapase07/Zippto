# Zippto Night Owl — decision report

**Analysis window:** 28 Sep–22 Nov 2026 (8 launch weeks) · **Currency:** INR · **Population:** cleaned delivered orders unless an assigned-user denominator is specified.

## CFO memo

**Decision: do not make blanket midnight–4 AM free delivery permanent.** Keep night delivery available while redesigning the economics and run a targeted follow-up by city/store. The experiment shows that free delivery created incremental night frequency, but at a material contribution cost, and the demand lift faded sharply by week eight.

1. Night orders average **−₹24.36 contribution per order**, versus **+₹94.88 by day**, after discounts, rider cost, packaging, and the full cost of enabled store-nights. All four cities are negative at night; Hyderabad is worst at **−₹54.67/order**.
2. Free delivery increased night orders per assigned user from **0.650 to 0.747** (**+14.9%**, Welch p<0.001; bootstrap 95% CI for absolute difference **+0.068 to +0.126**). But contribution per assigned user was **₹301.95 vs ₹316.43**, a **−₹14.47** difference (p<0.001; 95% CI **−₹20.78 to −₹8.19**). Conversion did not move significantly.
3. The treatment’s night-order lift fell from **30.3% in week 1** to **0.5% in week 8**. This is consistent with a novelty effect or converging usage, though week-by-week ratios are descriptive and not a formal interaction test.

**Risks:** store costs are allocated across all enabled store-nights, including zero-order nights; this is the requested fully loaded view, but it makes the result sensitive to the future number of active stores and nights. The experiment is user-randomized, yet spillovers, operational capacity effects and the eight-week observation window can still bias extrapolation. Experiment AOV is calculated only among users who ordered, so it is conditional on a post-assignment outcome; treat its small difference as descriptive. Delivery fee waivers do not imply all other promo economics are captured outside the provided discounts.

## Data quality and cleaning log (M1)

| Issue | Raw count / before | Fix | After |
|---|---:|---|---:|
| Duplicate order rows | 340,249 rows; **3,702** repeated `order_id` rows | Keep first occurrence per `order_id`; deduplicate before filtering | 336,547 unique order IDs |
| Test orders | 917 total raw test rows (900 after dedup); 870 delivered test orders | Exclude `is_test = true` | 335,647 rows after test filter |
| Non-delivered orders | 18,696 after dedup (18,666 after test exclusion) | Keep only `status = DELIVERED`; refunds are separate rows, not orders | **316,981** delivered orders |
| City spelling variants | 13 raw spellings; 102,359 raw city values standardized | Case/whitespace normalization and alias map: Bombay→Mumbai; Bangalore/BLR→Bengaluru; Gurgaon→Gurugram; Hyd→Hyderabad | 4 cities; 0 unmapped delivered rows |
| UTC vs IST timestamps | **102,224** raw rows end in `Z`, all from `legacy_pos`; remaining rows are naive app timestamps | Convert `Z` timestamps from UTC to `Asia/Kolkata`; interpret naive app timestamps as IST. Do this before assigning night/day | All usable times in IST; night is local hour 00–03 |
| Refunds as negative rows | 10,128 raw `REFUNDED` rows; 10,005 after dedup; 0 unmatched retained refund links | Exclude refund rows from delivered-order count; link `-R` refund IDs to original order IDs and subtract their absolute GMV from net GMV and goods revenue | Refunded GMV retained as an order-level measure; refund rate uses refunded GMV / GMV |

Counts above use sequential filters where stated; the test and status categories overlap in raw data. Checks are in `outputs/results.json` and the cleaning is implemented in `analyze.py`.

## Unit economics (M2)

Revenue build per order: **(GMV − discounts − linked refunds) × 22% + delivery fee**. Contribution is that net revenue less hour-specific rider cost, ₹7 packaging, and allocated night store cost. The provided night store cost is **₹2,300 per enabled store per calendar night**, from launch through 22 Nov inclusive: 56 nights × 7 enabled stores per city = 224 store-nights/city, including zero-order nights. Each city’s full store-night cost is divided by that city’s night-order count.

| City | Day CM/order | Night CM/order |
|---|---:|---:|
| Bengaluru | ₹94.67 | −₹4.69 |
| Gurugram | ₹95.35 | −₹53.49 |
| Hyderabad | ₹94.91 | −₹54.67 |
| Mumbai | ₹94.83 | −₹12.34 |
| **All cities** | **₹94.88** | **−₹24.36** |

Night orders are not margin-positive in aggregate or in any city under this fully allocated cost method. The city ranking in Q7 is driven in part by city-level store-night cost per night order.

## Twelve answers and query logic (M3)

Queries below refer to the generated cleaned output CSVs; `answers.sql` contains executable DuckDB patterns for these answers. Q10 and Q11 are raw-input quality counts available in `outputs/results.json`.

| # | Answer | Query used |
|---:|---|---|
| 1 | **316,981 delivered orders** (all 16 weeks) | `SELECT count(*) FROM cleaned_orders;` |
| 2 | **Net GMV by city:** 1 Bengaluru ₹32,123,771.74; 2 Mumbai ₹29,164,027.49; 3 Gurugram ₹17,017,372.66; 4 Hyderabad ₹16,815,852.52 | `SELECT city_clean, SUM(gmv)-SUM(refund_gmv) net_gmv FROM since_launch_orders GROUP BY 1 ORDER BY 2 DESC;` |
| 3 | **16.89%** night orders | `SELECT 100*COUNT(*) FILTER (WHERE band='Night')/COUNT(*) FROM since_launch_orders;` |
| 4 | **AOV:** night ₹475.08; day ₹575.30 | `SELECT band, AVG(gmv) FROM since_launch_orders GROUP BY band;` |
| 5 | **On-time:** night 80.31%; day 66.58% | `SELECT band, 100*AVG((delivered_minutes<=promised_minutes)::INT) FROM since_launch_orders GROUP BY band;` |
| 6 | **Contribution/order:** night −₹24.36; day ₹94.88 | `SELECT band, AVG(contribution) FROM since_launch_orders GROUP BY band;` |
| 7 | **Hyderabad**, −₹54.67 contribution per night order | `SELECT city_clean, AVG(contribution) FROM since_launch_orders WHERE band='Night' GROUP BY 1 ORDER BY 2 LIMIT 1;` |
| 8 | **85.72%** of customers with ≥1 night order placed 2+ night orders | `WITH n AS (SELECT customer_id, COUNT(*) c FROM since_launch_orders WHERE band='Night' GROUP BY 1) SELECT 100*AVG((c>=2)::INT) FROM n;` |
| 9 | **Refunded GMV / GMV:** night 2.72%; day 1.81% | `SELECT band, 100*SUM(refund_gmv)/SUM(gmv) FROM since_launch_orders GROUP BY band;` |
| 10 | **3,702 duplicate order rows removed** | `SELECT COUNT(*) FROM (SELECT order_id FROM raw_orders GROUP BY 1 HAVING COUNT(*)>1);` with excess occurrences summed (`COUNT(*)-1`) |
| 11 | **102,224 raw rows** with UTC `Z` timestamps | `SELECT COUNT(*) FROM raw_orders WHERE ends_with(created_at,'Z');` |
| 12 | **Free delivery 0.747 vs control 0.650 night orders / assigned user; +14.85% lift** | `SELECT experiment_group, AVG(night_orders) FROM experiment_users GROUP BY 1;` lift = `(free/control - 1) × 100` |

## Experiment readout (M4)

Assignment has **21,098 free-delivery** and **20,902 control** customers. Groups are close to half. Pre-launch delivered orders/customer were 3.408 vs 3.414 (p=0.826); pre-launch GMV/customer ₹1,961.78 vs ₹1,972.91 (p=0.534). City counts are broadly balanced across Bengaluru, Gurugram, Hyderabad and Mumbai. This supports randomization on the checked pre-period dimensions, not proof against every imbalance.

The analysis unit is the assigned customer. Conversion is any delivered order since launch; frequency is delivered orders per assigned user; AOV is the mean of user-level GMV/orders among users with at least one order; contribution is total post-launch contribution per assigned user, including zero-order users. Welch unequal-variance tests and 3,000 user-level bootstrap percentile intervals are used. Intervals shown are for free minus control.

| Metric | Free delivery | Control | Difference (95% bootstrap CI) | Welch p |
|---|---:|---:|---:|---:|
| Conversion | 89.50% | 89.46% | +0.04 pp (−0.56, +0.64 pp) | 0.891 |
| Orders / assigned user | 4.201 | 4.071 | +0.129 (+0.064, +0.192) | <0.001 |
| Mean AOV per ordering user | ₹563.12 | ₹560.75 | +₹2.38 (−₹0.93, +₹5.68) | 0.169 |
| Contribution / assigned user | ₹301.95 | ₹316.43 | −₹14.47 (−₹20.78, −₹8.19) | <0.001 |
| Night orders / assigned user | 0.747 | 0.650 | +0.097 (+0.068, +0.126) | <0.001 |

Night orders per assigned user by group and weekly lift:

| Week | Control | Free delivery | Lift |
|---|---:|---:|---:|
| Sep 28–Oct 4 | 0.219 | 0.285 | 30.3% |
| Oct 5–11 | 0.213 | 0.265 | 24.6% |
| Oct 12–18 | 0.229 | 0.254 | 10.6% |
| Oct 19–25 | 0.215 | 0.243 | 13.3% |
| Oct 26–Nov 1 | 0.221 | 0.238 | 8.1% |
| Nov 2–8 | 0.220 | 0.244 | 10.7% |
| Nov 9–15 | 0.226 | 0.235 | 4.2% |
| Nov 16–22 | 0.227 | 0.228 | 0.5% |

The fading relative lift is evidence against treating the initial response as a stable long-run habit effect. The treatment still raises night frequency overall, while total contribution per assigned user falls. No claim is made that the weekly decay alone proves novelty; a longer experiment and a pre-registered treatment-by-week model would separate novelty from seasonality and capacity effects.

## Dashboard (M5)

Run `streamlit run dashboard.py`. It provides city, day/night, week and experiment-group filters; headline orders, GMV, AOV, contribution/order, repeat and on-time metrics; city × hour-band margin; weekly order trend; experiment arm summary; and a downloadable aggregate drill-down. The public dashboard uses aggregate cells only and includes no customer or order records. `outputs/` files are the dashboard’s data source.

## AI judgment (M7)

AI assisted with code scaffolding and drafting the analysis structure. I checked its output against raw row counts, unique order IDs, status/test filters, source-system timestamp counts, city totals, and independent group-by calculations. One initial AI-generated allocation divided each city’s store-night cost by the night-order count across all cities, understating each city’s allocated cost; I caught it while reconciling total store-night cost and corrected the divisor to each city’s night orders. The current calculation allocates the full 224 store-nights per city before deriving per-order contribution.
