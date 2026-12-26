# Data Quality Report: Glamira Dataset (Sample)

> **Sampling Method:** 103,582 / 41,432,473 records (~0.25%, systematic sampling: 1 in every 400 records).

## Summary

| Check | Result | Action Required |
|---|---|---|
| **Date range** | `2020-04-01` to `2020-06-04` (UTC); `0` future records | None |
| **Missing IPs** | `0%` | None |
| **Invalid / Private IPs** | `17 / 81,068` unique IPs (`~0.02%`) | Map to `"unknown"` during IP geolocation enrichment |
| **Duplicate `order_id`** | `0 / 66` orders in sample | Re-validate on the full dataset |
| **Duplicate records** | *(Checked on first 200,000 rows)* — `PENDING` | Run full-table deduplication check |
| **Cart `price` format** | `84` line items: `59` use decimal comma (`,`), `25` use decimal dot (`.`) | Normalize string values to numeric (`FLOAT64` / `NUMERIC`) |
| **Negative prices** | `0` minus signs detected in `84` line items | Re-validate on the full dataset |
| **`currency`** | Mixed symbols (`€`, `£`, `$`, `CHF`, `Kč`, `CLP`, `CAD $`, `MXN $`, `zł`, `Ft`); `5 / 84` blank | Standardize to ISO 4217 codes & apply FX conversion |

## Key Findings

- **Schema Sparsity by Design:** Null rates vary significantly across `collection` values because each event type logs only its own relevant attributes.
- **Inconsistent Product ID Mapping:** `product_detail_recommendation_*` and `product_view_all_recommend_clicked` populate `viewing_product_id` instead of `product_id`.
- **Revenue Source of Truth:** Actual transaction revenue is nested inside `cart_products` (`price`, `currency`, `amount`), not in the top-level event `price` field.
- **Non-Numeric Pricing:** `price` values are stored as raw strings with inconsistent decimal separators rather than numeric types.
- **Anonymous User Traffic:** `user_id_db` is null in approximately `90%` of records across multiple event types.
- **Enrichment Required:** Geolocation (`country`, `city`) and product metadata (`product_name`, `category`) are not present in the raw event logs and must be enriched downstream.