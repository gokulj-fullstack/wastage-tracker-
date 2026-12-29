# Hardware Integration Test Checklist

External physical hardware cannot be tested in automated cloud/software suites. Complete each physical verification on target shop counters:

- [ ] **58mm & 80mm Thermal Receipt Printers:** Print a sample sale invoice (`retail/printing.py`) and customer Khata statement; verify margins, rupee symbol (`₹`), line wrapping, GSTIN, and receipt footer.
- [ ] **A4 Two-Up Shelf Price Labels:** Print a 5-product A4 PDF batch (verifying 3 A4 pages, center dotted cut lines at 148.5mm, 200×112.5mm proportions across all 5 design templates without printer clipping).
- [ ] **Code 39 Sticker Sheet:** Print barcode stickers from `/suite` and scan with physical USB/Bluetooth barcode scanner into `/retail` Quick Sale Bill & `/suite` Price Checker.
- [ ] **USB/Serial Weighing Scale & Camera OCR:** Capture live scale LED readout on Android/iOS camera and verify weight detection & manual override box.
- [ ] **PC Sync Agent / POS File Relay:** Run `scripts/retail-sync-agent.py` against sample billing folder and verify `Device` heartbeat and `SalesReport` staging/apply.
