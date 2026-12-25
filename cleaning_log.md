# Zippto Night Owl — Cleaning Log (Phase 2 — Applied & Verified)

> **Status: ALL 5 APPROVED DECISIONS APPLIED AND VERIFIED in [analysis_working_log.ipynb](file:///c:/Users/anike/Downloads/1797833337810-zippto_night_owl_v1.1/analysis_working_log.ipynb) (cells 21–22).**  
> **Phase 3 Stop:** Raw `orders.csv` (`340,249 × 15`) remains untouched in `orders_raw`. No business questions (Q1–Q12), margin calculations, or experiment analysis have been started.

## Verbatim Question Wording Check (`questions.md`)
Confirmed directly from [questions.md](file:///c:/Users/anike/Downloads/1797833337810-zippto_night_owl_v1.1/questions.md#L19-L20):
- **Q9:** `What is the **refund rate** (refunded GMV as % of GMV) for night and for day orders since launch?`
- **Q10:** `How many **duplicate order rows** did you remove?`

**Recorded duplicate figures for Q10:**
- **Headline duplicate count (all removed duplicate rows):** **`3,702`** (`1,133` exact 15-col + `2,569` cross-format/city-variant)
- **Delivered-only figure (non-test `DELIVERED` duplicates):** **`3,461`** (`1,048` exact + `2,413` cross-format/city-variant)

*(Q9 refund rate has **not** been computed yet.)*

---

## Cleaning Log Table (Applied)

| # | Issue | Rows Affected Before | Rows Affected After | Status | Decision Applied | Reason |
|---|---|---|---|---|---|---|
| 1a | **Exact duplicate rows** (all 15 columns identical) | `1,133` extra copies (`2,266` rows involved) out of `340,249` raw rows | `0` exact duplicates | **Applied & Verified** | Dropped as part of `order_id` dedup (Step 3) | Pure ingestion duplicates; identical across all 15 columns. |
| 1b | **Cross-format / cross-source duplicate `order_id` rows** | `2,569` extra copies (`5,138` rows; all groups size `2`: `1,022` city-only `0.0 min`, `775` ts+source `330.0 min`, `772` city+ts+source `330.0 min`) | `0` duplicate `order_id` rows (`336,547` unique `order_id`s; **`3,702` total dropped**; `app` retained: `236,180`, `legacy_pos`: `100,367`) | **Applied & Verified** | Normalized `city` and UTC→IST first, then deduplicated on `order_id` preferring `source_system == 'app'` (saved removed rows to `removed_dups_df`) | **0 collisions:** ALL `1,547` cross-format pairs have exact `+330.0 min` raw gap; ALL `2,569` pairs have `0.0 sec` IST gap and `0` mismatches across all 9 key fields. |
| 2 | **Non-canonical city spellings & trailing whitespace** | `102,359` raw rows across 9 non-canonical variants (`20,665` trailing spaces) out of 13 raw values | `0` non-canonical rows (`Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`) | **Applied & Verified** | Explicit `13 → 4` mapping into `city`, keeping raw string in `city_raw` (Step 1) | `0` unmapped rows and `0` mismatches vs `stores.city`, `riders.city`, and `customers.city`. |
| 3 | **Mixed UTC and IST timestamps** | `102,224` raw `legacy_pos` rows stamped in UTC (`YYYY-MM-DDTHH:MM:SSZ`, ending `'Z'`); `238,025` raw `app` rows in IST (`YYYY-MM-DD HH:MM:SS`). `17,710` raw UTC rows flip night/day (`00:00–04:00`) | `0` UTC-stamped values in `created_at_ist` (all `Asia/Kolkata`, `NaT = 0`) | **Applied & Verified** | Parsed `legacy_pos` with `utc=True` → `tz_convert('Asia/Kolkata')`, `app` → `tz_localize('Asia/Kolkata')`; stored raw flag in `is_utc_raw` (Step 2) | `questions.md` requires IST for all night (`00:00–04:00 IST`) and launch (`≥ 2026-09-28 00:00 IST`) logic. |
| 4 | **Test orders** (`is_test == 'True'`) | `917` raw rows (`900` after dedup: `870 DELIVERED`, `30 CANCELLED`, `0 REFUNDED`) | `0` test rows in cleaned data (`335,647` non-test rows remaining) | **Applied & Verified** | Dropped all `is_test == 'True'` rows (saved to `test_orders_removed`, Step 4) | All `900` deduped test rows are `C_TEST_QA`, `T*`, `gmv = 1.0`. All non-test rows match `^O\d{7}(-R)?$` and `^C\d{6}$`. |
| 5a | **Refunds as separate negative `REFUNDED` rows (`-R` suffix)** | `10,128` raw rows (`10,005` after dedup; negative `gmv` `-3166.67` to `-24.55`, ratio `0.20–1.00`, `discount=0.0`, `delivery_fee=0.0`, empty `delivered_minutes`) | Separate `refunds_clean` table (`10,005 × 17`; `0` orphans; `100%` 1-to-1 match to `orders_clean`) | **Applied & Verified** | Split into `refunds_clean`, linked via `base_order_id = order_id.removesuffix('-R')` with `validate='one_to_one'` (Step 6) | Required for Q2 (net GMV) and Q9 (refund rate). Note nuance vs `questions.md`: refunds carry `-R` suffix rather than bare `order_id`. |
| 5b | **Refund timestamp `+6.0h` offset & post-end-date refunds** | `10,005 / 10,005` deduped refunds stamped exact `+6.0h` after parent (`4,303` night/day flips, `33` launch-boundary flips, `36` dated `2026-11-23` IST past 16-week end) | **0** refund timestamp columns in `refunds_clean` (`parent_created_at_ist` range: `2026-08-03 07:11:41+05:30` to `2026-11-22 23:03:47+05:30`) | **Applied & Verified** | **Excluded refund's own timestamps completely.** Inherited `parent_created_at_ist`, `order_date_ist`, `order_hour_ist`, `is_night`, `is_post_launch` strictly from parent `orders_clean` | Guarantees refund timestamps cannot be used anywhere and prevents misattributing `4,303` night/day, `33` launch-boundary, and `36` post-end-date refunds. |
| 6 | **`CANCELLED` orders** | `8,793` raw rows (`8,691` after dedup; `8,661` non-test after dedup) | `0` in `orders_clean` (`316,981` `DELIVERED`); `8,661 × 18` stored separately in `cancelled_orders` | **Applied & Verified** | Excluded from `orders_clean`; retained in `cancelled_orders` for audit (Step 6) | `questions.md` requires answering on **"delivered orders only"**. |
| 7 | **Blank `promo_code` strings (`''`)** | `280,899` raw rows (`277,075` post-dedup non-test; `259,991` in `orders_clean`), all with `discount == 0.0` | `0` empty strings (`259,991` `pd.NA` in `orders_clean`) | **Applied & Verified** | Replaced `''` with `pd.NA` (Step 5) | Cleanly separates no-promo orders from `'SAVE15'` and `'NIGHT15'`. |
| 8 | **Text-typed numeric & boolean columns** | All `340,249` raw rows loaded as `object` | Proper `float64`/`int64`/`bool` dtypes (`0` nulls on `orders_clean` numeric cols) | **Applied & Verified** | Cast numerics via `pd.to_numeric(..., errors='raise')`, `promised_minutes` → `int64`, `is_test` → `bool` (Step 5) | Required for accurate arithmetic; fails loudly on unexpected strings. |

---

## Verified Execution Waterfall (`analysis_working_log.ipynb`, Cell 21)

| Step | Operation | Before | After | Change / Notes |
|---|---|---:|---:|---|
| 0 | Start (`orders_raw`, kept untouched) | `340,249` | `340,249` | Loaded as text (`dtype=str, keep_default_na=False`) |
| 1 | City mapping (`13 → 4`, raw kept in `city_raw`) | `340,249` | `340,249` | `0` dropped; `4` canonical cities, `0` unmapped |
| 2 | UTC → IST conversion (`created_at_ist`) | `340,249` | `340,249` | `0` dropped; `102,224` UTC rows converted; `NaT = 0` |
| 3 | Dedup on `order_id`, preferring `'app'` | `340,249` | **`336,547`** | **`-3,702`** dropped (`3,461` non-test `DELIVERED`); `336,547` unique `order_id`s, `0` duplicates remaining |
| 4 | Drop test orders (`is_test == 'True'`) | `336,547` | **`335,647`** | **`-900`** dropped (saved in `test_orders_removed`) |
| 5 | Cast numeric/bool dtypes & blank `promo_code → pd.NA` | `335,647` | `335,647` | `0` dropped; `277,075` blank `promo_code` → `pd.NA` |
| 6 | Split by `status` | `335,647` | `316,981 + 10,005 + 8,661` | Sum check = `335,647` exact match |

### Final DataFrames in Memory (`analysis_working_log.ipynb`)
- `orders_raw`: **`340,249 × 15`** (untouched)
- `orders_clean` (`DELIVERED`, non-test): **`316,981 × 22`** (`unique order_id = 316,981`; IST range `2026-08-03 06:00:31+05:30` to `2026-11-22 23:59:33+05:30`; `Bengaluru: 107,135`, `Mumbai: 97,030`, `Gurugram: 56,772`, `Hyderabad: 56,044`)
- `refunds_clean` (`REFUNDED`, linked via `base_order_id`, **no refund timestamp column**): **`10,005 × 17`** (`unique base_order_id = 10,005`, `0` orphans, `0` nulls; `parent_created_at_ist` range `2026-08-03 07:11:41+05:30` to `2026-11-22 23:03:47+05:30`)
- `cancelled_orders` (audit): **`8,661 × 18`**
- `removed_dups_df` (audit): **`3,702 × 19`**
- `test_orders_removed` (audit): **`900 × 18`**

---

## Pre-Approval Verification Snapshot (Retained for Audit)
- **Cross-format duplicate audit (`2,569` pairs):** All size `2`; `1,547` cross-source pairs = exact `330.0 min` gap (`775` ts+source only, `772` city+ts+source); `1,022` city-only = `0.0 min`; all `2,569` IST gaps = `0.0 sec`; `0` field mismatches / `0` collisions.
- **Full `16 × 56 = 896` store-nights grid (delivered-only):** `896` active, `0` empty (`29,343` post-launch night delivered orders; `min=10`, `median=31`, `max=66`).
- **13 → 4 city mapping:** `'BLR'`, `'Bangalore'`, `'Bengaluru'`, `'bengaluru '` → `Bengaluru` (`115,003 → 107,135`); `'Gurgaon'`, `'Gurugram'`, `'gurugram'` → `Gurugram` (`60,956 → 56,772`); `'Hyd'`, `'Hyderabad'`, `'hyderabad '` → `Hyderabad` (`60,187 → 56,044`); `'Bombay'`, `'Mumbai'`, `'mumbai'` → `Mumbai` (`104,103 → 97,030`).
- **Discrepancies & data-quality notes vs `README.md` / `questions.md`:** (1) refund `order_id` uses `-R` suffix rather than bare `order_id`; (2) `36` refunds stamped on `2026-11-23` IST due to `+6.0h` offset (resolved by using parent timestamps only); (3) files sit directly in `1797833337810-zippto_night_owl_v1.1` rather than a `zippto/` subfolder; (4) `0` orders in hours `04–05` IST; (5) `0` empty post-launch night store-nights; (6) **no delivered timestamp exists in `orders.csv`**, so `delivered_minutes` cannot be cross-checked against a timestamp difference; (7) **UTC conversion moved `17,710` raw UTC rows across the night/day (`00:00–04:00`) boundary**, so this issue changes answers, not just labels.
