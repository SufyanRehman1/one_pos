// Turns long ERPNext / Frappe error text into short messages a shop user understands.
// Messages One POS writes itself are already plain and pass through unchanged.

const num = (v) => {
  const n = Number(v)
  return Number.isFinite(n) ? n.toLocaleString('en-PK', { maximumFractionDigits: 3 }) : v
}

const RULES = [
  // stock
  [/([\d.,]+)\s+units? of (?:Item\s+)?([^:]+?):\s*(.+?)\s+needed in (?:Warehouse\s+)?(.+?)\s+(?:on .+?\s+)?(?:for .+?\s+)?to complete/i,
    (m) => `Not enough stock: ${m[3].trim()} is short by ${num(m[1].replace(/,/g, ''))} in ${m[4].trim()}.`],
  [/Batch\s+(\S+)\s+of Item\s+(.+?)\s+has expired/i, (m) => `Batch ${m[1]} of ${m[2]} has expired. Choose another batch.`],
  [/Serial No\s+(.+?)\s+(?:is not available|does not belong|not in stock)/i, (m) => `Serial number ${m[1]} is not available in this shop.`],

  // records that changed or are missing
  [/Document has been modified after you have opened it/i, () => 'Someone else changed this while you had it open. Reload the page and try again.'],
  [/Could not find\s+(?:Row #\d+:\s*)?([^:]+):\s*(.+)/i, (m) => `${m[1].trim()} "${m[2].trim()}" was not found. It may have been deleted or renamed.`],
  [/Duplicate entry '([^']+)'/i, (m) => `"${m[1]}" already exists.`],

  // missing values
  [/Value missing for\s+[^:]+:\s*(.+)/i, (m) => `Please fill in "${m[1].trim()}".`],
  [/Mandatory fields required in\s+[^:]+:?\s*(.+)/i, (m) => `Please fill in: ${m[1].replace(/\s+/g, ' ').trim()}.`],

  // money & accounts
  [/Credit limit has been crossed for customer\s+(.+?)\s*\(/i, (m) => `Credit limit crossed for ${m[1]}. Take the payment now or ask the manager to raise the limit.`],
  [/set default Cash or Bank account in Mode of Payment\s+(.+)/i, (m) => `Payment mode "${m[1].trim()}" has no account. Ask your admin to set it in ERPNext (Mode of Payment).`],
  [/(Books have been closed|accounting entries are frozen|Accounting Period)/i, () => 'This date is in a closed accounting period. Ask your accountant.'],
  [/Please set (?:a )?default (.+?) in Company/i, (m) => `The company has no default ${m[1]}. Ask your admin to set it in ERPNext (Company).`],

  // permissions
  [/(Insufficient Permission for|No permission for|You do not have enough permissions|Not permitted)/i,
    () => "You don't have permission to do this. Ask your manager."],
]

export function friendlyError(text, { status = 0, excType = '' } = {}) {
  const t = String(text || '').replace(/\s+/g, ' ').trim()
  if (excType === 'CSRFTokenError' || /CSRF/i.test(t)) return 'Your session has expired. Reload the page and try again.'
  if (excType === 'QueryDeadlockError' || excType === 'QueryTimeoutError' || /Deadlock found|Lock wait timeout/i.test(t)) {
    return 'The server was busy. Please try again.'
  }
  for (const [re, fmt] of RULES) {
    const m = t.match(re)
    if (m) return fmt(m)
  }
  if (!t || /^Request failed/.test(t)) {
    if (status === 502 || status === 503 || status === 504) return 'The server is not responding. It may be restarting; try again in a minute.'
    if (status >= 500) return 'The server had a problem. Please try again. If it keeps happening, tell your admin.'
    if (status === 404) return 'Not found.'
  }
  if (excType && /Error$/.test(excType) && /Traceback|File ".+", line/.test(t)) {
    return 'The server had a problem. Please try again. If it keeps happening, tell your admin.'
  }
  return t.length > 300 ? `${t.slice(0, 297)}…` : t
}

export const NETWORK_ERROR = "Can't reach the server. Check the internet connection or that the server is running."
