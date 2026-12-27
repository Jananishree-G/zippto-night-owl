# SQL Query Execution Results — Zippto Night Owl

Generated automatically by `src/run_sql.py` against `data/processed/zippto_night_owl.duckdb`.

## 01_data_quality_checks.sql

### DQ1: Raw table summary counts

|   raw_rows |   distinct_order_ids |   duplicate_order_id_rows |   rows_ending_in_z |   legacy_pos_rows |   raw_test_rows |   raw_city_variants |
|-----------:|---------------------:|--------------------------:|-------------------:|------------------:|----------------:|--------------------:|
|     340249 |               336547 |                      3702 |             102224 |            102224 |             917 |                  13 |

### DQ2: Raw status breakdown

| status    |   raw_rows |
|:----------|-----------:|
| DELIVERED |     321328 |
| REFUNDED  |      10128 |
| CANCELLED |       8793 |

### DQ3: Raw city spelling variants

| city      |   raw_rows |
|:----------|-----------:|
| Bengaluru |      80300 |
| Mumbai    |      72839 |
| Gurugram  |      42640 |
| Hyderabad |      42111 |
| Bombay    |      15687 |
| mumbai    |      15577 |
| bengaluru |      11624 |
| Bangalore |      11578 |
| BLR       |      11501 |
| Gurgaon   |       9228 |
| gurugram  |       9088 |
| hyderabad |       9041 |
| Hyd       |       9035 |

### DQ4: Verify 1:1 alignment between trailing 'Z' and source_system = 'legacy_pos'

| source_system   | timestamp_format   |   row_count |
|:----------------|:-------------------|------------:|
| app             | no_Z (IST)         |      238025 |
| legacy_pos      | ends_with_Z (UTC)  |      102224 |

### DQ5: Clean table referential integrity checks (expect 0 for every orphan count)

|   missing_customer_fk |   missing_store_fk |   missing_rider_fk |   order_store_city_mismatch |   order_rider_city_mismatch |
|----------------------:|-------------------:|-------------------:|----------------------------:|----------------------------:|
|                     0 |                  0 |                  0 |                           0 |                           0 |

### DQ6: Verify refund rows match parent delivered orders and check +6h timestamp lag impact

|   unique_refund_rows |   unmatched_refunds |   night_day_misclassified_if_own_ts |   launch_misclassified_if_own_ts |   median_refund_delay_hours |   total_refunded_gmv_inr |
|---------------------:|--------------------:|------------------------------------:|---------------------------------:|----------------------------:|-------------------------:|
|                10005 |                   0 |                                4303 |                               33 |                           6 |              3.37455e+06 |

### DQ7: Check non-test anomalies (expect 0 for all)

|   discount_gt_gmv_non_test |   delivered_missing_mins |   non_refund_non_positive_gmv |   refund_non_negative_gmv |
|---------------------------:|-------------------------:|------------------------------:|--------------------------:|
|                          0 |                        0 |                             0 |                         0 |

### DQ8: Verify store-nights completeness since launch (16 stores x 56 nights = 896)

|   total_store_nights |   night_enabled_stores |   nights_since_launch |   zero_order_store_nights |   min_orders_per_store_night |   median_orders_per_store_night |   max_orders_per_store_night |   total_night_store_cost_inr |
|---------------------:|-----------------------:|----------------------:|--------------------------:|-----------------------------:|--------------------------------:|-----------------------------:|-----------------------------:|
|                  896 |                     16 |                    56 |                         0 |                           10 |                              31 |                           66 |                   2.0608e+06 |

## 02_answer_all_12_questions.sql

### Q01: How many delivered orders are there after cleaning (all 16 weeks)?

|   delivered_orders_all_16_weeks |
|--------------------------------:|
|                          316981 |

### Q02: What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.

|   city_rank | city      |   delivered_orders |   gross_gmv_inr |   refunded_gmv_inr |   net_gmv_inr |
|------------:|:----------|-------------------:|----------------:|-------------------:|--------------:|
|           1 | Bengaluru |              58749 |     3.27689e+07 |             645157 |   3.21238e+07 |
|           2 | Mumbai    |              53326 |     2.97502e+07 |             586163 |   2.9164e+07  |
|           3 | Gurugram  |              31009 |     1.73517e+07 |             334294 |   1.70174e+07 |
|           4 | Hyderabad |              30642 |     1.7133e+07  |             317167 |   1.68159e+07 |

### Q03: What share of orders since launch are night orders (%)?

|   total_delivered_since_launch |   night_orders |   day_orders |   night_order_share_pct |
|-------------------------------:|---------------:|-------------:|------------------------:|
|                         173726 |          29343 |       144383 |                   16.89 |

### Q04: What is the average order value (GMV) of night orders and of day orders since launch?

| period   |   delivered_orders |   gross_gmv_inr |   aov_gmv_inr |   median_gmv_inr |
|:---------|-------------------:|----------------:|--------------:|-----------------:|
| Night    |              29343 |     1.39402e+07 |        475.08 |           429.37 |
| Day      |             144383 |     8.30637e+07 |        575.3  |           519.79 |

### Q05: What is the on-time % (delivered within promised minutes) for night and day orders since launch?

| period   |   delivered_orders |   on_time_orders |   on_time_pct |   avg_promised_minutes |   avg_delivered_minutes |
|:---------|-------------------:|-----------------:|--------------:|-----------------------:|------------------------:|
| Night    |              29343 |            23566 |         80.31 |                     15 |                   12.51 |
| Day      |             144383 |            96136 |         66.58 |                     10 |                    9.12 |

### Q06: What is the contribution margin per order for night and day orders since launch?

| period   |   orders |   net_revenue_per_order |   rider_cost_per_order |   packaging_cost_per_order |   night_store_cost_per_order |   contribution_margin_per_order |   total_contribution_inr |
|:---------|---------:|------------------------:|-----------------------:|---------------------------:|-----------------------------:|--------------------------------:|-------------------------:|
| Night    |    29343 |                  113.71 |                  58    |                          7 |                        70.23 |                          -21.52 |        -631513           |
| Day      |   144383 |                  138.99 |                  34.81 |                          7 |                         0    |                           97.17 |              1.40303e+07 |

### Q07: Which city has the most negative contribution margin per night order?

| city      |   night_orders |   store_nights |   net_rev_per_order |   rider_cost_per_order |   pkg_cost_per_order |   store_cost_per_order |   cm_per_night_order |   total_night_cm_inr |
|:----------|---------------:|---------------:|--------------------:|-----------------------:|---------------------:|-----------------------:|---------------------:|---------------------:|
| Hyderabad |           5061 |            224 |              114.65 |                     58 |                    7 |                 101.8  |               -52.14 |            -263896   |
| Gurugram  |           5239 |            224 |              112.68 |                     58 |                    7 |                  98.34 |               -50.65 |            -265380   |
| Mumbai    |           8973 |            224 |              113.01 |                     58 |                    7 |                  57.42 |                -9.41 |             -84421.6 |
| Bengaluru |          10070 |            224 |              114.39 |                     58 |                    7 |                  51.16 |                -1.77 |             -17815.7 |

### Q08: What is the night repeat rate (of customers with >=1 night order since launch, % with >=2)?

|   night_customers |   repeat_night_customers |   one_time_night_customers |   night_repeat_rate_pct |
|------------------:|-------------------------:|---------------------------:|------------------------:|
|              8968 |                     7687 |                       1281 |                   85.72 |

### Q09: What is the refund rate (refunded GMV as % of GMV) for night and day orders since launch?

| period   |   delivered_orders |   refunded_orders |   gross_gmv_inr |   refunded_gmv_inr |   refund_rate_gmv_pct |   refund_rate_orders_pct |
|:---------|-------------------:|------------------:|----------------:|-------------------:|----------------------:|-------------------------:|
| Night    |              29343 |              1357 |     1.39402e+07 |   378998           |                  2.72 |                     4.62 |
| Day      |             144383 |              4320 |     8.30637e+07 |        1.50378e+06 |                  1.81 |                     2.99 |

### Q10: How many duplicate order rows did you remove?

|   raw_rows |   unique_order_ids |   duplicate_order_rows_removed |   non_test_duplicate_rows_removed |   test_duplicate_rows_removed |
|-----------:|-------------------:|-------------------------------:|----------------------------------:|------------------------------:|
|     340249 |             336547 |                           3702 |                              3685 |                            17 |

### Q11: How many raw rows have timestamps stamped in UTC?

|   raw_rows_total |   raw_utc_rows_by_z_suffix |   raw_utc_rows_by_source_system |   pct_utc_rows |
|-----------------:|---------------------------:|--------------------------------:|---------------:|
|           340249 |                     102224 |                          102224 |          30.04 |

### Q12: Experiment — night orders per assigned user (free_delivery vs control) since launch, and % lift.

| experiment_group   |   assigned_users |   night_orders |   users_with_night_order |   night_conversion_pct |   night_orders_per_assigned_user |   pct_lift_vs_control |
|:-------------------|-----------------:|---------------:|-------------------------:|-----------------------:|---------------------------------:|----------------------:|
| free_delivery      |            21098 |          15754 |                     4542 |                  21.53 |                           0.7467 |                 14.85 |
| control            |            20902 |          13589 |                     4426 |                  21.18 |                           0.6501 |                  0    |

## 03_unit_economics.sql

### UE1: Full P&L breakdown (Night vs Day since launch)

| period   |   orders |   gross_gmv_inr |   refunded_gmv_inr |   net_gmv_inr |   total_discount_inr |   goods_margin_inr |   delivery_fee_inr |   net_revenue_inr |   rider_cost_inr |   packaging_cost_inr |   night_store_cost_inr |   total_cost_inr |      total_cm_inr |   cm_per_order_inr |   total_cm_after_refunds_inr |   cm_after_refunds_per_order_inr |
|:---------|---------:|----------------:|-------------------:|--------------:|---------------------:|-------------------:|-------------------:|------------------:|-----------------:|---------------------:|-----------------------:|-----------------:|------------------:|-------------------:|-----------------------------:|---------------------------------:|
| Night    |    29343 |     1.39402e+07 |   378998           |   1.35612e+07 |     318079           |        2.99686e+06 |   339725           |       3.33658e+06 |      1.70189e+06 |     205401           |             2.0608e+06 |      3.9681e+06  | -631513           |             -21.52 |            -714893           |                           -24.36 |
| Day      |   144383 |     8.30637e+07 |        1.50378e+06 |   8.15599e+07 |          1.69311e+06 |        1.79015e+07 |        2.16574e+06 |       2.00673e+07 |      5.02627e+06 |          1.01068e+06 |             0          |      6.03695e+06 |       1.40303e+07 |              97.17 |                  1.36995e+07 |                            94.88 |

### UE2: Hourly profitability profile (since launch, all active hours)

|   hour_ist | period   |   orders |   aov_gmv |   net_rev_per_order |   rider_cost_per_order |   pkg_cost_per_order |   store_cost_per_order |   cm_per_order |      total_cm_inr |
|-----------:|:---------|---------:|----------:|--------------------:|-----------------------:|---------------------:|-----------------------:|---------------:|------------------:|
|          0 | Night    |    12281 |    475.64 |              113.85 |                     58 |                    7 |                  70.09 |         -21.24 | -260846           |
|          1 | Night    |     8796 |    473.46 |              113.2  |                     58 |                    7 |                  70.04 |         -21.84 | -192128           |
|          2 | Night    |     5303 |    475.11 |              113.93 |                     58 |                    7 |                  70.49 |         -21.55 | -114295           |
|          3 | Night    |     2963 |    477.45 |              114.24 |                     58 |                    7 |                  70.92 |         -21.68 |  -64243.3         |
|          6 | Day      |     1407 |    579.61 |              139.63 |                     34 |                    7 |                   0    |          98.63 |  138767           |
|          7 | Day      |     2922 |    576.16 |              139.36 |                     34 |                    7 |                   0    |          98.36 |  287399           |
|          8 | Day      |     4297 |    571.28 |              138.03 |                     34 |                    7 |                   0    |          97.03 |  416931           |
|          9 | Day      |     5903 |    572.88 |              138.52 |                     34 |                    7 |                   0    |          97.52 |  575664           |
|         10 | Day      |     7253 |    573.93 |              138.69 |                     34 |                    7 |                   0    |          97.69 |  708562           |
|         11 | Day      |     8763 |    572.83 |              138.49 |                     34 |                    7 |                   0    |          97.49 |  854289           |
|         12 | Day      |     8742 |    581.49 |              140.32 |                     34 |                    7 |                   0    |          99.32 |  868299           |
|         13 | Day      |     7191 |    579.69 |              139.96 |                     34 |                    7 |                   0    |          98.96 |  711591           |
|         14 | Day      |     7345 |    579.19 |              139.88 |                     34 |                    7 |                   0    |          98.88 |  726310           |
|         15 | Day      |     7226 |    577.15 |              139.26 |                     34 |                    7 |                   0    |          98.26 |  709995           |
|         16 | Day      |     8931 |    578.99 |              139.89 |                     34 |                    7 |                   0    |          98.89 |  883190           |
|         17 | Day      |    10199 |    569.06 |              137.62 |                     34 |                    7 |                   0    |          96.62 |  985412           |
|         18 | Day      |    11572 |    570.13 |              137.79 |                     34 |                    7 |                   0    |          96.79 |       1.12001e+06 |
|         19 | Day      |    13255 |    574.23 |              138.79 |                     34 |                    7 |                   0    |          97.79 |       1.2962e+06  |
|         20 | Day      |    13008 |    575.69 |              139.04 |                     34 |                    7 |                   0    |          98.04 |       1.27532e+06 |
|         21 | Day      |    11713 |    577.37 |              139.44 |                     34 |                    7 |                   0    |          98.44 |       1.153e+06   |
|         22 | Day      |     8833 |    573.43 |              138.63 |                     42 |                    7 |                   0    |          89.63 |  791705           |
|         23 | Day      |     5823 |    578.59 |              139.62 |                     42 |                    7 |                   0    |          90.62 |  527668           |

### UE3: Store-level night profitability (16 night-enabled stores since launch)

| store_id   | city      |   night_orders |   active_nights |   orders_per_night |   aov_gmv |   net_rev_per_order |   rider_cost_per_order |   store_cost_per_order |   cm_per_order |   total_cm_inr |
|:-----------|:----------|---------------:|----------------:|-------------------:|----------:|--------------------:|-----------------------:|-----------------------:|---------------:|---------------:|
| SHYD02     | Hyderabad |           1240 |              56 |               22.1 |    479.11 |              114.82 |                     58 |                 103.87 |         -54.05 |      -67020.6  |
| SHYD00     | Hyderabad |           1260 |              56 |               22.5 |    469.46 |              113.4  |                     58 |                 102.22 |         -53.82 |      -67813.5  |
| SGUR00     | Gurugram  |           1269 |              56 |               22.7 |    473.84 |              113.37 |                     58 |                 101.5  |         -53.13 |      -67416.6  |
| SHYD01     | Hyderabad |           1263 |              56 |               22.6 |    477.93 |              114.67 |                     58 |                 101.98 |         -52.31 |      -66070.1  |
| SGUR01     | Gurugram  |           1340 |              56 |               23.9 |    464.15 |              110.79 |                     58 |                  96.12 |         -50.33 |      -67436.8  |
| SGUR03     | Gurugram  |           1322 |              56 |               23.6 |    469.89 |              112.28 |                     58 |                  97.43 |         -50.14 |      -66291.7  |
| SGUR02     | Gurugram  |           1308 |              56 |               23.4 |    477.96 |              114.36 |                     58 |                  98.47 |         -49.11 |      -64234.8  |
| SHYD03     | Hyderabad |           1298 |              56 |               23.2 |    486.12 |              115.7  |                     58 |                  99.23 |         -48.53 |      -62991.9  |
| SMUM03     | Mumbai    |           2245 |              56 |               40.1 |    462.4  |              110.76 |                     58 |                  57.37 |         -11.61 |      -26060.9  |
| SMUM00     | Mumbai    |           2169 |              56 |               38.7 |    479.48 |              114.32 |                     58 |                  59.38 |         -10.07 |      -21832.7  |
| SMUM01     | Mumbai    |           2248 |              56 |               40.1 |    469.55 |              112.51 |                     58 |                  57.3  |          -9.78 |      -21989.7  |
| SMUM02     | Mumbai    |           2311 |              56 |               41.3 |    480.34 |              114.44 |                     58 |                  55.73 |          -6.29 |      -14538.2  |
| SBEN02     | Bengaluru |           2494 |              56 |               44.5 |    475.77 |              113.9  |                     58 |                  51.64 |          -2.75 |       -6855.6  |
| SBEN00     | Bengaluru |           2517 |              56 |               44.9 |    472.9  |              113.81 |                     58 |                  51.17 |          -2.36 |       -5952.62 |
| SBEN03     | Bengaluru |           2471 |              56 |               44.1 |    478.32 |              114.84 |                     58 |                  52.12 |          -2.28 |       -5644.12 |
| SBEN01     | Bengaluru |           2588 |              56 |               46.2 |    482.17 |              115.01 |                     58 |                  49.77 |           0.25 |         636.62 |

### UE4: Store-night breakeven check (Contribution BEFORE fixed store cost vs fixed ₹2,300/night)

| city      |   night_orders |   unit_cm_before_store_cost |   store_cost_per_order |   full_cm_per_order |   breakeven_orders_per_store_night |
|:----------|---------------:|----------------------------:|-----------------------:|--------------------:|-----------------------------------:|
| Hyderabad |           5061 |                       49.65 |                 101.8  |              -52.14 |                               46.3 |
| Gurugram  |           5239 |                       47.68 |                  98.34 |              -50.65 |                               48.2 |
| Mumbai    |           8973 |                       48.01 |                  57.42 |               -9.41 |                               47.9 |
| Bengaluru |          10070 |                       49.39 |                  51.16 |               -1.77 |                               46.6 |

### UE5: Night CM by experiment group (unit economics with vs without free delivery)

| experiment_group   |   night_orders |   aov_gmv |   avg_discount |   avg_delivery_fee |   net_rev_per_order |   var_cost_per_order |   cm_before_store_cost |   cm_after_store_cost |   total_cm_inr |
|:-------------------|---------------:|----------:|---------------:|-------------------:|--------------------:|---------------------:|-----------------------:|----------------------:|---------------:|
| free_delivery      |          15754 |    475.54 |          10.73 |                  0 |              102.26 |                   65 |                  37.26 |                -32.91 |        -518522 |
| control            |          13589 |    474.54 |          10.97 |                 25 |              126.99 |                   65 |                  61.99 |                 -8.31 |        -112991 |

## 04_city_and_hourly_analysis.sql

### CH1: City x Period summary since launch

| city      | period   |   orders |   gross_gmv_inr |   refunded_gmv_inr |   net_gmv_inr |   aov_gmv |   on_time_pct |   refund_rate_gmv_pct |   cm_per_order |      total_cm_inr |
|:----------|:---------|---------:|----------------:|-------------------:|--------------:|----------:|--------------:|----------------------:|---------------:|------------------:|
| Bengaluru | Night    |    10070 |     4.80663e+06 |           133805   |   4.67282e+06 |    477.32 |         80.26 |                  2.78 |          -1.77 |  -17815.7         |
| Bengaluru | Day      |    48679 |     2.79623e+07 |           511352   |   2.7451e+07  |    574.42 |         66.46 |                  1.83 |          96.98 |       4.7211e+06  |
| Gurugram  | Night    |     5239 |     2.46962e+06 |            67463.4 |   2.40216e+06 |    471.39 |         79.92 |                  2.73 |         -50.65 | -265380           |
| Gurugram  | Day      |    25770 |     1.4882e+07  |           266831   |   1.46152e+07 |    577.5  |         66.2  |                  1.79 |          97.63 |       2.5158e+06  |
| Hyderabad | Night    |     5061 |     2.42023e+06 |            58201.1 |   2.36203e+06 |    478.21 |         80.08 |                  2.4  |         -52.14 | -263896           |
| Hyderabad | Day      |    25581 |     1.47128e+07 |           258966   |   1.44538e+07 |    575.15 |         66.81 |                  1.76 |          97.14 |       2.48485e+06 |
| Mumbai    | Night    |     8973 |     4.24368e+06 |           119529   |   4.12415e+06 |    472.94 |         80.73 |                  2.82 |          -9.41 |  -84421.6         |
| Mumbai    | Day      |    44353 |     2.55065e+07 |           466634   |   2.50399e+07 |    575.08 |         66.81 |                  1.83 |          97.14 |       4.30857e+06 |

### CH2: Weekly order volume, GMV, and CM trend across all 16 weeks

|   week_num | week_start          | week_end            |   total_orders |   night_orders |   day_orders |   night_share_pct |   net_gmv_inr |   total_cm_inr |   night_cm_inr |   day_cm_inr |
|-----------:|:--------------------|:--------------------|---------------:|---------------:|-------------:|------------------:|--------------:|---------------:|---------------:|-------------:|
|          1 | 2026-08-03 00:00:00 | 2026-08-09 00:00:00 |          17931 |              0 |        17931 |              0    |   1.01408e+07 |    1.74566e+06 |            0   |  1.74566e+06 |
|          2 | 2026-08-10 00:00:00 | 2026-08-16 00:00:00 |          17841 |              0 |        17841 |              0    |   1.00539e+07 |    1.73378e+06 |            0   |  1.73378e+06 |
|          3 | 2026-08-17 00:00:00 | 2026-08-23 00:00:00 |          17889 |              0 |        17889 |              0    |   1.01598e+07 |    1.74678e+06 |            0   |  1.74678e+06 |
|          4 | 2026-08-24 00:00:00 | 2026-08-30 00:00:00 |          17993 |              0 |        17993 |              0    |   1.01408e+07 |    1.7436e+06  |            0   |  1.7436e+06  |
|          5 | 2026-08-31 00:00:00 | 2026-09-06 00:00:00 |          17958 |              0 |        17958 |              0    |   1.01833e+07 |    1.75209e+06 |            0   |  1.75209e+06 |
|          6 | 2026-09-07 00:00:00 | 2026-09-13 00:00:00 |          17813 |              0 |        17813 |              0    |   1.00997e+07 |    1.74028e+06 |            0   |  1.74028e+06 |
|          7 | 2026-09-14 00:00:00 | 2026-09-20 00:00:00 |          17698 |              0 |        17698 |              0    |   1.00691e+07 |    1.73379e+06 |            0   |  1.73379e+06 |
|          8 | 2026-09-21 00:00:00 | 2026-09-27 00:00:00 |          18132 |              0 |        18132 |              0    |   1.02882e+07 |    1.76813e+06 |            0   |  1.76813e+06 |
|          9 | 2026-09-28 00:00:00 | 2026-10-04 00:00:00 |          21954 |           3946 |        18008 |             17.97 |   1.20038e+07 |    1.68293e+06 |       -74807.4 |  1.75774e+06 |
|         10 | 2026-10-05 00:00:00 | 2026-10-11 00:00:00 |          21909 |           3766 |        18143 |             17.19 |   1.19965e+07 |    1.69002e+06 |       -71907.1 |  1.76192e+06 |
|         11 | 2026-10-12 00:00:00 | 2026-10-18 00:00:00 |          21968 |           3791 |        18177 |             17.26 |   1.1998e+07  |    1.68624e+06 |       -73619.1 |  1.75986e+06 |
|         12 | 2026-10-19 00:00:00 | 2026-10-25 00:00:00 |          21657 |           3560 |        18097 |             16.44 |   1.1852e+07  |    1.67455e+06 |       -84807.8 |  1.75936e+06 |
|         13 | 2026-10-26 00:00:00 | 2026-11-01 00:00:00 |          21422 |           3538 |        17884 |             16.52 |   1.1724e+07  |    1.64831e+06 |       -83929.2 |  1.73224e+06 |
|         14 | 2026-11-02 00:00:00 | 2026-11-08 00:00:00 |          21794 |           3637 |        18157 |             16.69 |   1.19145e+07 |    1.67611e+06 |       -77843.3 |  1.75395e+06 |
|         15 | 2026-11-09 00:00:00 | 2026-11-15 00:00:00 |          21548 |           3567 |        17981 |             16.55 |   1.18459e+07 |    1.67745e+06 |       -84179.6 |  1.76163e+06 |
|         16 | 2026-11-16 00:00:00 | 2026-11-22 00:00:00 |          21474 |           3538 |        17936 |             16.48 |   1.17863e+07 |    1.66319e+06 |       -80419.9 |  1.74361e+06 |

### CH3: Promo code impact (since launch)

| period   | promo_code   |   orders |   aov_gmv |   avg_discount |   net_rev_per_order |   cm_per_order |     total_cm_inr |
|:---------|:-------------|---------:|----------:|---------------:|--------------------:|---------------:|-----------------:|
| Night    | NONE         |    24026 |    475.68 |           0    |              116.21 |         -19    | -456541          |
| Night    | NIGHT15      |     5317 |    472.33 |          59.82 |              102.41 |         -32.91 | -174973          |
| Day      | NONE         |   118551 |    575.46 |           0    |              141.6  |          99.79 |       1.183e+07  |
| Day      | SAVE15       |    25832 |    574.57 |          65.54 |              126.99 |          85.18 |       2.2003e+06 |

### CH4: On-time delivery SLA by hour (since launch)

|   hour_ist | period   |   orders |   avg_promised_min |   avg_delivered_min |   on_time_pct |   refund_rate_gmv_pct |
|-----------:|:---------|---------:|-------------------:|--------------------:|--------------:|----------------------:|
|          0 | Night    |    12281 |                 15 |               12.48 |         80.93 |                  2.8  |
|          1 | Night    |     8796 |                 15 |               12.54 |         80.12 |                  2.47 |
|          2 | Night    |     5303 |                 15 |               12.59 |         79.37 |                  2.65 |
|          3 | Night    |     2963 |                 15 |               12.46 |         80.02 |                  3.26 |
|          6 | Day      |     1407 |                 10 |                9.2  |         64.89 |                  1.48 |
|          7 | Day      |     2922 |                 10 |                9.05 |         67.08 |                  1.73 |
|          8 | Day      |     4297 |                 10 |                9.16 |         66.33 |                  2.06 |
|          9 | Day      |     5903 |                 10 |                9.13 |         66.88 |                  2.02 |
|         10 | Day      |     7253 |                 10 |                9.11 |         66.26 |                  1.9  |
|         11 | Day      |     8763 |                 10 |                9.13 |         66.45 |                  1.78 |
|         12 | Day      |     8742 |                 10 |                9.05 |         67.6  |                  1.81 |
|         13 | Day      |     7191 |                 10 |                9.07 |         66.74 |                  1.96 |
|         14 | Day      |     7345 |                 10 |                9.07 |         67.6  |                  1.8  |
|         15 | Day      |     7226 |                 10 |                9.09 |         67.23 |                  1.9  |
|         16 | Day      |     8931 |                 10 |                9.13 |         66.52 |                  1.6  |
|         17 | Day      |    10199 |                 10 |                9.16 |         66.07 |                  1.73 |
|         18 | Day      |    11572 |                 10 |                9.12 |         66.36 |                  1.85 |
|         19 | Day      |    13255 |                 10 |                9.14 |         66.62 |                  1.86 |
|         20 | Day      |    13008 |                 10 |                9.18 |         65.64 |                  1.6  |
|         21 | Day      |    11713 |                 10 |                9.16 |         65.81 |                  1.82 |
|         22 | Day      |     8833 |                 10 |                9.07 |         67.54 |                  1.88 |
|         23 | Day      |     5823 |                 10 |                9.11 |         67.03 |                  1.8  |

## 05_customer_and_experiment.sql

### CE1: Night order frequency distribution (customers with >=1 night order since launch)

| frequency_bucket   |   customers |   pct_of_night_customers |   total_night_orders |   pct_of_night_orders |
|:-------------------|------------:|-------------------------:|---------------------:|----------------------:|
| 1 order            |        1281 |                    14.28 |                 1281 |                  4.37 |
| 2 orders           |        2056 |                    22.93 |                 4112 |                 14.01 |
| 3 orders           |        2060 |                    22.97 |                 6180 |                 21.06 |
| 4–5 orders         |        2646 |                    29.5  |                11630 |                 39.63 |
| 6+ orders          |         925 |                    10.31 |                 6140 |                 20.92 |

### CE2: Randomization balance check — pre-launch behaviour & city mix across groups

| experiment_group   |   assigned_users |   share_of_users_pct |   pre_orders_per_user |   pre_gmv_per_user |   pct_bengaluru |   pct_mumbai |   pct_gurugram |   pct_hyderabad |
|:-------------------|-----------------:|---------------------:|----------------------:|-------------------:|----------------:|-------------:|---------------:|----------------:|
| free_delivery      |            21098 |                50.23 |                3.4076 |            1961.78 |           34.39 |        30.27 |          17.67 |           17.67 |
| control            |            20902 |                49.77 |                3.4141 |            1972.91 |           34.06 |        29.92 |          18.17 |           17.85 |

### CE3: Experiment ITT user-level summary (night & day since launch)

| experiment_group   |   assigned_users |   total_night_orders |   night_orders_per_user |   day_orders_per_user |   night_gmv_per_user |   night_net_rev_per_user |   night_cm_per_user |   total_cm_per_user |   pct_users_2plus_night |
|:-------------------|-----------------:|---------------------:|------------------------:|----------------------:|---------------------:|-------------------------:|--------------------:|--------------------:|------------------------:|
| free_delivery      |            21098 |                15754 |                  0.7467 |                3.4539 |               355.09 |                    76.36 |              -24.58 |              311.97 |                   18.97 |
| control            |            20902 |                13589 |                  0.6501 |                3.4213 |               308.51 |                    82.56 |               -5.41 |              326.13 |                   17.63 |

### CE4: Experiment lift stratified by city

| city      | experiment_group   |   assigned_users |   night_orders |   night_orders_per_user |
|:----------|:-------------------|-----------------:|---------------:|------------------------:|
| Bengaluru | free_delivery      |             7255 |           5339 |                  0.7359 |
| Bengaluru | control            |             7119 |           4731 |                  0.6646 |
| Gurugram  | free_delivery      |             3729 |           2854 |                  0.7654 |
| Gurugram  | control            |             3798 |           2385 |                  0.628  |
| Hyderabad | free_delivery      |             3727 |           2655 |                  0.7124 |
| Hyderabad | control            |             3731 |           2406 |                  0.6449 |
| Mumbai    | free_delivery      |             6387 |           4906 |                  0.7681 |
| Mumbai    | control            |             6254 |           4067 |                  0.6503 |

### CE5: Observational comparison — Daytime behaviour of Night customers vs Day-only customers

| customer_segment              |   customers |   avg_pre_launch_day_orders |   avg_pre_launch_day_gmv |   avg_post_launch_day_orders |   avg_post_launch_day_gmv |
|:------------------------------|------------:|----------------------------:|-------------------------:|-----------------------------:|--------------------------:|
| Night Orderers (since launch) |        8968 |                        3.45 |                  1991.08 |                         3.44 |                   1976.54 |
| Day-Only / No Night Orders    |       33032 |                        3.4  |                  1960.87 |                         3.44 |                   1978.02 |
