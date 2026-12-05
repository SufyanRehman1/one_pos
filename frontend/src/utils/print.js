// Receipt printing for thermal printers.
//
// The page is sized exactly to the receipt (paper width × receipt length) and the receipt starts at the
// left edge. Without this the browser uses the printer's default page (often Letter / A4): a centred
// receipt then falls outside the 58 / 80 mm print head and the printer feeds blank paper page after page.
import { useSession } from '@/stores/session'

const PX_PER_MM = 96 / 25.4
const wait = (ms) => new Promise((r) => setTimeout(r, ms))

function paperMM() {
  try { return useSession().settings?.paper_width === '58mm' ? 58 : 80 } catch { return 80 }
}

function pageCSS(widthMM, heightMM) {
  return `@page { size: ${widthMM}mm ${Math.ceil(heightMM)}mm; margin: 0; }
html, body { margin: 0 !important; padding: 0 !important; width: ${widthMM}mm !important; height: auto !important; background: #fff !important; overflow: visible !important; }`
}

// Built-in receipt / exchange receipt / Z report: copy it into a hidden frame with the app's styles and print that
async function printElement(el) {
  const width = paperMM()
  const frame = document.createElement('iframe')
  frame.setAttribute('aria-hidden', 'true')
  Object.assign(frame.style, { position: 'fixed', right: '0', bottom: '0', width: `${width}mm`, height: '10px', border: '0', opacity: '0', pointerEvents: 'none' })
  document.body.appendChild(frame)
  const doc = frame.contentDocument
  const styles = [...document.querySelectorAll('link[rel="stylesheet"], style')].map((n) => n.outerHTML).join('')
  doc.open()
  doc.write(`<!doctype html><html><head><meta charset="utf-8">${styles}
    <style>html, body { margin: 0; padding: 0; background: #fff; }
    #receipt-print { position: static !important; visibility: visible !important; width: ${width - 4}mm !important; margin: 0 0 0 2mm !important; box-shadow: none !important; }</style>
    </head><body>${el.outerHTML}</body></html>`)
  doc.close()
  await new Promise((r) => { if (doc.readyState === 'complete') r(); else frame.onload = r; setTimeout(r, 1500) })
  await Promise.all([...doc.images].map((img) => (img.complete ? null : new Promise((r) => { img.onload = img.onerror = r }))))
  await wait(50)
  const height = doc.body.scrollHeight / PX_PER_MM + 4
  const st = doc.createElement('style')
  st.textContent = `@media print { ${pageCSS(width, height)} }`
  doc.head.appendChild(st)
  frame.contentWindow.focus()
  frame.contentWindow.print()
  setTimeout(() => frame.remove(), 60000)
}

// ERPNext Print Format receipt (already in #receipt-frame): size its page the same way when it is a
// thermal-width format; A4 formats keep their own page size.
function sizeFrame(frame) {
  const doc = frame.contentDocument
  if (!doc) return
  const contentWidth = Math.max(doc.querySelector('.rcpt')?.scrollWidth || 0, doc.body.scrollWidth)
  if (contentWidth / PX_PER_MM > 100) return // not a receipt-width format
  doc.getElementById('one-pos-page')?.remove()
  const st = doc.createElement('style')
  st.id = 'one-pos-page'
  // ERPNext's print view keeps a page-high minimum height: drop it and measure the receipt itself
  const reset = '.print-format, .print-format-gutter { margin: 0 !important; padding: 0 !important; min-height: 0 !important; height: auto !important; } .action-banner { display: none !important; }'
  st.textContent = reset
  doc.head.appendChild(st)
  const rc = doc.querySelector('.rcpt') || doc.querySelector('.print-format') || doc.body
  const bottom = rc.getBoundingClientRect().bottom + (doc.defaultView?.scrollY || 0)
  st.textContent = `${reset} @media print { ${pageCSS(paperMM(), bottom / PX_PER_MM + 4)} }`
}

export async function printReceipt() {
  await wait(30)
  const frame = document.getElementById('receipt-frame')
  if (frame) {
    for (let i = 0; i < 80 && frame.dataset.ready !== '1'; i++) await wait(100)
    if (frame.dataset.ready === '1') {
      sizeFrame(frame)
      frame.contentWindow.focus()
      frame.contentWindow.print()
      return
    }
  }
  const el = document.getElementById('receipt-print')
  if (el) return printElement(el)
  window.print()
}

// Barcode labels: print only the labels, at 100 % size, from a frame whose page is exactly one label
// (roll) or an A4 sheet. Printing the whole app page instead makes the browser shrink everything to fit
// the small page, and the thin barcode bars then come out unreadable on a 203 dpi label printer.
export async function printLabels(el, size) {
  if (!el) return
  const frame = document.createElement('iframe')
  frame.setAttribute('aria-hidden', 'true')
  const w = size.sheet ? 210 : size.w
  Object.assign(frame.style, { position: 'fixed', right: '0', bottom: '0', width: `${w}mm`, height: '10px', border: '0', opacity: '0', pointerEvents: 'none' })
  document.body.appendChild(frame)
  const doc = frame.contentDocument
  const styles = [...document.querySelectorAll('link[rel="stylesheet"], style')].filter((n) => n.id !== 'label-page-style').map((n) => n.outerHTML).join('')
  const page = size.sheet
    ? '@page { size: A4; margin: 10mm 5mm; }'
    : `@page { size: ${size.w}mm ${size.h}mm; margin: 0; }`
  doc.open()
  doc.write(`<!doctype html><html><head><meta charset="utf-8">${styles}
    <style>
      ${page}
      html, body { margin: 0 !important; padding: 0 !important; background: #fff !important; }
      #labels-print { position: static !important; visibility: visible !important; padding: 0 !important; margin: 0 !important; background: #fff !important; }
      #labels-print .label-sheet { margin: 0 !important; box-shadow: none !important; outline: none !important; background: #fff !important; }
      #labels-print .lbl-retail, #labels-print .label-sheet > div { outline: none !important; }
      ${size.sheet ? '' : '#labels-print .label-sheet { width: ' + size.w + 'mm !important; height: ' + size.h + 'mm !important; overflow: hidden; break-after: page; page-break-after: always; } #labels-print .label-sheet:last-child { break-after: auto; page-break-after: auto; }'}
    </style></head><body>${el.outerHTML}</body></html>`)
  doc.close()
  await new Promise((r) => { if (doc.readyState === 'complete') r(); else frame.onload = r; setTimeout(r, 1500) })
  await wait(50)
  frame.contentWindow.focus()
  frame.contentWindow.print()
  setTimeout(() => frame.remove(), 60000)
}
