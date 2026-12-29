// Thin wrapper around Frappe's /api/method endpoint.
import { friendlyError, NETWORK_ERROR } from '@/utils/errors'

function csrfToken() {
  const t = window.csrf_token
  return t && !t.includes('{{') ? t : ''
}

function stripHtml(s) {
  const div = document.createElement('div')
  div.innerHTML = s
  return (div.textContent || '').trim()
}

function rawError(data, status) {
  try {
    if (data?._server_messages) {
      const msgs = JSON.parse(data._server_messages).map((m) => {
        try { return JSON.parse(m).message } catch { return m }
      })
      if (msgs.length) return stripHtml(msgs.join('\n'))
    }
  } catch { /* ignore */ }
  if (data?.exception) return stripHtml(String(data.exception).split(':').slice(1).join(':') || data.exception)
  if (status === 403) return 'Permission denied'
  if (status === 417) return 'Validation error'
  return `Request failed (${status})`
}

function extractError(data, status) {
  const raw = rawError(data, status)
  const nice = friendlyError(raw, { status, excType: data?.exc_type })
  if (nice !== raw) console.warn('[One POS] server error:', raw)
  return nice
}

async function send(url, init) {
  try {
    return await fetch(url, init)
  } catch (e) {
    console.warn('[One POS] network error:', e)
    throw new Error(NETWORK_ERROR)
  }
}

export async function call(method, args = {}) {
  const res = await send(`/api/method/${method}`, {
    method: 'POST',
    credentials: 'include',
    headers: {
      Accept: 'application/json',
      'Content-Type': 'application/json',
      'X-Frappe-CSRF-Token': csrfToken(),
    },
    body: JSON.stringify(args),
  })
  let data = {}
  try { data = await res.json() } catch { /* empty */ }
  if (res.status === 401 || (res.status === 403 && data?.exc_type === 'SessionExpired')) {
    window.location.href = `/login?redirect-to=${encodeURIComponent(location.pathname)}`
    throw new Error('Session expired')
  }
  if (!res.ok) throw new Error(extractError(data, res.status))
  return data.message
}

// multipart upload (files) to a whitelisted method
export async function upload(method, file, fields = {}) {
  const fd = new FormData()
  for (const [k, v] of Object.entries(fields)) fd.append(k, v)
  fd.append('file', file, file.name || 'upload')
  const res = await send(`/api/method/${method}`, {
    method: 'POST',
    credentials: 'include',
    headers: { Accept: 'application/json', 'X-Frappe-CSRF-Token': csrfToken() },
    body: fd,
  })
  let data = {}
  try { data = await res.json() } catch { /* empty */ }
  if (!res.ok) throw new Error(extractError(data, res.status))
  return data.message
}

export const api = {
  boot: () => call('one_pos.api.session.boot'),
  // users (manager)
  userOptions: () => call('one_pos.api.users.options'),
  users: () => call('one_pos.api.users.list_users'),
  saveUser: (data) => call('one_pos.api.users.save_user', { data }),
  setUserEnabled: (user, enabled) => call('one_pos.api.users.set_enabled', { user, enabled: enabled ? 1 : 0 }),
  sendResetLink: (user) => call('one_pos.api.users.send_reset_link', { user }),
  profile: (profile) => call('one_pos.api.session.get_profile_details', { profile }),
  // billing
  items: (a) => call('one_pos.api.pos.get_items', a),
  scan: (profile, barcode) => call('one_pos.api.pos.scan_barcode', { profile, barcode }),
  itemGroups: (profile) => call('one_pos.api.pos.get_item_groups', { profile }),
  customers: (search) => call('one_pos.api.pos.search_customers', { search }),
  createCustomer: (a) => call('one_pos.api.pos.create_customer', a),
  preview: (data) => call('one_pos.api.pos.preview_invoice', { data }),
  submit: (data) => call('one_pos.api.pos.submit_invoice', { data }),
  invoices: (a) => call('one_pos.api.pos.get_invoices', a),
  invoice: (name) => call('one_pos.api.pos.get_invoice', { name }),
  variants: (profile, template) => call('one_pos.api.pos.get_variants', { profile, template }),
  favorites: () => call('one_pos.api.pos.get_favorites'),
  toggleFavorite: (item_code) => call('one_pos.api.pos.toggle_favorite', { item_code }),
  checkCoupon: (a) => call('one_pos.api.pos.check_coupon', a),
  notifications: (profile) => call('one_pos.api.dashboard.notifications', { profile }),
  salesToday: (profile) => call('one_pos.api.dashboard.sales_today', { profile }),
  cashierHome: (profile) => call('one_pos.api.dashboard.cashier_home', { profile }),
  managerOverview: (profile) => call('one_pos.api.dashboard.manager_overview', { profile }),
  itemDetails: (profile, item_code) => call('one_pos.api.pos.get_item_details', { profile, item_code }),
  returnable: (name) => call('one_pos.api.pos.get_returnable', { name }),
  returnInvoice: (a) => call('one_pos.api.pos.return_invoice', a),
  previewReturn: (a) => call('one_pos.api.pos.preview_return', a),
  exchange: (data) => call('one_pos.api.pos.exchange', { data }),
  // settings
  getSettings: () => call('one_pos.api.settings.get_settings'),
  saveSettings: (data) => call('one_pos.api.settings.save_settings', { data }),
  expenseAccounts: (profile) => call('one_pos.api.settings.expense_accounts', { profile }),
  uploadLogo: (file, field = 'receipt_logo') => upload('one_pos.api.settings.upload_logo', file, { field }),
  // receipt design
  renderReceipt: (invoice) => call('one_pos.api.receipt.render_receipt', { invoice }),
  latestReceiptInvoice: () => call('one_pos.api.receipt.latest_invoice'),
  printFormats: () => call('one_pos.api.receipt.print_formats'),
  // backups
  listBackups: () => call('one_pos.api.backup.list_backups'),
  createBackup: (with_files) => call('one_pos.api.backup.create_backup', { with_files: with_files ? 1 : 0 }),
  deleteBackup: (stamp) => call('one_pos.api.backup.delete_backup', { stamp }),
  backupUrl: (name) => `/api/method/one_pos.api.backup.download_backup?name=${encodeURIComponent(name)}`,
  // expenses (petty cash)
  addExpense: (a, file) => (file ? upload('one_pos.api.expenses.add_expense', file, a) : call('one_pos.api.expenses.add_expense', a)),
  expenses: (a) => call('one_pos.api.expenses.list_expenses', a),
  cancelExpense: (name) => call('one_pos.api.expenses.cancel_expense', { name }),
  // shift (ERPNext POS Opening / Closing Entry)
  getShift: (profile) => call('one_pos.api.shift.get_shift', { profile }),
  openShift: (profile, balances) => call('one_pos.api.shift.open_shift', { profile, balances }),
  closingPreview: (profile) => call('one_pos.api.shift.closing_preview', { profile }),
  closeShift: (a) => call('one_pos.api.shift.close_shift', a),
  closingSummary: (name) => call('one_pos.api.shift.closing_summary', { name }),
  closings: (profile) => call('one_pos.api.shift.list_closings', { profile }),
  // items & pricing
  listItems: (a) => call('one_pos.api.items.list_items', a),
  getItem: (profile, item_code) => call('one_pos.api.items.get_item', { profile, item_code }),
  saveItem: (profile, data) => call('one_pos.api.items.save_item', { profile, data }),
  updatePrices: (profile, rows) => call('one_pos.api.items.update_prices', { profile, rows }),
  // variants
  itemAttributes: () => call('one_pos.api.items.item_attributes'),
  addAttributeValue: (attribute, value) => call('one_pos.api.items.add_attribute_value', { attribute, value }),
  templateVariants: (profile, template) => call('one_pos.api.items.template_variants', { profile, template }),
  createVariants: (profile, template, rows) => call('one_pos.api.items.create_variants', { profile, template, rows }),
  bulkPrice: (a) => call('one_pos.api.items.bulk_change_price', a),
  masters: () => call('one_pos.api.items.get_masters'),
  createItemGroup: (item_group_name) => call('one_pos.api.items.create_item_group', { item_group_name }),
  uploadImage: (item_code, file) => upload('one_pos.api.items.upload_item_image', file, { item_code }),
  removeImage: (item_code) => call('one_pos.api.items.remove_item_image', { item_code }),
  generateBarcodes: (item_codes) => call('one_pos.api.items.generate_barcodes', { item_codes }),
  newBarcode: () => call('one_pos.api.items.new_barcode'),
  labelData: (profile, item_codes) => call('one_pos.api.items.label_data', { profile, item_codes }),
  importItems: (a) => call('one_pos.api.items.import_items', a),
  // stock
  warehouses: (profile) => call('one_pos.api.stock.get_warehouses', { profile }),
  stock: (a) => call('one_pos.api.stock.stock_balance', a),
  stockSummary: (a) => call('one_pos.api.stock.stock_summary', a),
  adjustStock: (profile, data) => call('one_pos.api.stock.adjust_stock', { profile, data }),
  transferStock: (profile, data) => call('one_pos.api.stock.transfer_stock', { profile, data }),
  itemHistory: (a) => call('one_pos.api.stock.item_history', a),
  // purchase
  suppliers: (search) => call('one_pos.api.purchase.search_suppliers', { search }),
  createSupplier: (a) => call('one_pos.api.purchase.create_supplier', a),
  buyingInfo: (profile, item_code) => call('one_pos.api.purchase.item_buying_info', { profile, item_code }),
  createPurchase: (profile, data) => call('one_pos.api.purchase.create_purchase', { profile, data }),
  createPO: (profile, data) => call('one_pos.api.purchase.create_purchase_order', { profile, data }),
  listPOs: (a) => call('one_pos.api.purchase.list_purchase_orders', a),
  getPO: (profile, name) => call('one_pos.api.purchase.get_purchase_order', { profile, name }),
  receivePO: (a) => call('one_pos.api.purchase.receive_purchase_order', a),
  purchases: (a) => call('one_pos.api.purchase.list_purchases', a),
  paymentModes: (profile) => call('one_pos.api.purchase.get_payment_modes', { profile }),
  // reports
  dashboard: (a) => call('one_pos.api.reports.dashboard', a),
  itemSales: (a) => call('one_pos.api.reports.item_wise_sales', a),
  itemPurchases: (a) => call('one_pos.api.reports.item_wise_purchases', a),
  lowStock: (a) => call('one_pos.api.reports.low_stock', a),
  customerDues: (profile) => call('one_pos.api.reports.customer_dues', { profile }),
}
