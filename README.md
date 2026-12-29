# One POS for ERPNext v16

One screen for a shop's counter and back office. Cashiers bill, and managers create items, set prices, buy stock, count stock and read reports, without opening the ERPNext desk.

Everything is saved as standard ERPNext documents (Sales Invoice, Purchase Invoice, Purchase Order, Stock Entry, Stock Reconciliation, Item, Item Price). Your accounts, stock ledger and ERPNext reports stay correct, and the app installs and uninstalls cleanly.

## Features

| Screen | Who | What it does |
|---|---|---|
| **Billing** | Cashier, Manager | Barcode scan, category chips with item counts, **Favorites**, item cards with a green / amber / red stock dot, **size / colour picker** for item variants, **coupons** (ERPNext Coupon Code), optional promo banner, Park (F6), Resume (F7), Exchange, Return, Expense and Reprint buttons in the header (also in counter mode), item pictures (toggle on/off), item details panel (click a cart line or the ⓘ on a card): UOM, rate, discount, batch, serial numbers, stock in every warehouse. Bill discount, hold and resume bills, split payment (Cash, JazzCash, card…), change calculation, credit (udhaar) sales, 80mm receipt. Shortcuts: F2 search, F6/F8 park, F7 resume, F9 pay. |
| **Shift** | Cashier, Manager | ERPNext **POS Opening Entry** before billing (with a note counter for the opening float and "use last closing" amount) and **POS Closing Entry** at the end. Blind cash count, expected vs counted per payment mode, remarks, printable Z-report with expenses, history of closed shifts. |
| **Expenses** | Cashier, Manager | Petty cash paid from the drawer (tea, rent, delivery…) by category, with an optional receipt photo. Each one posts an ERPNext **Journal Entry** and is subtracted from the expected cash at closing. Shown in reports as expenses and net profit. |
| **Exchange** | Cashier, Manager | Bring items back from an earlier invoice and take new ones in one step. The screen shows "customer pays" or "give back". ERPNext gets a standard return plus a new sale, printed on one exchange slip. |
| **Invoices** | Cashier (own), Manager (all) | Search by number or customer, reprint, **item-wise (partial) returns**: return 1 of 3, refund on any mode, credit invoices reduce the customer's balance first. |
| **Stock** | Cashier (view own warehouse), Manager | Stock balance with low-stock flags, stock value, item movement history, **stock count** (Stock Reconciliation), **warehouse transfer**. CSV export. |
| **Items** | Manager | Create and edit items: **picture** (upload or phone camera, auto-resized), code, barcode, group, UOM, buying and selling price, opening stock. **Import from Excel / CSV** with preview, column mapping and per-row errors. |
| **Labels** | Manager | **Barcode labels**: 38×25 / 50×25 / 50×30 / 58×40 mm label rolls or A4 sticker sheets (24 or 40). Name, price, shop name and code options. Generates EAN-13 barcodes for items that have none. |
| **Pricing** | Manager | Edit buying and selling prices in a grid with live margin %, save all at once, bulk change (+/- % or markup on cost). |
| **Purchase** | Manager | Direct purchase bill (stock in now, optional part payment, update buying and selling price), purchase orders, receive PO and bill in one click, bill history. |
| **Settings** | Manager | Look (brand colour: blue, teal, indigo, violet, emerald, rose, orange or slate; low-stock badge level; promo banner with title, image and coupon), billing rules (customer required, zero-price block, cashier discount limit, auto print, pictures), receipt branding (logo, header, phone, footer, 58/80 mm), shift rules (blind count, opening amount required, remarks above a difference), returns (days limit, cashier allowed, refund modes), expense categories and limits, label and import defaults. |
| **Reports** | Manager | Sales, gross profit and margin, average bill, returns, purchases, stock value, receivable and payable, daily sales and profit chart, collections by mode, sales by cashier, top items, low stock, item-wise sales and profit, item-wise purchases, customer dues, reorder list. CSV export. |

## Look and feel

- **Light / Dark / System theme**: header button or user menu, remembered per device. Receipts, labels and product photos stay light.
- **Collapsible sidebar**: icons only, with tooltips. Grouped into Sell, Inventory and Admin.
- **Counter mode** (header ⤢ button or F10): full screen billing without sidebar or header, with a slim bar for clock, cashier, sound, theme and Exit (Esc).
- **Scan feedback**: beep and a highlighted cart line when an item is added, an error tone and a shake when a barcode isn't found (sound can be turned off in the user menu). Type `5*barcode` to add 5 at once.
- App-styled confirm and input dialogs instead of browser pop-ups.
- **Notifications bell**: low / out of stock, batches expiring in 30 days, shifts left open from an earlier day, purchase orders due (managers).
- **Sales today** card in the sidebar for managers: today's total, change against yesterday and an hourly sparkline.

## Requirements

- Frappe Framework v16 and ERPNext v16 (Python 3.14, Node 24)
- Tested against frappe `version-16` (16.61) and erpnext `version-16`

## Installation

```bash
cd ~/frappe-bench
bench get-app https://github.com/<your-org>/one_pos   # or copy this folder into apps/
bench --site your.site install-app one_pos
bench --site your.site migrate
bench restart
```

The built frontend is included in `one_pos/public/frontend`, so Node isn't needed on the server.

Open **https://your.site/onepos**. The app also shows as a tile on the `/apps` screen.

## Upgrading to 1.8

Run the usual update (pip install, migrate, `bench build --app one_pos`, clear-cache, restart). `migrate` creates the new **One POS User Access** doctype.

- **Returns fixed:** a cashier allowed returns can now return or exchange **any POS bill of the shop** (made by another cashier, the manager or another counter), booked on their own counter. Before, ERPNext refused bills the cashier had not made ("You don't have permission… Ask your manager"). The cashier's bill list still shows only their own sales.
- **Access per person:** Settings → Users → Edit a cashier → "What this cashier can do": Items, Stock, Purchase, Pricing, Labels, Returns & exchange, Discounts (with a highest %), Expenses, with presets (Billing only / Standard / Everything). Cashiers without their own access use **Settings → Cashier defaults**.
- **Users moved into Settings** (Settings → Users); `/onepos/users` still opens it. Settings are grouped (Shop, Selling, People, System) with a title and a short explanation for each section.
- **New sign-in page:** teal brand panel with the logo and a counter illustration, sign-in card with "Forgot password? · Clock in / Clock out" and the counter and online status.

## Upgrading to 1.7

1.7.4: the cart no longer shows a wrong total or discount for a moment after a scan (the old preview is ignored while the new cart is priced), and the label screen previews roll labels side by side at 2× size (printing is unchanged).

1.7.3: a new payment window (payment-method tiles for split payments, quick cash notes, an on-screen keypad for touch screens, clear Received / Change / Credit boxes), a cleaner cart total and Pay button, a larger logo header in the sidebar, and the low-stock lists now use the "low stock" level from Settings (as the billing screen does).

1.7.2: the green OnePOS logo and colours (the "onepos" brand colour, switched on for sites still on the old blue), a simpler sign-in page, a **dashboard for every role** (cashier: shift, own sales today, money per payment mode, recent bills; manager: sales, purchases, low stock, open shifts, cash differences, approvals; executive: sales and profit trend, expenses, stock value, receivables, payables, top products and counter comparison with date filters), **Cashier access** in Settings (Items, Stock, Purchase, Pricing, Labels for cashiers, all on by default; cashiers type a buying price when adding an item or purchase but never see stored costs, margins or stock value), and a cleaner look on every screen (Inter font bundled in `one_pos/public/fonts`).

1.7.1 adds the One POS logo everywhere (sign-in pages, sidebar, loading screen, browser tab icon, /apps tile) and a new sign-in page design. The logo files are in `one_pos/public/brand`; a logo uploaded in *Settings → Look* replaces them.

```bash
cd ~/frappe-bench
# replace apps/one_pos with the new folder, then:
./env/bin/pip install -e apps/one_pos
bench --site your.site migrate       # new Executive role, brand fields, desk access per role
bench build --app one_pos            # the new sign-in page files (one_pos/public/auth)
bench --site your.site clear-cache && bench --site your.site clear-website-cache
bench restart                        # production: sudo supervisorctl restart all
```

What changes for your users in 1.7:

- **New sign-in page** at `/login` (it replaces the ERPNext one): your business name, logo and brand colour from *Settings → Look*, clear error messages, password reset and a "set a new password" page. After signing in, each person lands on their own start page (cashier: Billing; manager and executive: Dashboard; a System Manager without a One POS role: the ERPNext desk).
- **Cashiers and executives no longer open the ERPNext desk.** The roles no longer have desk access, so Frappe makes these users "Website Users". They also can't call Frappe's general APIs (`/api/resource`, `frappe.client`...); only One POS methods and sign-in methods. Anyone who also has another ERPNext role (e.g. Accounts User) keeps the desk.
- **Cashiers lose the Stock screen** (they still see stock on the billing screen).
- Password reset by email needs an outgoing Email Account. Without one, the sign-in page tells people to ask the manager, who sets a new password in **Users**.

## Upgrading (from 1.0 or 1.1)

```bash
cd ~/frappe-bench
# replace apps/one_pos with the new folder, then:
./env/bin/pip install -e apps/one_pos
bench --site your.site migrate      # applies the new role permissions
bench restart                       # production: sudo supervisorctl restart all
```

From 1.1 every sale needs an open shift: cashiers see an "Open shift" screen on Billing.
1.2 adds the **One POS Settings**, **One POS Expense** and **One POS Expense Category** doctypes (created by `migrate`). Add expense categories in *One POS → Settings → Expenses* before cashiers record expenses.

## Setup (5 minutes)

1. **Roles and users.** Installing creates three roles. A manager adds cashiers and executives in **One POS → Users** (name, email, mobile, role, counters, password); a System Manager can also add managers there.
   - **One POS Cashier**: billing, their own shift opening and closing, their own sales. No cost price, profit, reports, stock screen or settings, and no ERPNext desk.
   - **One POS Manager**: everything in One POS (sales, purchase, stock, POS, reports, settings) and the Users screen, where they can add or change **Cashier and Executive users only**. They can never give the System Manager role, never change a manager, a System Manager or a user with other ERPNext roles, and never change their own account there. System Managers are treated as managers.
   - **One POS Executive**: view-only. Dashboard and reports with date filters; cannot bill, open shifts or change anything, and no ERPNext desk.
2. **POS Profile** (desk: *POS Profile → New*):
   - Company, **Warehouse** (the counter's stock location), **Selling Price List**
   - **Customer**: a default walk-in customer
   - **Payment Methods**: Cash (default), JazzCash or Easypaisa, Card. Each Mode of Payment needs a default account for the company.
   - **Applicable for Users**: add the cashiers who work on this counter (managers can use every profile)
   - Optional: *Allow Rate Change* and *Allow Discount Change* let cashiers edit rate and discount (managers can always). *Allow Partial Payment* allows credit sales. *Taxes and Charges* template for sales tax.
3. **Buying price list**: *Buying Settings → Default Buying Price List* (normally "Standard Buying").
4. **POS Settings → Invoice Type Created via POS Screen**: leave empty or set to **Sales Invoice**. If it is "POS Invoice", One POS shows a setup message instead of billing.
5. **Managers who also bill** must be in the POS Profile's *Applicable for Users* (ERPNext rule for POS Opening Entry).
6. Optional: set **reorder levels** on items (Item → Auto re-order) to drive the low-stock and reorder lists.
7. Optional, batch / serial items: enable *Stock Settings → Activate Serial / Batch No for Item*. Sales pick the earliest-expiry batch automatically (FEFO), or the cashier picks one in the item details panel.

## How it works

- **Sales** are submitted as `Sales Invoice` with `is_pos = 1`, `update_stock = 1` and `is_created_using_pos = 1`. Stock and the general ledger update the moment the sale is made. Totals, taxes and rounding are calculated by ERPNext itself (the cart shows a live server preview).
- **Shifts** use ERPNext's own POS Opening Entry and POS Closing Entry (built with `make_closing_entry_from_opening`). ERPNext allows one open entry per POS Profile, and the closing collects the opening user's invoices, so a counter belongs to one cashier until they close. Managers can close any cashier's shift. A shift from an earlier day must be closed before billing again.
- **Returns** use ERPNext's `make_sales_return`, trimmed to the lines and quantities chosen. The part that isn't refunded reduces the original invoice's outstanding (udhaar) amount.
- **UOM sales**: price = Item Price in that UOM if one exists, else stock-UOM price × conversion factor.
- **Purchases** are `Purchase Invoice` with `update_stock = 1`. If paid now, the bill is marked paid against the payment mode's account. **Purchase orders** are received through ERPNext's own PO → Purchase Invoice mapping.
- **Prices** are standard `Item Price` records in the profile's selling price list and the default buying price list.
- **Stock count** posts a `Stock Reconciliation`. **Transfers** post a `Stock Entry` (Material Transfer). **Opening stock** for new items posts a `Stock Entry` (Material Receipt).
- **Held bills** stay in the browser (per counter) until resumed.
- **Expenses** are `One POS Expense` documents linked to the shift's POS Opening Entry. Submitting one creates a Journal Entry (expense account Dr, the payment mode's account Cr). A manager can cancel it, which also cancels the Journal Entry, while the shift is still open.
- **Exchanges** create a return (refunded in cash) and a new sale for the same customer whose cash payment includes that refund, so the drawer only moves by the difference. If the old invoice was on credit, the return first reduces what the customer owes.
- **Item variants**: a template (`has_variants`) shows as one card ("3 options, from Rs 899"); tapping it opens a size / colour picker and the chosen variant is billed. ERPNext v16 does not allow an Item Price on a template, so give **each variant its own selling price** (the Pricing screen lists variants). A variant without a price falls back to the template's price if one exists from an older version.
- **Coupons** are standard ERPNext `Coupon Code` records linked to a `Pricing Rule` with "Coupon Code Based" ticked. Bill-level rules (Apply On = Transaction) become an additional discount; rules on Item Code, Item Group or Brand discount only the matching lines. Minimum / maximum bill amount, validity dates, customer-specific coupons and maximum use are checked, and ERPNext counts the use when the sale is submitted. One POS does these checks itself (it does not call ERPNext's `validate_coupon_code`, whose arguments differ between v16 builds). A bill coupon and the cashier's own bill discount are added together.
- **Favorites** are saved per user (user default `one_pos_favorites`).
- **Barcode labels, "Retail" design** (default): barcode across the top with the number printed under it, the full item name in small plain text (it shrinks to fit, never cut), size / colour lines for variants (from the variant attributes, put on one line when space is short), and the price large at the top right just under the barcode. Text sizes follow the label size, and the barcode keeps a quiet zone so scanners read it (tested on 38×25 to 58×40 mm and A4 sheets, also at 203 dpi). The old centred design is still there as "Classic".
- **Stock balance**: cards for all / low / out of stock (click to filter) and stock value (managers, behind the eye), status chips, item group filter, sort (lowest / highest stock, name, recently moved, value), search by barcode, item picture, size / colour, a stock level bar, last movement date, and quick buttons per line for history, stock count and label. Low = at or below the item's re-order level or the "Low stock" level in One POS Settings.
- **Item variants** (Items → New item → "This item has variants"): pick attributes such as Size and Colour (or make a new attribute with its values), set a price for new variants and save; the Variants window opens. Tick values per attribute (type a missing value and press Enter to add it to ERPNext's Item Attribute), and every combination becomes a variant with its own price, barcode (made automatically, or the maker's) and opening stock. Existing combinations are skipped. The same window lists the variants with their stock, lets you change prices in place, edit a variant and print labels. In the Items list a template shows "6 variants" and its price range; tick "Show variants" (or search) to see each variant as its own line. Variant codes follow ERPNext (template code + short codes, e.g. ITM-00020-S-RED); names read "Polo Shirt Small Red".
- **New items get a barcode automatically** (internal EAN-13 starting with 2) when the barcode box is left empty; the wand button fills one in straight away. "Save & print label" saves the item and opens the label screen with it (an old item without a barcode gets one first).
- **Plain error messages**: before a sale, an exchange or a stock transfer One POS checks stock itself and says which item is short and how much is left ("Not enough stock: Pepsi 1.5L has only 3 Nos left in Stores - DM, but 5 are needed."). Common ERPNext errors (record changed by someone else, missing value, item not found, credit limit, payment mode without account, no permission, server busy, no connection) are shown in short words; the original message is written to the browser console for the admin.
- **Buying prices are hidden** behind an eye on every screen (Items, Pricing, Purchase, Stock, Reports, Import): cost, buying rate, stock value, margin and profit show as •••• until the eye (or the dots) is clicked, and hide again when you move to another page. This is a screen privacy feature; managers can still see these values in the ERPNext desk.
- **"One POS Thermal Receipt" Print Format** is installed with the app (Sales Invoice, Jinja, 80 mm): logo, shop name, header, address, phone, NTN, bill no / date / customer / cashier, items with discounts, item and quantity count, subtotal, discount or coupon, taxes, rounding, total (REFUND on returns), payments, change, balance due and footer. Logo, header, phone and footer come from One POS Settings → Receipt (else from the Company). It stays editable in ERPNext; an unedited copy is updated with the app. For 58 mm paper change `--w` to 48mm in its HTML. The same file is in `one_pos/print_formats/one_pos_thermal_receipt.html`.
- **Label printing**: labels are printed from their own frame at 100 % size, one label per page of exactly the label size (A4 sheets: an A4 page), so the browser never shrinks them to fit and the bars stay readable on 203 dpi label printers. Checked by printing to PDF, rasterising at 203 dpi and scanning every barcode for 38×25, 50×25, 50×30, 58×40 mm rolls and A4 sheets. In the print dialog set margins to None and scale to 100 %.
- **Thermal printing**: receipts (built-in, exchange, Z report and receipt-width Print Formats) are printed from a frame whose page is exactly the paper width (80 or 58 mm, from Settings → Receipt → Paper width) by the receipt's length, starting at the left edge. This stops label-type thermal printers (e.g. SpeedX SP-650UL) from feeding blank paper when the browser falls back to a Letter / A4 page. A4 Print Formats keep their own page size.
- **Receipt design** (Settings → Receipt): the built-in One POS receipt, or any ERPNext **Print Format** of Sales Invoice. Make or edit the format in ERPNext ("New format" / "Edit" links), choose it in the dropdown, and bills print with it ("Preview" opens ERPNext's print view of the latest bill). The format is rendered on the server (as Administrator, after the user's access to the bill is checked, because formats often read the customer's address or ledger) and printed from a frame, so its own CSS and page size apply. The custom HTML editor of 1.5 was removed; a site that used it falls back to the built-in receipt.
- **Backup** (Settings → Backup, managers): "Backup now" (database) or "Backup with files", a list with download links per file (database, site config, public and private files) and delete. Optional **daily automatic backup** through the ERPNext scheduler (`bench --site yoursite enable-scheduler`), with the number of days to keep copies on the server. Backups run in the background, so the bench workers must be running (they are in production / supervisor). Restore with `bench --site yoursite restore <database .sql.gz>`.
- **Settings** live in the `One POS Settings` single doctype (also editable in the desk).

### Security model

Every API method checks the One POS role and the user's access to the POS Profile before doing anything. Cashiers and executives have no desk access, and `one_pos/api/guard.py` (a `before_request` hook) lets them call only One POS methods plus sign-in / password methods, so plain doctype permissions (which ERPNext's billing code needs) can't be used to read cost fields through the REST API. Documents are then saved with `ignore_permissions`, so cashiers don't need wide desk permissions. Some ERPNext validations check the session user directly, so installation adds a small permission set (see `one_pos/install.py`):

- **Cashier:** Account (select only), Item (read), Customer (read and create), POS Profile (read), Sales Invoice (read and create, own only), POS Opening and Closing Entry (own only), Batch and Serial No (read), Serial and Batch Bundle (create and submit)
- **Manager:** read, write and create on Item, Item Price, Item Group, Customer, Supplier, Batch and Serial No. Submit on Sales Invoice, Purchase Invoice, Purchase Order, Stock Entry, Stock Reconciliation, POS Opening and Closing Entry, and Serial and Batch Bundle.

## Development

```bash
cd apps/one_pos/frontend
npm install
npm run dev        # http://localhost:8080/onepos (proxies API calls to bench on :8000)
npm run build      # writes one_pos/public/frontend and one_pos/www/onepos.html
```

Stack: Vue 3, Vue Router, Pinia, Tailwind CSS v4, lucide icons, JsBarcode, read/write-excel-file. The backend is plain whitelisted Python methods in `one_pos/api/`.

## Roadmap ideas

- FBR POS integration (invoice number and QR code on receipt)
- Offline billing with sync
- Customer payments (udhaar collection) from the POS
- Urdu UI translation

## License

MIT
