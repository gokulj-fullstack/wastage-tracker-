# Database Verification Report

- **Engine:** MySQL **8.0.46** (`localhost:3306`, DB: `veg`, charset: `utf8mb4`, storage engine: InnoDB, strict SQL mode).
- **Pre-Migration Backups Created (`backups/`):**
  - `backups\veg_pre_migrate_20261226_155148.sql`
  - `backups\veg_pre_migrate_20261226_160305.sql`
- **Data Preservation:** Zero database resets, flushes, or destructive drops performed against `veg`. All existing customer, supplier, product, batch, and transaction tables remained preserved across schema upgrades. Temporary benchmark schemas (`bench_veg`, `bench_veg_light`) were isolated and dropped cleanly.
- **Migration Status (`python manage.py showmigrations` & `makemigrations --check --dry-run`):**
  - `makemigrations --check --dry-run`: `No changes detected`
  - `accounts`: `[X] 0001_initial` .. `[X] 0005_retail_suite_upgrade`
  - `retail`: `[X] 0001_initial` .. `[X] 0016_customeradvance_document_retail_doc_cust_idx_and_more`
  - `tracking`: `[X] 0001_initial` .. `[X] 0012_item_tracking_item_shop_act_nm_idx`
  - `auth`, `contenttypes`, `token_blacklist`: all `[X]` applied.
- **MySQL Conditional Unique Constraints (`models.W036` Handling):**
  - MySQL 8 ignores Django `condition=...` clauses on `UniqueConstraint`. The application explicitly enforces conditional uniqueness in `transaction.atomic()` blocks under `lock_shop()` (`SELECT ... FOR UPDATE`) for:
    - Open `BusinessDay` per shop (`day_service.ensure_day`)
    - Non-empty product `code` / `barcode` & case-insensitive product names (`tracking/serializers.ItemSerializer`, `suite_views.AutoSkuBarcodeView`)
    - Duplicate purchase invoice numbers per supplier (`services.post_document`)
    - Daily `SalesReport` per device/day (`sales_sync.stage`)
