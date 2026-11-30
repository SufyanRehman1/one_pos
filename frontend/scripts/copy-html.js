// Copies the built index.html into the Frappe www folder so it is served at /onepos.
// The {{ csrf_token }} placeholder is rendered by Jinja (see one_pos/www/onepos.py).
import fs from 'node:fs'
import path from 'node:path'

const root = path.resolve(import.meta.dirname, '..')
const src = path.join(root, '../one_pos/public/frontend/index.html')
const dest = path.join(root, '../one_pos/www/onepos.html')
fs.copyFileSync(src, dest)
console.log('copied index.html ->', path.relative(process.cwd(), dest))
