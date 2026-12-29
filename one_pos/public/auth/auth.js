/* One POS sign-in pages: login, 2-step code, forgot password, set new password.
   Plain JS (no framework) so the page opens instantly on slow counters. */
(function () {
  'use strict'
  const $ = (s, el) => (el || document).querySelector(s)
  const $$ = (s, el) => Array.from((el || document).querySelectorAll(s))
  const cfg = window.ONEPOS_AUTH || {}

  // saved theme of the app (light / dark / system)
  try {
    const t = localStorage.getItem('one_pos_theme') || 'light'
    if (t === 'dark' || (t === 'system' && matchMedia('(prefers-color-scheme: dark)').matches)) document.documentElement.classList.add('dark')
  } catch (e) { /* private mode */ }

  const ICON = {
    err: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M12 8v4M12 16h.01"/></svg>',
    ok: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/></svg>',
    info: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/></svg>',
    eye: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/></svg>',
    eyeOff: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9.9 4.2A10 10 0 0 1 12 4c6.5 0 10 8 10 8a17 17 0 0 1-2.2 3.2M6.6 6.6A17 17 0 0 0 2 12s3.5 8 10 8a9.7 9.7 0 0 0 5.4-1.6"/><path d="M14.1 14.1a3 3 0 1 1-4.2-4.2M2 2l20 20"/></svg>',
  }

  // ---------------------------------------------------------------- helpers
  function alertBox(view, kind, html) {
    const a = $('.alert', view)
    if (!a) return
    if (!html) { a.className = 'alert'; a.innerHTML = ''; return }
    a.className = 'alert show ' + kind
    a.innerHTML = ICON[kind] + '<div>' + html + '</div>'
  }
  function esc(s) { const d = document.createElement('div'); d.textContent = s == null ? '' : String(s); return d.innerHTML }
  function busy(btn, on) { btn.disabled = on; btn.classList.toggle('busy', on) }
  function show(name) {
    $$('.view').forEach((v) => v.classList.toggle('active', v.dataset.view === name))
    const first = $('.view.active input:not([type=hidden])')
    if (first) setTimeout(() => first.focus(), 30)
  }

  // message from a Frappe error response
  function serverMessage(data) {
    if (!data) return ''
    if (data._server_messages) {
      try {
        const list = JSON.parse(data._server_messages).map((m) => { try { return JSON.parse(m).message } catch (e) { return m } })
        const txt = list.filter(Boolean).join(' ')
        if (txt) return txt.replace(/<[^>]+>/g, '')
      } catch (e) { /* not JSON */ }
    }
    if (typeof data.message === 'string') return data.message
    if (data.exception) return String(data.exception).split(':').slice(1).join(':').trim()
    return ''
  }

  async function post(method, args) {
    const headers = { Accept: 'application/json', 'Content-Type': 'application/json' }
    if (cfg.csrf) headers['X-Frappe-CSRF-Token'] = cfg.csrf
    let res
    try {
      res = await fetch('/api/method/' + method, { method: 'POST', headers, credentials: 'include', body: JSON.stringify(args || {}) })
    } catch (e) {
      const err = new Error("Can't reach the server. Check the internet / network cable and try again.")
      err.network = true
      throw err
    }
    let data = {}
    try { data = await res.json() } catch (e) { /* empty body */ }
    if (!res.ok) {
      const err = new Error(serverMessage(data) || 'Something went wrong (error ' + res.status + '). Please try again.')
      err.status = res.status
      err.data = data
      throw err
    }
    return data
  }

  // eye button on password fields + caps lock hint
  $$('.input.pw').forEach((input) => {
    const btn = input.parentElement.querySelector('.eye')
    if (btn) {
      btn.innerHTML = ICON.eye
      btn.addEventListener('click', () => {
        const hidden = input.type === 'password'
        input.type = hidden ? 'text' : 'password'
        btn.innerHTML = hidden ? ICON.eyeOff : ICON.eye
        btn.setAttribute('aria-label', hidden ? 'Hide password' : 'Show password')
        input.focus()
      })
    }
    const caps = input.closest('.field').querySelector('.caps')
    if (caps) {
      const check = (e) => { if (e.getModifierState) caps.hidden = !e.getModifierState('CapsLock') }
      input.addEventListener('keyup', check)
      input.addEventListener('keydown', check)
      input.addEventListener('blur', () => (caps.hidden = true))
    }
  })
  $$('[data-go]').forEach((a) => a.addEventListener('click', (e) => { e.preventDefault(); show(a.dataset.go) }))

  // ---------------------------------------------------------------- login
  const loginView = $('[data-view=login]')
  if (loginView) {
    const form = $('form', loginView)
    const usr = $('#usr')
    const pwd = $('#pwd')
    const btn = $('button[type=submit]', form)
    let lockTimer = null
    let tmpId = null
    try { const last = localStorage.getItem('one_pos_last_user'); if (last && !usr.value) usr.value = last } catch (e) { /* ignore */ }
    if (usr.value) setTimeout(() => pwd.focus(), 30)

    function invalid(input, on) { input.setAttribute('aria-invalid', on ? 'true' : 'false') }

    function lockedMessage(text) {
      const m = /(\d+)\s*seconds?/i.exec(text || '')
      let left = m ? parseInt(m[1], 10) : 60
      clearInterval(lockTimer)
      const paint = () => {
        const when = left > 90 ? Math.ceil(left / 60) + ' minutes' : left + ' seconds'
        alertBox(loginView, 'err', '<b>Too many wrong tries.</b> For safety this account is locked for now. Try again in ' + when + '.')
      }
      paint()
      busy(btn, true)
      btn.classList.remove('busy')
      lockTimer = setInterval(() => {
        left -= 1
        if (left <= 0) { clearInterval(lockTimer); alertBox(loginView, '', ''); btn.disabled = false; pwd.focus(); return }
        paint()
      }, 1000)
    }

    function explain(err) {
      const msg = (err.message || '').toLowerCase()
      if (err.network) return esc(err.message)
      if (msg.includes('locked')) { lockedMessage(err.message); return null }
      if (msg.includes('incomplete')) return 'Enter your email and password.'
      if (msg.includes('disabled or missing') || msg.includes('disabled')) return '<b>This account is switched off.</b> Ask your manager to turn it back on.'
      if (msg.includes('invalid login') || msg.includes('incorrect') || err.status === 401) return '<b>Email or password is wrong.</b> Check both and try again. Passwords are case sensitive.'
      if (msg.includes('not allowed to login') || msg.includes('ip')) return 'Sign-in is not allowed from this device or network. Ask your manager.'
      return esc(err.message)
    }

    async function finish(redirectHint) {
      try { localStorage.setItem('one_pos_last_user', usr.value.trim()) } catch (e) { /* ignore */ }
      let next = '/onepos'
      try {
        const r = await post('one_pos.api.auth.after_login', { redirect_to: cfg.redirectTo || '' })
        next = r.message || next
      } catch (e) { next = redirectHint || '/onepos' }
      window.location.replace(next)
    }

    form.addEventListener('submit', async (e) => {
      e.preventDefault()
      alertBox(loginView, '', '')
      const u = usr.value.trim()
      invalid(usr, !u); invalid(pwd, !pwd.value)
      if (!u || !pwd.value) {
        alertBox(loginView, 'err', !u ? 'Enter your email or username.' : 'Enter your password.')
        ;(!u ? usr : pwd).focus()
        return
      }
      busy(btn, true)
      try {
        const data = await post('login', { usr: u, pwd: pwd.value })
        if (data.verification) { // two-step verification is on for this user
          tmpId = data.tmp_id
          const v = data.verification
          $('#otp-hint').textContent = v.method === 'OTP App'
            ? 'Open your authenticator app and enter the 6-digit code for ' + (v.setup ? 'this site (scan the QR code sent to your email first).' : 'this site.')
            : (v.prompt || 'Enter the verification code we sent you.')
          show('otp')
          busy(btn, false)
          return
        }
        await finish(data.home_page)
      } catch (err) {
        busy(btn, false)
        const html = explain(err)
        const card = $('.card')
        card.classList.remove('shake'); void card.offsetWidth; card.classList.add('shake')
        if (html) {
          alertBox(loginView, 'err', html)
          if (err.status === 401) { invalid(pwd, true); pwd.select() }
        }
      }
    })
    ;[usr, pwd].forEach((i) => i.addEventListener('input', () => invalid(i, false)))

    // two-step code
    const otpView = $('[data-view=otp]')
    const otpForm = $('form', otpView)
    otpForm.addEventListener('submit', async (e) => {
      e.preventDefault()
      const code = $('#otp').value.replace(/\s+/g, '')
      const b = $('button[type=submit]', otpForm)
      alertBox(otpView, '', '')
      if (!code) { alertBox(otpView, 'err', 'Enter the code.'); return }
      busy(b, true)
      try {
        const data = await post('login', { otp: code, tmp_id: tmpId })
        await finish(data.home_page)
      } catch (err) {
        busy(b, false)
        const m = (err.message || '').toLowerCase()
        alertBox(otpView, 'err', m.includes('expired') || m.includes('login session')
          ? 'This code has expired. Go back and sign in again.'
          : m.includes('incorrect') || m.includes('invalid') || err.status === 401 ? '<b>That code is wrong.</b> Check it and try again.' : esc(err.message))
      }
    })

    // forgot password
    const fpView = $('[data-view=forgot]')
    const fpForm = $('form', fpView)
    if (fpForm) {
      fpForm.addEventListener('submit', async (e) => {
        e.preventDefault()
        const email = $('#fp-email').value.trim()
        const b = $('button[type=submit]', fpForm)
        alertBox(fpView, '', '')
        if (!/^\S+@\S+\.\S+$/.test(email)) { alertBox(fpView, 'err', 'Enter the email address of your account.'); return }
        busy(b, true)
        try {
          await post('frappe.core.doctype.user.user.reset_password', { user: email })
          alertBox(fpView, 'ok', '<b>Check your inbox.</b> If ' + esc(email) + ' has an account, a link to set a new password is on its way. It can take a few minutes; check spam too.')
          fpForm.reset()
        } catch (err) {
          alertBox(fpView, 'err', err.network ? esc(err.message) : 'We could not send the email right now. Ask your manager to set a new password for you from One POS → Users.')
        } finally { busy(b, false) }
      })
    }
    $$('[data-go=forgot]').forEach((a) => a.addEventListener('click', () => { const f = $('#fp-email'); if (f && !f.value) f.value = usr.value.includes('@') ? usr.value.trim() : '' }))
    show('login')
    if (cfg.message) alertBox(loginView, cfg.messageKind || 'info', esc(cfg.message))
  }

  // ---------------------------------------------------------------- set a new password
  const upView = $('[data-view=update]')
  if (upView) {
    const form = $('form', upView)
    const np = $('#new_password')
    const cp = $('#confirm_password')
    const op = $('#old_password')
    const segs = $$('.meter i', upView)
    const tip = $('#strength-tip')
    const btn = $('button[type=submit]', form)
    let lastCheck = null
    let timer = null
    const COLORS = ['#ef4444', '#f97316', '#eab308', '#22c55e', '#16a34a']
    const WORDS = ['Very weak', 'Weak', 'Fair', 'Good', 'Strong']

    async function strength() {
      const v = np.value
      if (!v) { segs.forEach((i) => (i.style.background = '')); tip.textContent = 'Use 8+ characters with letters, numbers and a symbol.'; tip.className = 'hint'; lastCheck = null; return }
      try {
        const r = await post('frappe.core.doctype.user.user.test_password_strength', { new_password: v, key: cfg.key || '', old_password: op ? op.value : '' })
        const res = r.message || {}
        const score = Math.max(0, Math.min(4, res.score || 0))
        const fb = res.feedback || {}
        lastCheck = fb
        segs.forEach((i, n) => (i.style.background = n <= score ? COLORS[score] : ''))
        const passed = fb.password_policy_validation_passed !== false
        const advice = [fb.warning, ...(fb.suggestions || [])].filter(Boolean).join(' ')
        tip.textContent = WORDS[score] + (passed ? '. ' : '. Not strong enough for this site. ') + (advice || '')
        tip.className = passed ? 'hint' : 'hint warn'
      } catch (e) { /* the server will check again on save */ }
    }
    np.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(strength, 250) })

    form.addEventListener('submit', async (e) => {
      e.preventDefault()
      alertBox(upView, '', '')
      if (op && !op.value) { alertBox(upView, 'err', 'Enter your current password.'); op.focus(); return }
      if (np.value.length < 6) { alertBox(upView, 'err', 'The new password is too short.'); np.focus(); return }
      if (np.value !== cp.value) { alertBox(upView, 'err', 'The two new passwords do not match.'); cp.focus(); return }
      if (op && op.value === np.value) { alertBox(upView, 'err', 'Choose a password different from the current one.'); np.focus(); return }
      if (lastCheck && lastCheck.password_policy_validation_passed === false) { alertBox(upView, 'err', 'This password is not strong enough. Add more words, numbers or symbols.'); np.focus(); return }
      busy(btn, true)
      try {
        await post('frappe.core.doctype.user.user.update_password', {
          new_password: np.value, key: cfg.key || '', old_password: op ? op.value : '', logout_all_sessions: 1,
        })
        alertBox(upView, 'ok', '<b>Password updated.</b> Opening One POS…')
        form.querySelectorAll('input,button').forEach((i) => (i.disabled = true))
        // /login sends a signed-in user on to their own dashboard
        setTimeout(() => window.location.replace('/login'), 1200)
      } catch (err) {
        busy(btn, false)
        const m = (err.message || '').toLowerCase()
        if (err.status === 410 || m.includes('expired') || m.includes('invalid link')) {
          alertBox(upView, 'err', '<b>This link has expired or was already used.</b> <a href="/login#forgot">Ask for a new link</a>.')
        } else if (m.includes('incorrect') || m.includes('old password')) {
          alertBox(upView, 'err', 'Your current password is wrong.')
        } else {
          alertBox(upView, 'err', esc(err.message))
        }
      }
    })
    show('update')
  }

  // card footer: this device's last counter, and a live online / offline status
  const station = $('#station')
  if (station) {
    let c = ''
    try { c = localStorage.getItem('one_pos_profile') || '' } catch (e) { /* ignore */ }
    if (c) station.textContent = c
    else { station.parentElement.nextElementSibling?.remove(); station.parentElement.remove() }
  }
  const net = $('#net')
  const paintNet = () => { if (!net) return; net.textContent = navigator.onLine ? 'Online' : 'Offline'; net.className = navigator.onLine ? 'net-on' : 'net-off' }
  window.addEventListener('online', paintNet); window.addEventListener('offline', paintNet); paintNet()
  // Clock in / out: sign in and go straight to the shift screen
  const clock = $('#clock-link')
  if (clock) clock.addEventListener('click', (e) => {
    e.preventDefault()
    cfg.redirectTo = '/onepos/shift'
    show('login')
    alertBox($('[data-view=login]'), 'info', 'Sign in to open or close your shift.')
  })

  if (location.hash === '#forgot' && $('[data-view=forgot]')) show('forgot')
})()
