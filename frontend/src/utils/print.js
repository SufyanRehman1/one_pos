// Prints the receipt on screen. A custom / Print Format receipt lives in an iframe and is printed
// from there (its own CSS and @page apply); the built-in receipt uses window.print().
export async function printReceipt() {
  await new Promise((r) => setTimeout(r, 30))
  const frame = document.getElementById('receipt-frame')
  if (!frame) { window.print(); return }
  for (let i = 0; i < 80 && frame.dataset.ready !== '1'; i++) await new Promise((r) => setTimeout(r, 100))
  if (frame.dataset.ready !== '1') { window.print(); return }
  frame.contentWindow.focus()
  frame.contentWindow.print()
}
