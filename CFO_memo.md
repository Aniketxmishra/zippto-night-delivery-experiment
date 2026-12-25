# Zippto Night Owl — CFO Memo

**To:** CFO | **From:** Analytics | **Subject:** Free night delivery (00:00-04:00 IST)

## 1. Decision

Do not extend free night delivery on current evidence.

## 2. Evidence 1 — Unit Economics

Since launch (2026-09-28 to 2026-11-22), night orders lose money on both views. Formula A is cost sheet literal (headline); Formula B\* approximates a 22% gross-refund reversal (sensitivity only, not exact); the true refund effect may be smaller, since most refunds are partial.

- **Formula A (headline):** Night **−₹21.52**/order (total **−₹631,513.43**); day **₹97.17**/order.
- **Formula B\* (sensitivity):** Night **−₹24.36**/order; day **₹94.88**.
- **Cost gap:** Rider (**₹58.00**) + store (**₹70.23**, 896 store-nights × ₹2,300) = **₹128.23** > net revenue (**₹113.71**), before packaging (**₹7.00**).
- **City spread:** Bengaluru is close to break-even (**−₹1.77**, Formula A); Hyderabad is most negative (**−₹52.14**).

## 3. Evidence 2 — Experiment

Treatment/control split (21,098 vs 20,902; SRM `p=0.3389`) and city mix (`p=0.4925`) match random assignment, so imbalance does not appear to explain the lift.

- **Pooled lift (not durable):** **+14.85%** night orders/user (0.7467 vs 0.6501; 95% bootstrap CI `[+10.06%, +19.73%]`, `p=1.66e-10`).
- **Decay:** Lift fell from **+36.57%** (W1) to **-0.03%** (W8), slope **-4.26 pp/week** (`r=-0.902`, `p=0.0022`). Holm significant: W1–W6.
- **Final weeks (bootstrap 95% CI):** **W7** (**+7.47%**, `p_holm=0.1239`, `[-0.49%, +16.01%]`) includes zero, so the data does not show whether the lift persisted that week. W7's interval is wide, so this week is inconclusive rather than a null. W8 shows no measurable lift; its 95% interval runs from −7.13% to +7.56%, which includes zero.

## 4. Evidence 3 — Data Reliability

Cleaning changed answers, not just labels: **3,702** duplicate rows (**1,133** exact + **2,569** cross-format/city-variant) removed from **340,249** raw rows; **102,224** raw UTC rows (**30.04%**, all `legacy_pos`) converted to IST, shifting **17,710** rows across the night/day boundary.

## 5. Risks

- **(a)** An 8-week test may miss slower habit formation.
- **(b)** Per-order store cost depends on volume; break-even is **47.22** orders/store-night (cell 41). This assumes average night net revenue, rider, and packaging cost per order. Every city is below break-even (Hyderabad 22.59, Gurugram 23.39, Mumbai 40.06, Bengaluru 44.96).
- **(c)** On-time gap (**80.31%** night vs **66.58%** day) reflects promise difference (15 min night, 10 min day), not faster delivery (median 13.00 vs 9.00 min).
- **(d)** Night refunds (**2.72%** of GMV) are mostly partial (**99.4%** overall; mean ratio **0.59** night / **0.60** day).

## 6. Reconsider Only If

- **(a)** Night CM turns positive under Formula A;
- **(b)** A durable lift persists over 8+ weeks; or
- **(c)** The business funds the loss elsewhere *(business decision, not a data finding)*.

Two levers could improve Formula A night CM: lower store cost per night, or higher order volume per store-night.

*Terms:* **CM:** `0.22 × (GMV − discount) + delivery fee`, minus rider, packaging, and night store cost. **CI:** 95% plausible range. **Holm:** multiple-test correction across weeks. **SRM:** 50/50 split check.
