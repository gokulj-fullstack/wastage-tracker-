from html import escape
from decimal import Decimal
# Standard Code 39 narrow/wide patterns, including framing star.
ALPHABET="0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ-. $/+%*"
PATTERNS=["nnnwwnwnn","wnnwnnnnw","nnwwnnnnw","wnwwnnnnn","nnnwwnnnw","wnnwwnnnn","nnwwwnnnn","nnnwnnwnw","wnnwnnwnn","nnwwnnwnn","wnnnnwnnw","nnwnnwnnw","wnwnnwnnn","nnnnwwnnw","wnnnwwnnn","nnwnwwnnn","nnnnnwwnw","wnnnnwwnn","nnwnnwwnn","nnnnwwwnn","wnnnnnnww","nnwnnnnww","wnwnnnnwn","nnnnwnnww","wnnnwnnwn","nnwnwnnwn","nnnnnnwww","wnnnnnwwn","nnwnnnwwn","nnnnwnwwn","wwnnnnnnw","nwwnnnnnw","wwwnnnnnn","nwnnwnnnw","wwnnwnnnn","nwwnwnnnn","nwnnnnwnw","wwnnnnwnn","nwwnnnwnn","nwnwnwnnn","nwnwnnnwn","nwnnnwnwn","nnnwnwnwn","nwnnwnwnn"]
def page(content,width):
    width="58" if width=="58" else "80"
    return f'<!doctype html><html><head><meta charset="utf-8"><style>@page{{size:{width}mm auto;margin:3mm}}body{{font:12px monospace;color:#000;width:100%;max-width:{int(width)-6}mm;margin:auto}}table{{width:100%;border-collapse:collapse}}td,th{{padding:3px 0;text-align:left;vertical-align:top}}h2,p{{overflow-wrap:anywhere}}svg{{max-width:100%;height:45px}}</style></head><body>{content}</body></html>'
def invoice_html(doc,shop,width):
    rows="".join(f"<tr><td>{escape(l.name)}</td><td>{l.quantity} {escape(l.unit)}</td><td>{l.price}</td><td>{l.total}</td></tr>" for l in doc.lines.all())
    title=("VOIDED " if doc.voided else "") + ("Machine sales summary" if doc.source=="machine" else doc.kind.replace("_"," ").title())
    cust = f"<p>Customer: {escape(doc.customer.name)}</p>" if getattr(doc, "customer_id", None) and doc.customer else ""
    sup = f"<p>Supplier: {escape(doc.supplier.name)}</p>" if getattr(doc, "supplier_id", None) and doc.supplier else ""
    paid = sum((p.amount for p in doc.payments.all()), Decimal("0"))
    ret = sum((r.total for r in doc.returns.all() if not r.voided), Decimal("0"))
    due = max(Decimal("0.00"), (doc.total or Decimal("0")) - paid - ret).quantize(Decimal("0.01"))
    pay_methods = ", ".join(dict.fromkeys((p.method or "cash").upper() for p in doc.payments.all()))
    shop_obj = getattr(doc, "shop", None)
    gst_line = f"<p>GSTIN: {escape(shop_obj.gst_number)}</p>" if shop_obj and getattr(shop_obj, "gst_number", "") else ""
    footer_note = escape(shop_obj.receipt_footer) if shop_obj and getattr(shop_obj, "receipt_footer", "") else "Retail record — not a GST tax invoice."
    adj = ""
    if getattr(doc, "discount_amount", Decimal("0")) > 0:
        adj += f"<p>Subtotal: ₹{doc.subtotal} · Discount: -₹{doc.discount_amount}</p>"
    if getattr(doc, "points_redeemed", 0) > 0:
        adj += f"<p>Loyalty Redeemed: {doc.points_redeemed} pts (-₹{doc.points_redeemed})</p>"
    if getattr(doc, "extra_charge", Decimal("0")) > 0:
        adj += f"<p>Extra Charge: +₹{doc.extra_charge}</p>"
    if getattr(doc, "round_off", Decimal("0")) != 0:
        adj += f"<p>Round-off: ₹{doc.round_off}</p>"
    if getattr(doc, "notes", ""):
        adj += f"<p>Note: {escape(doc.notes)}</p>"
    extra = ""
    if doc.kind in ("sale", "purchase"):
        extra += f"<p>Paid: ₹{paid.quantize(Decimal('0.01'))}{f' ({escape(pay_methods)})' if pay_methods else ''}</p>"
        if ret > 0:
            extra += f"<p>Returned: ₹{ret.quantize(Decimal('0.01'))}</p>"
        if due > 0:
            extra += f"<p><strong>Balance Due: ₹{due}</strong></p>"
        if getattr(doc, "points_earned", 0) > 0:
            extra += f"<p>Points Earned: +{doc.points_earned}</p>"
    return page(f"<h2>{escape(shop)}</h2>{gst_line}<p>{escape(title)} · {escape(doc.number or str(doc.pk)[:8])}</p>{cust}{sup}<p>{escape(str(doc.day.date if doc.day_id else doc.created_at.date()))}</p><table><tr><th>Product</th><th>Qty</th><th>Rate</th><th>₹</th></tr>{rows}</table><hr>{adj}<h3>Total ₹{doc.total}</h3>{extra}<p>{footer_note}</p>",width)


def cycle_count_sheet_html(shop_name, rows):
    trs = "".join(
        f"<tr><td>{escape(r['name'])}</td><td>{escape(r['category'])}</td><td>{escape(str(r['expected']))} {escape(r['unit'])}</td><td></td><td></td></tr>"
        for r in rows
    ) or "<tr><td colspan='5'>No items in shop</td></tr>"
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
@page{{size:A4 portrait;margin:10mm}}body{{font-family:system-ui,sans-serif;font-size:12px;margin:0}}
h1{{margin:0 0 6px;font-size:18px;color:#14532D}}table{{width:100%;border-collapse:collapse;margin-top:8px}}
th,td{{border:1px solid #CBD5E1;padding:6px;text-align:left}}th{{background:#F1F5F9}}
</style></head><body><h1>{escape(shop_name)} — Shelf Cycle Count Sheet</h1>
<table><tr><th>Product</th><th>Category</th><th>System Stock</th><th style="width:90px">Actual Count</th><th style="width:140px">Notes</th></tr>{trs}</table></body></html>"""


def barcode_stickers_html(shop_name, entries):
    stickers = []
    for item, copies in entries:
        val = (item.barcode or item.code or str(item.pk)).upper()
        if any(c not in ALPHABET[:-1] for c in val) or len(val) > 30:
            val = str(item.pk)
        x = 10; bars = []
        for ch in "*" + val + "*":
            for i, w in enumerate(PATTERNS[ALPHABET.index(ch)]):
                bw = 2 if w == "w" else 1
                if i % 2 == 0: bars.append(f'<rect x="{x}" y="0" width="{bw}" height="28"/>')
                x += bw
            x += 1
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {x+10} 28" width="100%" height="28">{"".join(bars)}</svg>'
        cell = f"<div class='stk'><div class='sh'>{escape(shop_name[:22])}</div><div class='nm'>{escape(item.name_en[:24])}</div><div class='pr'>₹{item.selling_price} / {escape(item.unit)}</div>{svg}<div class='cd'>{escape(val)}</div></div>"
        for _ in range(copies):
            stickers.append(cell)
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
@page{{size:A4 portrait;margin:8mm}}*{{box-sizing:border-box}}body{{margin:0;font-family:system-ui,sans-serif}}
.grid{{display:flex;flex-wrap:wrap;gap:4mm}}.stk{{width:45mm;border:0.4mm dashed #64748B;padding:2.5mm;border-radius:2mm;break-inside:avoid;text-align:center}}
.sh{{font-size:7pt;color:#475569;font-weight:700}}.nm{{font-size:9pt;font-weight:800;margin:1mm 0}}.pr{{font-size:11pt;font-weight:900;color:#14532D;margin-bottom:1mm}}.cd{{font-size:7pt;letter-spacing:1px}}
</style></head><body><div class="grid">{''.join(stickers) or '<p>No items selected</p>'}</div></body></html>"""

def _party_statement_html(shop, heading, party, bills, balance_due, total_label, width="80"):
    rows = "".join(
        f"<tr><td>{escape(str(b['date']))}</td><td>₹{b['total']}</td><td>₹{b['paid']}</td><td>₹{b['balance_due']}</td></tr>"
        for b in bills
    )
    phone = f"<p>Phone: {escape(party.phone)}</p>" if party.phone else ""
    return page(
        f"<h2>{escape(shop)}</h2><h3>{escape(heading)}</h3>"
        f"<p><strong>{escape(party.name)}</strong></p>{phone}"
        f"<table><tr><th>Date</th><th>Bill</th><th>Paid</th><th>Due</th></tr>{rows}</table>"
        f"<hr><h3>{escape(total_label)}: ₹{balance_due}</h3>",
        width,
    )


def customer_statement_html(shop, customer, bills, balance_due, width="80"):
    return _party_statement_html(shop, "Customer Khata Statement", customer, bills, balance_due, "Total Balance Due", width)


def supplier_statement_html(shop, supplier, bills, balance_due, width="80"):
    return _party_statement_html(shop, "Supplier Payables Statement", supplier, bills, balance_due, "Total Payable Due", width)


def quotation_html(quote, shop, width="80"):
    rows="".join(f"<tr><td>{escape(l.name)}</td><td>{l.quantity} {escape(l.unit)}</td><td>{l.price}</td><td>{l.total}</td></tr>" for l in quote.lines.all())
    who = quote.customer.name if getattr(quote, "customer_id", None) and quote.customer else (quote.customer_name or "Walk-in Customer")
    valid = f"<p>Valid until: {escape(str(quote.valid_until))}</p>" if quote.valid_until else ""
    notes = f"<p>Note: {escape(quote.notes)}</p>" if quote.notes else ""
    return page(
        f"<h2>{escape(shop)}</h2><h3>ESTIMATE / QUOTATION</h3>"
        f"<p>Quote #{escape(str(quote.pk)[:8])} · {escape(str(quote.created_at.date()))}</p>"
        f"<p>Customer: <strong>{escape(who)}</strong></p>{valid}{notes}"
        f"<table><tr><th>Product</th><th>Qty</th><th>Rate</th><th>₹</th></tr>{rows}</table>"
        f"<hr><h3>Estimated Total ₹{quote.total}</h3>"
        f"<p>Estimate only (stock not deducted, not a bill).</p>",
        width,
    )


def rate_board_html(shop_name, date_str, items):
    sections = {}
    for it in items:
        cat = (it.get_category_display() if hasattr(it, "get_category_display") else it.category) or "Products"
        sections.setdefault(str(cat), []).append(it)
    blocks = []
    for cat, rows in sections.items():
        trs = []
        for it in rows:
            reg = it.regular_price if (it.regular_price and it.regular_price > it.selling_price) else None
            reg_html = f" <span class='old'>₹{reg}</span>" if reg else ""
            ta = f"<div class='ta'>{escape(it.name_ta)}</div>" if it.name_ta else ""
            trs.append(
                f"<tr><td><strong>{escape(it.name_en)}</strong>{ta}</td>"
                f"<td class='unit'>{escape(it.unit)}</td>"
                f"<td class='price'>{reg_html} <strong>₹{it.selling_price}</strong></td></tr>"
            )
        blocks.append(
            f"<div class='cat-box'><div class='cat-hdr'>{escape(cat)}</div>"
            f"<table>{''.join(trs)}</table></div>"
        )
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
@page{{size:A4 portrait;margin:10mm}}
*{{box-sizing:border-box}}
body{{margin:0;font-family:system-ui,-apple-system,Segoe UI,sans-serif;color:#111827;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
.hdr{{background:#14532D;color:#FFFFFF;padding:12px 16px;border-radius:10px;display:flex;justify-content:space-between;align-items:center;margin-bottom:12px}}
.hdr h1{{margin:0;font-size:22px;font-weight:900}}
.hdr .dt{{font-size:14px;font-weight:700;opacity:.92}}
.cols{{column-count:2;column-gap:12px}}
.cat-box{{break-inside:avoid;border:1.5px solid #BBF7D0;border-radius:8px;margin-bottom:10px;overflow:hidden;background:#FFFFFF}}
.cat-hdr{{background:#DCFCE7;color:#14532D;padding:6px 10px;font-weight:800;font-size:13px;text-transform:uppercase;letter-spacing:.4px}}
table{{width:100%;border-collapse:collapse}}
td{{padding:5px 8px;border-bottom:1px solid #F3F4F6;font-size:12px;vertical-align:middle}}
.ta{{font-size:10.5px;color:#4B5563}}
.unit{{color:#4B5563;font-size:11px;white-space:nowrap;width:48px}}
.price{{text-align:right;white-space:nowrap;font-size:14px;color:#14532D}}
.old{{text-decoration:line-through;color:#9CA3AF;font-size:11px;font-weight:500}}
</style></head><body>
<div class="hdr"><div><h1>{escape(shop_name)} — Today&apos;s Rate Board</h1></div><div class="dt">{escape(str(date_str))}</div></div>
<div class="cols">{''.join(blocks) or '<p>No priced products yet.</p>'}</div>
</body></html>"""


def business_statement_html(shop_name, date_from, date_to, data):
    pnl = data["pnl"]
    pay = data["payments"]
    tax_rows = "".join(
        f"<tr><td>{escape(str(r['tax_rate']))}%</td><td class='num'>₹{r['sales_total']}</td><td class='num'>₹{r['estimated_tax']}</td></tr>"
        for r in data["tax_summary"]
    ) or "<tr><td colspan='3'>No taxed sales in this period</td></tr>"
    prod_rows = "".join(
        f"<tr><td>{escape(r['name'])}</td><td class='num'>{r['quantity']} {escape(r['unit'])}</td><td class='num'>₹{r['revenue']}</td><td class='num'>₹{r['cogs']}</td><td class='num'><strong>₹{r['gross_profit']}</strong></td></tr>"
        for r in data["top_products"]
    ) or "<tr><td colspan='5'>No item sales in this period</td></tr>"
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
@page{{size:A4 portrait;margin:12mm}}
*{{box-sizing:border-box}}
body{{font-family:system-ui,-apple-system,Segoe UI,sans-serif;color:#111827;margin:0;font-size:12px;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
.hdr{{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:2px solid #14532D;padding-bottom:8px;margin-bottom:14px}}
h1{{margin:0;font-size:20px;color:#14532D}}
.meta{{text-align:right;color:#4B5563;font-size:11px}}
.grid{{display:flex;gap:12px;margin-bottom:14px}}
.box{{flex:1;border:1px solid #D1D5DB;border-radius:8px;padding:10px}}
.box h2{{margin:0 0 8px;font-size:13px;color:#14532D;text-transform:uppercase;letter-spacing:.4px}}
table{{width:100%;border-collapse:collapse}}
th,td{{padding:5px 4px;border-bottom:1px solid #E5E7EB;text-align:left}}
th{{font-size:11px;color:#4B5563;background:#F9FAFB}}
.num{{text-align:right;font-variant-numeric:tabular-nums}}
.net{{background:#ECFDF5;font-weight:800;font-size:13px;color:#065F46}}
.foot{{margin-top:14px;font-size:10px;color:#6B7280}}
</style></head><body>
<div class="hdr">
  <div><h1>{escape(shop_name)}</h1><div>Business Profit, Cash &amp; Tax Statement</div></div>
  <div class="meta">Period: <strong>{escape(str(date_from))} → {escape(str(date_to))}</strong></div>
</div>
<div class="grid">
  <div class="box">
    <h2>Profit &amp; Loss Summary</h2>
    <table>
      <tr><td>Gross Sales</td><td class="num">₹{pnl['gross_sales']}</td></tr>
      <tr><td>Less: Sale Returns</td><td class="num">₹{pnl['sale_returns']}</td></tr>
      <tr><td><strong>Net Sales</strong></td><td class="num"><strong>₹{pnl['net_sales']}</strong></td></tr>
      <tr><td>Less: Buy Cost (COGS)</td><td class="num">₹{pnl['total_cost']}</td></tr>
      <tr><td><strong>Gross Profit</strong></td><td class="num"><strong>₹{pnl['gross_profit']}</strong></td></tr>
      <tr><td>Less: Shop Expenses</td><td class="num">₹{pnl['expenses']}</td></tr>
      <tr><td>Less: Recorded Wastage</td><td class="num">₹{pnl['wastage']}</td></tr>
      <tr class="net"><td>Net Profit</td><td class="num">₹{pnl['net_profit']}</td></tr>
      <tr><td>Stock Purchases</td><td class="num">₹{pnl['purchases']}</td></tr>
      <tr><td>Current Stock Value</td><td class="num">₹{pnl['stock_value']}</td></tr>
    </table>
  </div>
  <div class="box">
    <h2>Cash, UPI &amp; Balances</h2>
    <table>
      <tr><td>Sales Cash Collected</td><td class="num">₹{pay['sale_cash']}</td></tr>
      <tr><td>Sales UPI / Digital</td><td class="num">₹{pay['sale_upi']}</td></tr>
      <tr><td>Sales Card / Bank / Other</td><td class="num">₹{pay['sale_card_bank']}</td></tr>
      <tr><td>Uncollected Credit Sales</td><td class="num">₹{pay['sale_credit_uncollected']}</td></tr>
      <tr><td>Purchases Paid (Cash)</td><td class="num">₹{pay['purchase_cash']}</td></tr>
      <tr><td>Purchases Paid (UPI / Bank)</td><td class="num">₹{pay['purchase_digital']}</td></tr>
      <tr><td>Shop Expenses (Cash)</td><td class="num">₹{pay['expense_cash']}</td></tr>
      <tr><td>Shop Expenses (UPI / Bank)</td><td class="num">₹{pay['expense_digital']}</td></tr>
      <tr><td><strong>Customer Khata Receivable</strong></td><td class="num"><strong>₹{data['receivables_due']}</strong></td></tr>
      <tr><td><strong>Supplier Payables Open</strong></td><td class="num"><strong>₹{data['payables_due']}</strong></td></tr>
    </table>
  </div>
</div>
<div class="box" style="margin-bottom:14px">
  <h2>Informational Tax-Rate Summary (By Product Tax %)</h2>
  <table><tr><th>Tax Rate</th><th class="num">Sales Total</th><th class="num">Est. Tax Inclusive</th></tr>{tax_rows}</table>
</div>
<div class="box">
  <h2>Top Product Profitability</h2>
  <table><tr><th>Product</th><th class="num">Qty Sold</th><th class="num">Sales</th><th class="num">COGS</th><th class="num">Gross Profit</th></tr>{prod_rows}</table>
</div>
<div class="foot">Internal management statement generated from real store entries. Non-tax-filing document — review tax-slab values with your accountant / CA before filing GST returns.</div>
</body></html>"""
def label_html(item):
    from rest_framework.exceptions import ValidationError
    value=item.barcode or item.code or str(item.pk)
    if any(c not in ALPHABET[:-1] for c in value) or len(value)>30:
        raise ValidationError("Code 39 labels require 1–30 uppercase ASCII digits/letters or supported punctuation.")
    x=10; bars=[]
    for character in "*"+value+"*":
        for i,w in enumerate(PATTERNS[ALPHABET.index(character)]):
            width=3 if w=="w" else 1
            if i%2==0: bars.append(f'<rect x="{x}" y="0" width="{width}" height="40"/>')
            x+=width
        x+=1
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {x+10} 40" width="{x+10}" height="40">{"".join(bars)}</svg>'
    return page(f"<h3>{escape(item.name_en)}</h3><h2>₹{item.selling_price} / {escape(item.unit)}</h2>{svg}<p>{escape(value)}</p>","58")

def _offer_card(item, regular_price, discount_price, title="SPECIAL OFFER"):
    reg = Decimal(regular_price).quantize(Decimal("0.01"))
    disc = Decimal(discount_price).quantize(Decimal("0.01"))
    save = max(Decimal("0.00"), reg - disc).quantize(Decimal("0.01"))
    ta = f'<div class="ta">{escape(item.name_ta)}</div>' if item.name_ta else ""
    return f'''<div class="poster">
<div class="confetti" aria-hidden="true">
<span class="star s1">✦</span><span class="star s2">✦</span><span class="tri t1"></span><span class="tri t2"></span>
<span class="bow">🎀</span>
</div>
<div class="offer-title">{escape(title or "SPECIAL OFFER")}</div>
<div class="card">
  <div class="lbl">PRODUCT NAME</div>
  <div class="pname">{escape(item.name_en)}</div>
  {ta}
  <div class="line"></div>
  <div class="lbl">REGULAR PRICE</div>
  <div class="price-row"><span class="rs">₹</span><span class="reg">{reg}</span><span class="unit">/ {escape(item.unit)}</span></div>
  <div class="line"></div>
  <div class="disc-box">
    <div class="lbl">DISCOUNT PRICE</div>
    <div class="price-row"><span class="rs big">₹</span><span class="disc">{disc}</span><span class="unit">/ {escape(item.unit)}</span></div>
  </div>
  <div class="save-row">YOU SAVE <span class="rs">₹</span><span class="save">{save}</span> <span class="heart">♥</span><span class="spark">✦</span></div>
</div>
</div>'''

def offer_label_html(item, regular_price=None, discount_price=None, title="SPECIAL OFFER"):
    reg = regular_price if regular_price is not None else item.selling_price
    disc = discount_price if discount_price is not None else item.selling_price
    return batch_labels_html([("offer", item, reg, disc, title)])

def _produce_svg(category, name_en="", icon_key=""):
    n = f" {(name_en or '').lower()} {(icon_key or '').lower()} "
    if any(k in n for k in ("tomato", "ketchup")):
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><circle cx="48" cy="54" r="28" fill="#E53935"/><path d="M48 24c-6-6-14-3-16 3 6 0 11 2 16 6 5-4 10-6 16-6-2-6-10-9-16-3z" fill="#2E7D32"/><ellipse cx="37" cy="44" rx="5" ry="9" fill="#FF8A80" opacity=".45"/></svg>'
    if any(k in n for k in ("onion", "shallot")):
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><path d="M48 16c-3 8-22 18-22 40 0 16 10 26 22 26s22-10 22-26c0-22-19-32-22-40z" fill="#A83279"/><path d="M48 22c-10 10-12 24-12 36 0 11 5 20 12 22M48 22c10 10 12 24 12 36 0 11-5 20-12 22" stroke="#D96BB0" stroke-width="2.5" fill="none"/></svg>'
    if any(k in n for k in ("carrot",)):
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><path d="M36 28c14-4 28 8 24 22L36 80c-4 4-10-2-6-6l6-46z" fill="#F97316"/><path d="M44 26c-4-10 2-16 6-16 2 6 0 11-4 16M52 28c4-9 12-12 16-8-4 6-10 8-16 8" stroke="#2E7D32" stroke-width="4" stroke-linecap="round" fill="none"/></svg>'
    if any(k in n for k in ("potato", "yam", "taro", "tapioca")):
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><ellipse cx="48" cy="52" rx="30" ry="22" transform="rotate(-14 48 52)" fill="#C69C6D" stroke="#8D6E48" stroke-width="3"/><circle cx="36" cy="46" r="2.5" fill="#7B5E3A"/><circle cx="54" cy="58" r="2.5" fill="#7B5E3A"/><circle cx="62" cy="44" r="2" fill="#7B5E3A"/></svg>'
    if any(k in n for k in ("beetroot", "turnip", "radish")):
        fill = "#F5F5F0" if "radish" in n else "#8E1448"
        return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><path d="M48 34c-16 0-24 12-22 24 2 14 14 22 22 28 8-6 20-14 22-28 2-12-6-24-22-24z" fill="{fill}" stroke="#5D1030" stroke-width="2.5"/><path d="M48 34c-6-12-14-16-18-10M48 34V16M48 34c6-12 14-16 18-10" stroke="#2E7D32" stroke-width="4.5" stroke-linecap="round" fill="none"/></svg>'
    if any(k in n for k in ("brinjal", "eggplant")):
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><path d="M56 24c12 10 18 32 8 48-8 12-26 12-34 0-6-10 4-32 26-48z" fill="#6A1B9A"/><path d="M48 26c4-6 12-8 16-2-4 5-10 6-16 2z" fill="#2E7D32"/></svg>'
    if any(k in n for k in ("chilli", "pepper", "capsicum")):
        fill = "#E53935" if "red" in n or "masala" in n else "#FBC02D" if "yellow" in n else "#2E7D32"
        return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><path d="M58 24c12 6 12 28-4 44-10 10-22 14-28 10 10-8 16-22 18-38 2-10 8-18 14-16z" fill="{fill}"/><path d="M56 24c2-6 8-10 12-8" stroke="#1B5E20" stroke-width="4" stroke-linecap="round" fill="none"/></svg>'
    if any(k in n for k in ("garlic", "ginger", "turmeric")):
        fill = "#E08E26" if "turmeric" in n else "#D2A679" if "ginger" in n else "#F5F2EB"
        return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><circle cx="48" cy="56" r="24" fill="{fill}" stroke="#A68B6B" stroke-width="2.5"/><path d="M48 22v14M38 36c-4 10-4 28 2 40M58 36c4 10 4 28-2 40" stroke="#8C7355" stroke-width="2.5" fill="none" stroke-linecap="round"/></svg>'
    if any(k in n for k in ("cucumber", "gourd", "okra", "drumstick", "beans", "peas", "pumpkin")):
        if "pumpkin" in n:
            return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><ellipse cx="48" cy="54" rx="30" ry="24" fill="#EF6C00"/><ellipse cx="48" cy="54" rx="16" ry="24" fill="#FB8C00"/><path d="M48 30c0-8 6-12 10-12" stroke="#2E7D32" stroke-width="5" stroke-linecap="round" fill="none"/></svg>'
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><path d="M24 68c12-18 32-38 48-44 6-2 10 4 6 10-12 18-32 36-46 42-6 2-10-4-8-8z" fill="#43A047" stroke="#1B5E20" stroke-width="2.5"/><circle cx="44" cy="54" r="3" fill="#C8E6C9"/><circle cx="56" cy="42" r="3" fill="#C8E6C9"/></svg>'
    if any(k in n for k in ("corn",)):
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><ellipse cx="48" cy="46" rx="15" ry="28" fill="#FDD835" stroke="#F57F17" stroke-width="2.5"/><path d="M30 48c0 18 10 30 18 34-6-10-8-22-8-34zM66 48c0 18-10 30-18 34 6-10 8-22 8-34z" fill="#43A047"/></svg>'
    if any(k in n for k in ("banana",)):
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><path d="M22 62c18 12 46 2 52-28 2-6-4-10-8-4-6 18-24 28-40 22-6-2-8 6-4 10z" fill="#FDD835" stroke="#C09000" stroke-width="2.5"/><rect x="64" y="22" width="8" height="8" rx="2" fill="#6D4C41"/></svg>'
    if any(k in n for k in ("orange", "sweet lime", "lemon", "lime")):
        fill = "#FDD835" if ("lemon" in n or "lime" in n and "sweet" not in n) else "#FB8C00"
        return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><circle cx="48" cy="52" r="27" fill="{fill}"/><path d="M48 25c2-8 10-12 16-10-2 6-8 10-16 10z" fill="#2E7D32"/><circle cx="38" cy="42" r="4" fill="#FFF8E1" opacity=".45"/></svg>'
    if any(k in n for k in ("mango", "papaya")):
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><path d="M48 22c18 0 26 16 20 36-5 16-18 22-28 18-12-4-16-20-12-34 3-12 10-20 20-20z" fill="#FFA726"/><path d="M48 22c0-7 8-12 14-10-2 6-8 10-14 10z" fill="#2E7D32"/></svg>'
    if any(k in n for k in ("watermelon", "muskmelon")):
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><path d="M18 46a30 30 0 0 0 60 0z" fill="#2E7D32"/><path d="M23 46a25 25 0 0 0 50 0z" fill="#EF5350"/><circle cx="40" cy="54" r="2.5" fill="#212121"/><circle cx="52" cy="58" r="2.5" fill="#212121"/><circle cx="58" cy="52" r="2.5" fill="#212121"/></svg>'
    if any(k in n for k in ("grapes", "raisin", "jamun", "blueberry")):
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><circle cx="38" cy="40" r="10" fill="#7B1FA2"/><circle cx="58" cy="40" r="10" fill="#8E24AA"/><circle cx="48" cy="54" r="10" fill="#6A1B9A"/><circle cx="36" cy="56" r="9" fill="#7B1FA2"/><circle cx="60" cy="56" r="9" fill="#7B1FA2"/><circle cx="48" cy="70" r="9" fill="#6A1B9A"/><path d="M48 28V16" stroke="#2E7D32" stroke-width="4" stroke-linecap="round"/></svg>'
    if any(k in n for k in ("coconut",)):
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><circle cx="48" cy="52" r="26" fill="#6D4C41"/><circle cx="54" cy="56" r="18" fill="#FFF8E1"/><circle cx="54" cy="56" r="12" fill="#E0F7FA"/></svg>'
    if any(k in n for k in ("pomegranate",)):
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><path d="M40 24l8-8 8 8" fill="#C62828"/><circle cx="48" cy="54" r="26" fill="#C62828"/><circle cx="54" cy="58" r="11" fill="#FCE4EC"/><circle cx="51" cy="55" r="2.5" fill="#B71C1C"/><circle cx="57" cy="60" r="2.5" fill="#B71C1C"/></svg>'
    if any(k in n for k in ("pineapple",)):
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><path d="M48 14l-10 18h20z" fill="#2E7D32"/><ellipse cx="48" cy="56" rx="22" ry="26" fill="#FBC02D" stroke="#E65100" stroke-width="2.5"/></svg>'
    if any(k in n for k in ("egg",)):
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><path d="M48 18c-16 0-24 22-24 40 0 14 10 22 24 22s24-8 24-22c0-18-8-40-24-40z" fill="#FFF3E0" stroke="#D7CCC8" stroke-width="3"/></svg>'
    if any(k in n for k in ("milk", "curd", "lassi", "buttermilk", "paneer", "cheese", "butter")):
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><rect x="28" y="24" width="40" height="54" rx="8" fill="#E3F2FD" stroke="#1565C0" stroke-width="3.5"/><path d="M28 40h40" stroke="#1565C0" stroke-width="3"/><circle cx="48" cy="58" r="10" fill="#FFFFFF" stroke="#64B5F6" stroke-width="2.5"/></svg>'
    if any(k in n for k in ("rice", "dal", "atta", "flour", "millet", "rava", "maida", "besan", "sack", "bag")) or category == "grain":
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><rect x="22" y="24" width="52" height="56" rx="14" fill="#F5E6C4" stroke="#8D6E48" stroke-width="3.5"/><path d="M36 24c0-8 24-8 24 0" fill="#E6CC99" stroke="#8D6E48" stroke-width="3"/><circle cx="48" cy="54" r="11" fill="#FFFDF5" stroke="#D4A017" stroke-width="2.5"/></svg>'
    if any(k in n for k in ("oil", "ghee", "honey")):
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><rect x="38" y="16" width="20" height="10" rx="3" fill="#E65100"/><rect x="28" y="26" width="40" height="54" rx="12" fill="#FFD54F" stroke="#F57F17" stroke-width="3"/><ellipse cx="48" cy="54" rx="10" ry="14" fill="#FFB300"/></svg>'
    if any(k in n for k in ("chicken", "mutton", "goat", "meat", "duck", "quail")):
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><path d="M26 56c0-18 16-30 34-26 10 2 16 12 12 22-4 12-18 22-34 22-8 0-12-8-12-18z" fill="#D84315"/><rect x="14" y="60" width="16" height="8" rx="4" transform="rotate(-28 14 60)" fill="#FFF8E1"/></svg>'
    if any(k in n for k in ("fish", "pomfret", "prawn", "crab", "squid", "seer", "mackerel", "sardine", "anchovy", "rohu", "catla")) or category == "meat_fish":
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><path d="M18 48c14-20 42-20 54 0-12 20-40 20-54 0z" fill="#42A5F5" stroke="#1565C0" stroke-width="3"/><path d="M70 48l14-12v24z" fill="#1E88E5"/><circle cx="32" cy="44" r="3.5" fill="#fff"/></svg>'
    if any(k in n for k in ("rose", "lotus", "jasmine", "malli", "marigold", "garland", "flower")) or category == "flower":
        fill = "#E53935" if "rose" in n else "#FB8C00" if "marigold" in n else "#FFFDE7" if "jasmine" in n or "malli" in n else "#F48FB1"
        return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><circle cx="48" cy="26" r="12" fill="{fill}" stroke="#AD1457" stroke-width="1.5"/><circle cx="68" cy="44" r="12" fill="{fill}" stroke="#AD1457" stroke-width="1.5"/><circle cx="60" cy="66" r="12" fill="{fill}" stroke="#AD1457" stroke-width="1.5"/><circle cx="36" cy="66" r="12" fill="{fill}" stroke="#AD1457" stroke-width="1.5"/><circle cx="28" cy="44" r="12" fill="{fill}" stroke="#AD1457" stroke-width="1.5"/><circle cx="48" cy="48" r="11" fill="#FFD54F"/></svg>'
    if any(k in n for k in ("cashew", "almond", "pistachio", "walnut", "nut", "peanut", "makhana")) or category == "dry_fruit":
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><ellipse cx="38" cy="52" rx="14" ry="22" transform="rotate(-20 38 52)" fill="#A1623B"/><ellipse cx="60" cy="48" rx="13" ry="20" transform="rotate(18 60 48)" fill="#C68652"/></svg>'
    if category == "fruit":
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><circle cx="48" cy="54" r="28" fill="#E84A3A"/><path d="M48 26c0-10 8-16 18-16-2 10-8 16-18 16z" fill="#3B8A3E"/><ellipse cx="38" cy="44" rx="6" ry="10" fill="#FF8C7A" opacity=".45"/></svg>'
    if category == "leafy" or any(k in n for k in ("leaf", "spinach", "keerai", "coriander", "mint", "tulsi")):
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><path d="M48 14C24 22 18 52 34 74c8 10 20 10 28 0C78 52 72 22 48 14z" fill="#4BA83E"/><path d="M48 22v56M48 44l14-10M48 56l-14-10" stroke="#1E5C24" stroke-width="3" fill="none" stroke-linecap="round"/></svg>'
    if category in ("dairy", "bakery"):
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><rect x="20" y="34" width="56" height="40" rx="12" fill="#F5CFA0" stroke="#B2793E" stroke-width="3.5"/><path d="M24 34c8-14 40-14 48 0" fill="#E5A96A" stroke="#B2793E" stroke-width="3"/></svg>'
    if category in ("spice", "grocery", "beverage", "other"):
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><rect x="20" y="24" width="56" height="54" rx="10" fill="#DCEDC8" stroke="#33691E" stroke-width="4"/><path d="M20 40h56" stroke="#33691E" stroke-width="3"/><circle cx="48" cy="58" r="9" fill="#689F38"/></svg>'
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96"><circle cx="34" cy="58" r="20" fill="#E6392E"/><path d="M34 38c-4-7 2-12 8-10-1 5-4 8-8 10z" fill="#2E7D32"/><circle cx="56" cy="44" r="18" fill="#F59E0B"/><path d="M46 66l32-12c4-2 6 3 2 6L52 76c-5 2-9-6-6-10z" fill="#F97316"/><path d="M62 28c6-12 20-16 22-4-8 6-14 8-22 4z" fill="#4CAF50"/></svg>'

def _unit_checkboxes_html(unit):
    u = (unit or "kg").strip().lower()
    standard = [("kg", "Per kg"), ("gram", "Per gram"), ("piece", "Per piece"), ("bunch", "Per bunch")]
    matched = any(k == u for k, _ in standard)
    items = list(standard)
    if not matched:
        items.append((u, f"Per {escape(u)}"))
    return "".join(
        f'<div class="u-item"><span class="u-box{" checked" if k == u else ""}">{"✓" if k == u else ""}</span><span>{lbl}</span></div>'
        for k, lbl in items
    )

import math

_LABEL_THEMES = {
    "fresh_green": {"dark": "#0D3816", "border": "#14532D"},
    "sunset_gold": {"dark": "#7C2D12", "border": "#EA580C"},
    "royal_navy": {"dark": "#0F172A", "border": "#1E3A8A"},
    "berry_bold": {"dark": "#4A044E", "border": "#701A75"},
    "modern_slate": {"dark": "#0F172A", "border": "#0F766E"},
}

def _sunburst_svg():
    pts = []
    for i in range(36):
        r = 48 if i % 2 == 0 else 40
        a = (math.pi * i) / 18
        pts.append(f"{50 + r * math.cos(a):.1f},{50 + r * math.sin(a):.1f}")
    return f'<svg class="sg-burst-svg" viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg"><polygon points="{" ".join(pts)}" fill="#FACC15" stroke="#EA580C" stroke-width="2.5"/></svg>'

def _price_label_card(item, regular_price=None, selling_price=None, photo_src=None, template="fresh_green"):
    tpl = template if template in _LABEL_THEMES else "fresh_green"
    reg = Decimal(regular_price if regular_price is not None else (item.regular_price or item.selling_price)).quantize(Decimal("0.01"))
    sell = Decimal(selling_price if selling_price is not None else item.selling_price).quantize(Decimal("0.01"))
    name = (item.name_en or "").strip()
    name_len = len(name)
    name_mm = "8.0mm" if name_len <= 14 else "6.6mm" if name_len <= 24 else "5.4mm"
    ta = f'<div class="ta-sub">{escape(item.name_ta)}</div>' if item.name_ta else ""
    img = (
        f'<img class="p-img" src="{escape(photo_src)}" alt="{escape(name)}" />'
        if photo_src else ""
    )
    unit_boxes = _unit_checkboxes_html(item.unit)

    if tpl == "sunset_gold":
        art_el = f'<div class="sg-art-frame">{img}</div>' if img else ""
        return f'''<div class="pl-card tpl-sunset_gold">
  <div class="sg-left">
    <div class="sg-head-row">
      <span class="sg-pill">FRESH PICK</span>
      <span class="sg-reg-small">Reg ₹{reg}</span>
    </div>
    <div class="sg-title-block">
      {art_el}
      <div class="pl-name-wrap">
        <div class="pl-name" style="font-size:{name_mm};color:#7C2D12">{escape(name)}</div>
        {ta}
      </div>
    </div>
    <div class="sg-unit-bar">{unit_boxes}</div>
  </div>
  <div class="sg-burst">
    <div class="sg-burst-box">
      {_sunburst_svg()}
      <div class="sg-burst-inner">
        <div class="sg-now-cap">CURRENT PRICE</div>
        <div class="sg-burst-price"><span>₹</span>{sell}</div>
        <div class="sg-per-badge">PER {escape(item.unit.upper())}</div>
      </div>
    </div>
  </div>
</div>'''

    if tpl == "royal_navy":
        arch_inner = img if img else f'<div class="rn-arch-typo"><div class="pl-cap" style="color:#2563EB">REGULAR</div><div class="rn-arch-price">₹{reg}</div><div class="rn-arch-pill">PER {escape(item.unit.upper())}</div></div>'
        return f'''<div class="pl-card tpl-royal_navy">
  <div class="rn-arch">
    <div class="rn-arch-window">{arch_inner}</div>
    <div class="rn-units-grid">{unit_boxes}</div>
  </div>
  <div class="rn-right">
    <div class="rn-navy-head">
      <div class="pl-cap" style="color:#7DD3FC">PRODUCT NAME</div>
      <div class="pl-name" style="font-size:{name_mm};color:#FFFFFF">{escape(name)}</div>
      {ta}
    </div>
    <div class="rn-cobalt-mid">
      <div class="rn-today-pill">TODAY'S RATE</div>
      <div class="rn-price-row"><span style="color:#FDE047;font-size:11mm;font-weight:900">₹</span><span class="rn-price-val">{sell}</span></div>
    </div>
    <div class="rn-reg-foot">
      <span class="pl-cap" style="color:#475569">REGULAR PRICE</span>
      <span class="pl-num-reg" style="color:#0F172A">₹ {reg}</span>
    </div>
  </div>
</div>'''

    if tpl == "berry_bold":
        art_el = f'<div class="fp-art-badge">{img}</div>' if img else ""
        return f'''<div class="pl-card tpl-berry_bold">
  <div class="fp-cream">
    <div class="fp-top-row">
      {art_el}
      <div class="pl-name-wrap">
        <div class="pl-name" style="font-size:{name_mm};color:#4A044E">{escape(name)}</div>
        {ta}
      </div>
      <div class="fp-reg-pill">
        <div class="fp-reg-lbl">REGULAR</div>
        <div class="fp-reg-num">₹{reg}</div>
      </div>
    </div>
    <div class="fp-pill">
      <div class="pl-cap" style="color:#065F46">CURRENT PRICE</div>
      <div class="fp-cur-row"><span style="color:#064E3B;font-size:11.5mm;font-weight:900">₹</span><span class="fp-cur-num">{sell}</span><span class="fp-per">/ {escape(item.unit)}</span></div>
    </div>
    <div class="pl-bot fp-bot">{unit_boxes}</div>
  </div>
</div>'''

    if tpl == "modern_slate":
        art_el = f'<div class="ms-art-sq">{img}</div>' if img else ""
        return f'''<div class="pl-card tpl-modern_slate">
  <div class="ms-left">
    <div class="ms-top-block">
      <div class="pl-cap" style="color:#0F766E">ITEM DETAILS</div>
      <div class="pl-name" style="font-size:{name_mm};color:#0F172A">{escape(name)}</div>
      {ta}
    </div>
    <div class="ms-mid-row">
      {art_el}
      <div class="ms-reg-box">
        <div class="pl-cap" style="color:#64748B">REGULAR PRICE</div>
        <div class="pl-num-reg" style="color:#0F172A">₹ {reg}</div>
      </div>
    </div>
    <div class="ms-bot-grid">{unit_boxes}</div>
  </div>
  <div class="ms-pillar">
    <div class="ms-accent-bar">CURRENT PRICE</div>
    <div class="ms-pillar-center"><span style="color:#5EEAD4;font-size:11mm;font-weight:900">₹</span><span class="ms-num-cur">{sell}</span></div>
    <div class="ms-pillar-foot">PER {escape(item.unit.upper())}</div>
  </div>
</div>'''

    art_el = f'<div class="pl-art">{img}</div>' if img else ""
    return f'''<div class="pl-card tpl-fresh_green">
  <div class="pl-top">
    <div class="pl-name-wrap">
      <div class="pl-cap">PRODUCT NAME</div>
      <div class="pl-name" style="font-size:{name_mm}">{escape(name)}</div>
      {ta}
      <div class="pl-underline"></div>
    </div>
    {art_el}
  </div>
  <div class="pl-mid">
    <div class="pl-reg-col">
      <div class="pl-cap">REGULAR PRICE</div>
      <div class="pl-reg-val"><span class="pl-rs">₹</span><span class="pl-num-reg">{reg}</span></div>
    </div>
    <div class="pl-cur-col">
      <div class="pl-cap cur">CURRENT PRICE</div>
      <div class="pl-cur-val"><span class="pl-rs big">₹</span><span class="pl-num-cur">{sell}</span></div>
    </div>
  </div>
  <div class="pl-bot">{unit_boxes}</div>
</div>'''

def bulk_a4_labels_html(entries, template="fresh_green"):
    """Arrange 2 landscape 200x112.5mm price labels per A4 portrait sheet with center dotted cut line."""
    tpl = template if template in _LABEL_THEMES else "fresh_green"
    t = _LABEL_THEMES[tpl]
    cards = [
        _price_label_card(
            e["item"],
            regular_price=e.get("regular"),
            selling_price=e.get("selling"),
            photo_src=e.get("photo_url"),
            template=tpl,
        )
        for e in entries
    ]
    sheets = []
    for i in range(0, len(cards), 2):
        top = cards[i]
        bottom = cards[i + 1] if i + 1 < len(cards) else ""
        sheets.append(
            f'<section class="a4-sheet">'
            f'<div class="a4-half">{top}</div>'
            f'<div class="cut-line"></div>'
            f'<div class="a4-half">{bottom}</div>'
            f'</section>'
        )
    return f'''<!doctype html><html><head><meta charset="utf-8"><title>Price Labels</title><style>
@page{{size:A4 portrait;margin:0}}
*{{box-sizing:border-box}}
html,body{{margin:0;padding:0;background:#fff;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:{t["dark"]};-webkit-print-color-adjust:exact;print-color-adjust:exact}}
.a4-sheet{{width:210mm;height:297mm;margin:0 auto;display:flex;flex-direction:column;page-break-after:always;break-after:page;overflow:hidden;background:#fff}}
.a4-sheet:last-child{{page-break-after:auto;break-after:auto}}
.a4-half{{width:210mm;height:148mm;display:flex;align-items:center;justify-content:center;padding:5mm;break-inside:avoid;page-break-inside:avoid}}
.cut-line{{width:210mm;height:1mm;border-top:0.5mm dashed #7A947E}}
.pl-card{{width:200mm;height:112.5mm;border:1.2mm solid {t["border"]};border-radius:4mm;background:#fff;display:flex;flex-direction:column;overflow:hidden;break-inside:avoid;page-break-inside:avoid}}
.pl-name-wrap{{flex:1;min-width:0;display:flex;flex-direction:column;justify-content:center}}
.pl-cap{{font-size:3.8mm;font-weight:900;letter-spacing:.3mm;color:{t["border"]}}}
.pl-cap.cur{{font-size:5.0mm}}
.pl-name{{font-weight:900;color:{t["dark"]};line-height:1.12;margin-top:1mm;overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}}
.ta-sub{{font-size:3.7mm;font-weight:700;opacity:.85;margin-top:1mm;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.pl-art svg,.sg-art-frame svg,.rn-arch-window svg,.fp-art-badge svg,.ms-art-sq svg,.p-img{{max-width:100%;max-height:100%;object-fit:contain;border-radius:2mm}}
.pl-rs{{font-size:8.2mm;font-weight:900;color:{t["border"]}}}.pl-rs.big{{font-size:12mm;color:{t["dark"]}}}
.pl-num-reg{{font-size:10.0mm;font-weight:800;color:{t["border"]}}}.pl-num-cur{{font-size:17mm;font-weight:900;color:{t["dark"]};line-height:1}}
.pl-bot{{height:16mm;padding:0 5mm;display:flex;align-items:center;justify-content:space-around;background:#fff}}
.u-item{{display:flex;align-items:center;gap:2mm;font-size:4.0mm;font-weight:800;color:{t["border"]}}}
.u-box{{width:4.8mm;height:4.8mm;border:0.7mm solid {t["border"]};border-radius:1.2mm;display:inline-flex;align-items:center;justify-content:center;font-size:3.6mm;font-weight:900}}
.u-box.checked{{background:{t["border"]};color:#fff}}

/* 1. Fresh Classic */
.pl-top{{height:48mm;padding:4mm 6mm 3mm;display:flex;align-items:center;gap:5mm;border-bottom:0.7mm solid #14532D}}
.pl-underline{{height:0.6mm;background:#14532D;margin-top:2.5mm;width:100%}}
.pl-art{{width:34mm;height:34mm;flex-shrink:0;display:flex;align-items:center;justify-content:center}}
.pl-mid{{flex:1;display:flex;border-bottom:0.7mm solid #14532D}}
.pl-reg-col{{width:38%;padding:3.5mm 5mm;display:flex;flex-direction:column;justify-content:center;border-right:0.7mm solid #14532D;background:#fff}}
.pl-cur-col{{width:62%;padding:3.5mm 6mm;display:flex;flex-direction:column;justify-content:center;background:#CEF59E}}
.pl-reg-val,.pl-cur-val{{display:flex;align-items:baseline;gap:2mm;margin-top:2mm;border-bottom:0.6mm solid #14532D;padding-bottom:1.5mm}}

/* 2. Sunburst Seal */
.tpl-sunset_gold{{flex-direction:row;background:#FFFDF5;border-radius:5mm}}
.sg-left{{width:56%;padding:5mm;display:flex;flex-direction:column;justify-content:space-between}}
.sg-head-row{{display:flex;align-items:center;justify-content:space-between}}
.sg-pill{{background:#EA580C;color:#fff;font-size:3.6mm;font-weight:900;padding:1.2mm 4mm;border-radius:99mm}}
.sg-reg-small{{font-size:4.6mm;font-weight:800;color:#9A3412}}
.sg-title-block{{display:flex;align-items:center;gap:4.5mm}}
.sg-art-frame{{width:28mm;height:28mm;border-radius:4mm;background:#FFF7ED;border:0.7mm solid #FDBA74;padding:2mm;flex-shrink:0;display:flex;align-items:center;justify-content:center}}
.sg-unit-bar{{background:#FFF7ED;border:0.6mm solid #FED7AA;border-radius:3mm;padding:2.5mm 3.5mm;display:flex;flex-wrap:wrap;justify-content:space-between;gap:1.5mm 3mm}}
.sg-unit-bar .u-item{{width:47%;font-size:3.7mm}}
.sg-burst{{flex:1;background:#FFF7ED;border-left:0.7mm solid #FDBA74;display:flex;align-items:center;justify-content:center}}
.sg-burst-box{{position:relative;width:72mm;height:72mm;display:flex;align-items:center;justify-content:center}}
.sg-burst-svg{{position:absolute;inset:0;width:100%;height:100%}}
.sg-burst-inner{{position:relative;z-index:2;text-align:center;display:flex;flex-direction:column;align-items:center;gap:1mm}}
.sg-now-cap{{font-size:3.6mm;font-weight:900;color:#9A3412}}
.sg-burst-price{{font-size:15.5mm;font-weight:900;color:#7C2D12;line-height:1}}
.sg-burst-price span{{font-size:9.5mm;margin-right:1mm}}
.sg-per-badge{{background:#7C2D12;color:#FEF08A;font-size:3.4mm;font-weight:900;padding:1mm 4mm;border-radius:99mm}}

/* 3. Arched Window */
.tpl-royal_navy{{flex-direction:row;border-radius:4.5mm}}
.rn-arch{{width:38%;background:#EFF6FF;border-right:0.7mm solid #BFDBFE;padding:4mm;display:flex;flex-direction:column;justify-content:space-between;gap:3mm}}
.rn-arch-window{{flex:1;background:#fff;border:0.8mm solid #2563EB;border-radius:20mm 20mm 4mm 4mm;padding:3mm;display:flex;align-items:center;justify-content:center}}
.rn-arch-typo{{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2mm;text-align:center}}
.rn-arch-price{{font-size:8.5mm;font-weight:900;color:#0F172A}}
.rn-arch-pill{{background:#1D4ED8;color:#fff;font-size:3.5mm;font-weight:900;padding:1mm 3.5mm;border-radius:99mm}}
.rn-units-grid{{display:flex;flex-wrap:wrap;justify-content:space-between;gap:1.5mm 2mm}}
.rn-units-grid .u-item{{width:47%;font-size:3.5mm}}
.rn-right{{flex:1;display:flex;flex-direction:column}}
.rn-navy-head{{height:42mm;background:#0F172A;padding:3.5mm 5.5mm;display:flex;flex-direction:column;justify-content:center}}
.rn-navy-head .ta-sub{{color:#BAE6FD}}
.rn-cobalt-mid{{flex:1;background:#1D4ED8;padding:3.5mm 6mm;display:flex;flex-direction:column;justify-content:center;gap:2mm}}
.rn-today-pill{{align-self:flex-start;background:#FDE047;color:#0F172A;font-size:3.6mm;font-weight:900;padding:1mm 3.5mm;border-radius:1.5mm}}
.rn-price-row{{display:flex;align-items:baseline;gap:2mm}}
.rn-price-val{{font-size:17.5mm;font-weight:900;color:#fff;line-height:1}}
.rn-reg-foot{{height:22mm;padding:0 5.5mm;display:flex;align-items:center;justify-content:space-between;background:#fff}}

/* 4. Festive Plum */
.tpl-berry_bold{{background:#4A044E;padding:3mm;border-radius:5mm}}
.fp-cream{{flex:1;background:#FFFBF5;border-radius:3.5mm;padding:4mm 5mm;display:flex;flex-direction:column;justify-content:space-between;gap:3mm}}
.fp-top-row{{display:flex;align-items:center;gap:4mm}}
.fp-art-badge{{width:24mm;height:24mm;border-radius:4mm;background:#FDF4FF;border:0.6mm solid #E879F9;padding:2mm;flex-shrink:0;display:flex;align-items:center;justify-content:center}}
.fp-cream .ta-sub{{color:#86198F}}
.fp-reg-pill{{background:#FFE4E6;border:0.7mm solid #E11D48;border-radius:4mm;padding:2mm 4.5mm;text-align:center;flex-shrink:0}}
.fp-reg-lbl{{font-size:3.2mm;font-weight:900;color:#9F1239}}
.fp-reg-num{{font-size:6.5mm;font-weight:900;color:#881337}}
.fp-pill{{flex:1;background:#A7F3D0;border:0.9mm dashed #059669;border-radius:7mm;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:1mm}}
.fp-cur-row{{display:flex;align-items:baseline;gap:2mm}}
.fp-cur-num{{font-size:17.5mm;font-weight:900;color:#064E3B;line-height:1}}
.fp-per{{font-size:5.5mm;font-weight:800;color:#065F46}}
.fp-bot{{height:14mm;background:transparent}}

/* 5. Teal Pillar */
.tpl-modern_slate{{flex-direction:row;border-color:#0F172A;border-radius:4mm}}
.ms-left{{width:57%;padding:5mm;display:flex;flex-direction:column;justify-content:space-between}}
.ms-top-block .ta-sub{{color:#334155}}
.ms-mid-row{{display:flex;align-items:center;gap:3.5mm}}
.ms-art-sq{{width:24mm;height:24mm;border-radius:4mm;background:#F0FDFA;border:0.6mm solid #99F6E4;padding:2mm;flex-shrink:0;display:flex;align-items:center;justify-content:center}}
.ms-reg-box{{flex:1;background:#F8FAFC;border:0.6mm solid #CBD5E1;border-radius:3mm;padding:2.5mm 4mm}}
.ms-bot-grid{{display:flex;flex-wrap:wrap;justify-content:space-between;gap:1.5mm 2mm}}
.ms-bot-grid .u-item{{width:47%;font-size:3.6mm}}
.ms-pillar{{flex:1;background:#115E59;display:flex;flex-direction:column}}
.ms-accent-bar{{height:21mm;background:#5EEAD4;color:#0F172A;display:flex;align-items:center;justify-content:center;font-size:4.2mm;font-weight:900;letter-spacing:.4mm}}
.ms-pillar-center{{flex:1;display:flex;align-items:center;justify-content:center;gap:2mm}}
.ms-num-cur{{font-size:18mm;font-weight:900;color:#fff;line-height:1}}
.ms-pillar-foot{{height:21mm;background:#0F172A;color:#5EEAD4;display:flex;align-items:center;justify-content:center;font-size:4.2mm;font-weight:900;letter-spacing:.4mm}}

@media print{{html,body{{width:210mm}}body{{margin:0}}}}
</style></head><body>{"".join(sheets)}</body></html>'''

def batch_labels_html(entries):
    has_offer = any(e[0] == "offer" for e in entries)
    if not has_offer and len(entries) == 1:
        return label_html(entries[0][1])
    blocks = []
    for entry in entries:
        kind = entry[0]
        item = entry[1]
        if kind == "offer":
            blocks.append(_offer_card(item, entry[2], entry[3], entry[4]))
        else:
            value = item.barcode or item.code or str(item.pk)
            if any(c not in ALPHABET[:-1] for c in value) or len(value) > 30:
                from rest_framework.exceptions import ValidationError
                raise ValidationError("Code 39 labels require 1–30 uppercase ASCII digits/letters or supported punctuation.")
            x = 10; bars = []
            for character in "*" + value + "*":
                for i, w in enumerate(PATTERNS[ALPHABET.index(character)]):
                    width = 3 if w == "w" else 1
                    if i % 2 == 0: bars.append(f'<rect x="{x}" y="0" width="{width}" height="40"/>')
                    x += width
                x += 1
            svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {x+10} 40" width="{x+10}" height="40">{"".join(bars)}</svg>'
            blocks.append(f'<div class="barcode-card"><h3>{escape(item.name_en)}</h3><h2>₹{item.selling_price} / {escape(item.unit)}</h2>{svg}<p>{escape(value)}</p></div>')
    body = "".join(f'<div class="sheet">{b}</div>' for b in blocks)
    return f'''<!doctype html><html><head><meta charset="utf-8"><style>
@page{{size:A5 portrait;margin:8mm}}
*{{box-sizing:border-box}}
body{{margin:0;font-family:"Arial Rounded MT Bold","Trebuchet MS",system-ui,sans-serif;background:#fff;color:#2A0538;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
.sheet{{page-break-after:always;padding:8px;display:flex;justify-content:center}}
.sheet:last-child{{page-break-after:auto}}
.poster{{position:relative;width:100%;max-width:440px;background:#2C00B8;border-radius:20px;padding:18px 18px 24px;text-align:center;overflow:hidden}}
.confetti{{position:relative;height:14px}}
.star{{position:absolute;color:#F8D658;font-size:18px}}.s1{{left:18%;top:2px}}.s2{{right:22%;top:4px}}
.tri{{position:absolute;width:0;height:0;border-left:6px solid transparent;border-right:6px solid transparent;border-bottom:12px solid #FF6F61}}.t1{{left:6%;top:10px;transform:rotate(-20deg)}}.t2{{right:8%;top:6px;border-bottom-color:#74F7C8;transform:rotate(25deg)}}
.bow{{position:absolute;right:6px;top:-4px;font-size:22px}}
.offer-title{{color:#FFFDF2;font-size:36px;font-weight:900;letter-spacing:1px;text-shadow:0 4px 0 #FF3D7F;margin:2px 0 14px}}
.card{{background:#FAF8EC;border-radius:24px;padding:22px 20px 18px;text-align:left}}
.lbl{{font-size:16px;font-weight:900;color:#2A0538;letter-spacing:.4px}}
.pname{{font-size:26px;font-weight:900;color:#2A0538;margin-top:6px;overflow-wrap:anywhere}}
.ta{{font-size:16px;color:#4E345C;margin-top:2px}}
.line{{border-bottom:3px solid #2A0538;margin:10px 0 14px}}
.price-row{{display:flex;align-items:baseline;gap:8px;margin-top:4px}}
.rs{{font-size:30px;font-weight:900;color:#2A0538}}.rs.big{{font-size:40px}}
.reg{{font-size:30px;font-weight:900;text-decoration:line-through;opacity:.85}}.disc{{font-size:42px;font-weight:900}}
.unit{{font-size:16px;font-weight:700;color:#4E345C}}
.disc-box{{background:#74F7C8;border-radius:22px;padding:14px 16px;margin:14px 0;border:3px dashed #5CE8B6}}
.save-row{{display:flex;align-items:center;gap:8px;font-size:22px;font-weight:900;margin-top:12px}}
.save{{font-size:26px;font-weight:900;border-bottom:3px solid #2A0538;padding:0 10px}}
.heart{{margin-left:auto;color:#FF6262;font-size:24px}}.spark{{color:#F8D658;font-size:22px}}
.barcode-card{{width:100%;max-width:58mm;border:1px dashed #999;padding:12px;font-family:monospace;color:#000}}
.barcode-card svg{{max-width:100%;height:45px}}
</style></head><body>{body}</body></html>'''
