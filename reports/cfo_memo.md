# MEMORANDUM — OFFICE OF THE CFO

**TO:** Chief Financial Officer & Executive Leadership, Zippto  
**FROM:** Senior Data Analytics Team  
**DATE:** 26 December 2026  
**SUBJECT:** Zippto Night Owl (00:00–04:00 IST) — Profitability Verdict & Strategic Action Plan

---

## Executive Recommendation: **CONTINUE SELECTIVELY**

**Do NOT shut down Night Owl nationwide, and do NOT continue free delivery.**  
Immediately **terminate the ₹0 free-delivery offer** (revert to the ₹25 night fee), **retain night operations in Bengaluru and Mumbai**, and **consolidate (4 → 2 hubs) or pause Gurugram and Hyderabad** for 90 days.

---

## 1. Bottom Line: Is Night Delivery Making or Losing Money?

Across Weeks 9–16 (28 Sep – 22 Nov 2026; 29,343 delivered night orders across 16 night-enabled stores × 56 nights = 896 store-nights), Night Owl **lost ₹6.32 Lakhs** (**−₹21.52 per order**; **−₹24.36/order** after deducting 22% gross margin on refunded GMV). Over the same period, Day delivery generated **+₹1.40 Crores** (**+₹97.17 per order**).

- **Night revenue / order:** ₹113.71 (22% goods margin after discounts + ₹11.58 avg delivery fee)
- **Night cost / order:** ₹135.23 (₹58.00 rider + ₹7.00 packaging + ₹70.23 allocated fixed store cost)
- **Profitable store-nights:** Only **141 of 896 (15.7%)** — 98 in Bengaluru, 42 in Mumbai, 1 in Hyderabad, and **0 in Gurugram**.

## 2. Three Strongest Pieces of Evidence

1. **Free delivery buys volume, not profit (Randomized A/B Test, n = 42,000 users).**  
   Free delivery (`₹0`) lifted night orders per assigned user by **+14.85%** (0.7467 vs 0.6501; 95% bootstrap CI `[+10.0%, +19.8%]`; *p* = 1.66 × 10⁻¹⁰). **However**, it reduced unit contribution margin before fixed store cost from **+₹61.99/order (control)** to **+₹37.26/order (free delivery)** — destroying **₹12,477 per 1,000 assigned users** in causal incremental margin. Moreover, first-time night trial did **not** move significantly (21.53% vs 21.18%, *p* = 0.377); the subsidy overwhelmingly paid existing night users to order more often at a loss.

2. **Two cities drag 84% of total night losses — driven purely by fixed-cost density.**  
   Per-order net revenue and variable costs are virtually identical across all 4 cities (CM before store cost: ₹47.68–₹49.65/order). The entire profitability gap is **orders per store-night** spreading the fixed ₹2,300/night store cost:
   - **Bengaluru:** 45.0 orders/store-night → **−₹1.77/order** (`−₹17.8K` total); *SBEN01 is already profitable* (`+₹0.25/order`).
   - **Mumbai:** 40.1 orders/store-night → **−₹9.41/order** (`−₹84.4K` total).
   - **Gurugram:** 23.4 orders/store-night → **−₹50.65/order** (`−₹265.4K` total).
   - **Hyderabad:** 22.6 orders/store-night → **−₹52.14/order** (`−₹263.9K` total) — **worst city**.

3. **Scaling actual Control-arm behaviour (₹25 fee) flips Bengaluru positive.**  
   Using observed Control-group order rates and unit margins (`₹61.99/order` before store cost, breakeven = **37.1 orders/store-night** vs 47.2 under mixed pricing) — *without* assuming zero demand elasticity:

| City | Current CM (Mixed Fee) | Projected CM @ ₹25 Fee | Proj. Orders / Store-Night | Decision |
|---|---:|---:|---:|---|
| **Bengaluru** | −₹17,816 | **+₹75,430 (+₹7.90/ord)** | **42.6** | **KEEP** |
| **Mumbai** | −₹84,422 | **−₹6,086 (−₹0.74/ord)** | **36.7** | **KEEP & OPTIMIZE** |
| **Hyderabad** | −₹263,896 | **−₹210,871 (−₹43.85/ord)** | **21.5** | **CONSOLIDATE (4→2) / PAUSE** |
| **Gurugram** | −₹265,380 | **−₹226,502 (−₹47.92/ord)** | **21.1** | **CONSOLIDATE (4→2) / PAUSE** |

> **Hourly profitability note:** Contribution margin per order is uniformly negative across all four active night hours (00:00: −₹21.24, 01:00: −₹21.84, 02:00: −₹21.55, 03:00: −₹21.68) when store cost is spread over orders, though volume drops 76% from hour 00 (12,281) to hour 03 (2,963). Trimming hour 03:00 alone only saves money if fixed store staffing shifts can be cut by 25%.

## 3. Why Night Is Worth Fixing, Not Abandoning

- **Strong retention:** **85.72%** of night customers (7,687 / 8,968) placed **2+ night orders** within 8 weeks — clear product-market fit.
- **No daytime cannibalization:** Experiment day orders per user were flat (+0.95%, *p* = 0.275), and observational daytime trends match day-only users.
- **Modest refund gap:** Night refund rate is **2.72%** of GMV vs **1.81%** for Day — manageable, though worth monitoring alongside the wider 15-min SLA promise (80.31% on-time vs Day's 66.58% on a 10-min promise; night is actually 3.4 min slower).

## 4. Risks & Limitations

- **Mild post-launch demand decay:** Night orders declined by **−1.04 orders/day** (*p* < 0.0001) across Weeks 9–16; projections assume demand stabilizes.
- **Hub consolidation radius risk:** Cutting Gurugram/Hyderabad from 4 → 2 stores doubles theoretical density (~42–43 orders/store-night) *only if* delivery radius stays within the 15-minute SLA and rider cost stays ₹58/order.
- **Fixed cost realism:** Analysis uses supplied `cost_sheet.json` parameters (22% margin, ₹7 packaging, ₹2,300/store-night); excludes marketing overhead, customer acquisition cost, and incremental refund handling costs.

## 5. Immediate Next Steps (Next 30 Days)

1. **Day 1 — End ₹0 free delivery at night;** revert all customers to ₹25 delivery fee (projected +₹3.6L–₹4.0L swing per 8 weeks vs current loss trajectory across all cities even after demand drop, turning Bengaluru profitable).
2. **Week 2 — Retire `NIGHT15` blanket promo** (₹70K margin saved per 8 weeks) or gate discounts behind a minimum basket (e.g., ₹550+ GMV) to raise Night AOV from ₹475 toward Day's ₹575.
3. **Week 2–4 — Run hub-consolidation pilot in Gurugram & Hyderabad** (2 central stores instead of 4; auto-pause if SLA drops below 75% or store-night CM remains negative after 4 weeks).
4. **Week 4 — Test ₹29–₹35 delivery fee or ₹499 free-delivery threshold** in Bengaluru & Mumbai via a fresh randomized experiment measuring **CM per assigned user**, not order count alone.
