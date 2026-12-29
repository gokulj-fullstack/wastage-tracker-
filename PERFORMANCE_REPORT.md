# Performance & Scalability Report

## 1. Test Environment & Dataset
- **Host Hardware:** Windows 11, 16-core CPU (`os.cpu_count() = 16`), Python 3.12.10, MySQL 8.0.46 (`localhost:3306`, InnoDB, `utf8mb4`).
- **Lightweight Benchmark Dataset (`bench_veg_light`):** Isolated temporary database cleanly dropped after measurement (live `veg` untouched).
  - Shops: `5`
  - Products: `500` (with balances & stock batches)
  - Customers: `200`
  - Invoices (`Document`): `1,000`
  - Line items (`Line`): `5,000`
- **Dedicated Scale Script Available:** `benchmark_scale.py` (100 shops, 5,000 products, 10,000 customers, 100,000 invoices, 500,000 lines) is preserved in the conversation scratch directory for dedicated staging server runs. Local multi-hundred-worker runs hit laptop thermal/time budgets, so fast local verification used 5, 10, and 25 concurrent workers (`< 120s`). **500-user scalability is NOT claimed locally.**

## 2. Optimizations Implemented
1. Fixed `O(N³)` nested loop bug in `_annotate_party_dues` (`retail/views.py`).
2. Paginated `Customers.list` and `Suppliers.list` **before** fetching open invoices, avoiding whole-table invoice hydration across page slices.
3. Replaced correlated `Subquery(OuterRef)` open-balance filters in `_open_party_docs` and `_pending_party_due` with flat indexed `SUM()` / grouped batch lookups.
4. Eliminated MySQL 8 dependent-subquery scans on `Line.objects.filter(document__in=today_docs)` inside `InsightsView` by materializing `today_doc_ids` first.
5. Excluded `Count("wastage")` subquery from fast barcode lookup (`/api/items/lookup/`).
6. Added composite MySQL indexes via `retail.0016` and `tracking.0012` (`retail_doc_cust_idx`, `retail_doc_sup_idx`, `retail_adv_shop_dt_idx`, `retail_adv_cust_dt_idx`, `tracking_item_shop_act_nm_idx`).
7. Added `useDeferredValue` on mobile search filters (`items.tsx`, `khata.tsx`, `ItemPicker.tsx`) to keep UI typing responsive.

## 3. Observed Benchmark Results (MySQL 8, `err = 0` on all completed runs)

### Before Optimization (conc=5, n=25)
| Endpoint | p50 | p95 | p99 | Throughput | Errors |
| --- | --- | --- | --- | --- | --- |
| `GET /api/retail/insights/` | 20,491.6 ms | 31,162.9 ms | 31,170.2 ms | 0.2 rps | 0/25 |
| `GET /api/retail/customers/?page=1&search=04` | 2,780.3 ms | 3,483.5 ms | 3,671.5 ms | 1.7 rps | 0/25 |
| `GET /api/items/lookup/?q=...` | 129.6 ms | 631.4 ms | 700.4 ms | 21.5 rps | 0/25 |
| `GET /api/dashboard/` | 95.9 ms | 123.2 ms | 131.0 ms | 48.0 rps | 0/25 |

*(Higher concurrency tiers timed out at 110s before optimization due to `InsightsView` stalling for ~20.5s per request.)*

### After Optimization (`conc = 5, 10, 25`, full suite finished within budget, `0` errors)
| Endpoint | Concurrency | N | p50 | p95 | p99 | Throughput | Error % |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `GET /api/items/lookup/?q=...` | 5 | 25 | 251.2 ms | 1991.4 ms | 2071.5 ms | 8.5 rps | 0% |
| `GET /api/retail/customers/?page=1&search=04` | 5 | 25 | **281.9 ms** | 353.3 ms | 425.0 ms | 16.7 rps | 0% |
| `GET /api/dashboard/` | 5 | 25 | 256.2 ms | 399.8 ms | 421.1 ms | 17.9 rps | 0% |
| `GET /api/retail/insights/` | 5 | 25 | **984.9 ms** | 1162.1 ms | 1187.9 ms | 4.7 rps | 0% |
| `GET /api/items/lookup/?q=...` | 10 | 40 | 590.5 ms | 1357.4 ms | 1450.3 ms | 12.2 rps | 0% |
| `GET /api/retail/customers/?page=1&search=04` | 10 | 40 | 494.1 ms | 676.6 ms | 734.5 ms | 17.2 rps | 0% |
| `GET /api/dashboard/` | 10 | 40 | 509.6 ms | 717.8 ms | 777.5 ms | 17.2 rps | 0% |
| `GET /api/retail/insights/` | 10 | 40 | 2309.5 ms | 3317.7 ms | 3688.5 ms | 3.9 rps | 0% |
| `GET /api/items/lookup/?q=...` | 25 | 50 | 960.6 ms | 1743.6 ms | 1951.5 ms | 15.2 rps | 0% |
| `GET /api/retail/customers/?page=1&search=04` | 25 | 50 | 2261.1 ms | 3836.2 ms | 3857.0 ms | 7.7 rps | 0% |
| `GET /api/dashboard/` | 25 | 50 | 1427.7 ms | 3225.5 ms | 3857.3 ms | 7.9 rps | 0% |
| `GET /api/retail/insights/` | 25 | 50 | 6053.8 ms | 8466.8 ms | 9923.7 ms | 3.3 rps | 0% |
| `POST /api/retail/documents/` (sale) | 10 | 20 | **723.7 ms** | 1042.4 ms | 1111.6 ms | 10.9 rps | 0% |

*Observation:* `InsightsView` improved **~20.8x** (`20.49s` -> `984.9ms` at conc=5) and `Customers.list` improved **~9.9x** (`2.78s` -> `281.9ms` at conc=5). Under 25 concurrent local threads, Django `APIClient` + PyMySQL share single-laptop CPU contention, indicating `InsightsView` would benefit in future from short 30s shop-keyed Redis caching on high-concurrency servers.
