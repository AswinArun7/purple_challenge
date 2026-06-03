# POS & Conversion Rate Audit

This report documents the point-of-sale (POS) data correlation audit, outlining the assumptions, confidence scoring, and date alignment rules applied.

## 1. Store Ownership Ambiguity Analysis

The POS dataset contains transactions with `store_id` = `['ST1008']`. However, the CCTV camera feeds are organized in store folders named `STORE_A` and `STORE_B`. 

- **Ambiguity Identified:** The POS store ID `ST1008` does not directly correspond to either `STORE_A` or `STORE_B`.
- **Confidence Rating:** **LOW**
- **Assumptions Tracked:**
  - *Assumption 1:* `ST1008` might belong to `STORE_A`, `STORE_B`, or be a completely different store. Without explicit mapping metadata, ownership is ambiguous.
  - *Assumption 2:* If POS data is correlated directly with sessions from `STORE_A` or `STORE_B`, the confidence is rated **LOW** due to this store ID mismatch.

## 2. Date Alignment Analysis

- **POS Transactions Dates:** ['10-04-2026']
- **CCTV Session Timestamps:** June 2026 (e.g. `2026-06-01`, `2026-06-02`)
- **Overlap Status:** **NO OVERLAP** (POS transactions occurred in April 2026, while CCTV sessions are from June 2026).
- **Correlation Result:** Genuine **0% conversion rate** (0 matched transactions).

> [!IMPORTANT]
> **Constraint Enforcement (Honest Mode):**
> We do NOT artificially inflate conversion metrics. Rather than fabricating or shifting timestamps without validation, we enforce a strict date-matching rule. Because the dates do not overlap, no matches are found, leading to a correct **0% conversion rate** for the actual session timestamps.

## 3. Correlation Statistics (STORE_A & STORE_B)

### STORE_A Correlation Summary
- **POS File Loaded:** True (`pos_transactions.csv`)
- **Total POS Transactions:** 101
- **Correlation Confidence:** LOW
- **Correlation Assumptions:**
  - POS store IDs {'ST1008'} do not match requested store_id 'STORE_A'.
  - No date overlap between POS transactions and session timestamps.
- **Matched Transactions:** 0
- **Conversion Rate:** 0.00%
- **Total Revenue:** ₹34,331.71

### STORE_B Correlation Summary
- **POS File Loaded:** True (`pos_transactions.csv`)
- **Total POS Transactions:** 101
- **Correlation Confidence:** LOW
- **Correlation Assumptions:**
  - POS store IDs {'ST1008'} do not match requested store_id 'STORE_B'.
  - No date overlap between POS transactions and session timestamps.
- **Matched Transactions:** 0
- **Conversion Rate:** 0.00%
- **Total Revenue:** ₹34,331.71

