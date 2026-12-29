/* موتور زمان‌بندی داخل صفحه‌ی پنل (قبل از اسکریپت‌های خود صفحه تزریق می‌شود).
 *
 * - انتظار دو مرحله‌ای: setTimeout تا ~SPIN_MS قبل از هدف، سپس busy-wait روی performance.now.
 * - کلیک واقعی روی دکمه‌ی ارسال (حالت واقعی) یا فقط ثبت زمان (حالت آزمایشی).
 * - ثبت زمان‌ها با ساعت سیستم (Date.now هم‌لنگر با performance.now).
 * - هیچ هدر، کوکی یا توکنی خوانده/ثبت نمی‌شود؛ فقط آدرس بدون query، وضعیت و بدنه‌ی پاسخ سفارش.
 */
(() => {
  if (window.top !== window || window.__sk) return;
  const S = window.__sk = {
    cfg: null, state: 'idle', abort: false, abortReason: null, i: 0, pending: 0,
    clicks: [], responses: [], cur: null, timer: null, ui: null, btn: null, prepared: -1, base: 0,
  };
  const anchor = () => {                       // هم‌لنگرسازی دقیق Date.now با performance.now
    const d = Date.now(); while (Date.now() === d) { /* تا تیک بعدی */ }
    S.base = Date.now() - performance.now();
  };
  anchor();
  const now = () => S.base + performance.now();
  S.now = now;

  const getPath = (o, p) => String(p).split('.').reduce((a, k) => (a == null ? undefined : a[k]), o);
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

  function checkReject(r) {
    if (r.error) return 'network_error';
    if (r.status === 401 || r.status === 403) return 'logged_out_http_' + r.status;
    if (r.status === 429) return 'rate_limited_429';
    if (r.status < 200 || r.status >= 300) return 'http_' + r.status;
    const rules = (S.cfg && S.cfg.rejection) || {};
    let j = null; try { j = JSON.parse(r.body_full); } catch (e) { /* بدنه JSON نیست */ }
    if (j !== null) {
      for (const rule of (rules.json_paths || [])) {
        const v = getPath(j, rule.path);
        if ((rule.bad_values || []).some(b => same(b, v))) return 'rejected:' + rule.path;
      }
    }
    for (const s of (rules.body_contains || [])) if (s && r.body_full.includes(s)) return 'rejected:text';
    return null;
  }

  function loggedOut() {
    const lo = (S.cfg && S.cfg.loggedOut) || {};
    for (const u of (lo.url_contains || [])) if (u && location.href.includes(u)) return 'logged_out_url';
    try { if (lo.selector && document.querySelector(lo.selector)) return 'logged_out_selector'; } catch (e) { /* selector نامعتبر */ }
    return null;
  }

  function abort(reason) {
    if (!S.abort) { S.abort = true; S.abortReason = reason; }
    if (S.timer) { clearTimeout(S.timer); S.timer = null; }
    if (S.state !== 'finished') S.state = 'aborted';
  }
  S.stop = (reason) => abort(reason || 'user_stop');

  /* ---------- ردیابی درخواست‌های سفارش (fetch و XHR) ---------- */
  function track(url, method) {
    const c = S.cfg;
    if (!c || !c.live || !c.pattern || S.state === 'idle') return null;
    if (String(method || 'GET').toUpperCase() !== 'POST') return null;
    let u = String(url); if (!u.includes(c.pattern)) return null;
    const rec = { seq: S.cur ? S.cur.seq : 0, url: u.split('?')[0].split('#')[0], t_req_start: now() };
    S.pending++;
    return rec;
  }
  function done(rec, status, body, error) {
    rec.t_end = now(); rec.status = status; rec.error = error || null;
    rec.body_full = String(body || '').slice(0, 20000);
    S.pending = Math.max(0, S.pending - 1);
    const rj = checkReject(rec);
    if (rj) { rec.reject = rj; abort(rj); }
    S.responses.push(rec);
  }

  const origFetch = window.fetch;
  if (origFetch) {
    window.fetch = function (input, init) {
      const url = typeof input === 'string' ? input : (input && input.url) || String(input);
      const method = (init && init.method) || (input && input.method) || 'GET';
      const rec = track(url, method);
      const p = origFetch.apply(this, arguments);
      if (!rec) return p;
      return p.then(async (r) => {
        rec.t_head = now();
        let body = ''; try { body = await r.clone().text(); } catch (e) { /* بدنه خوانده نشد */ }
        done(rec, r.status, body, null);
        return r;
      }, (e) => { done(rec, 0, '', 'network_error'); throw e; });
    };
  }
  const XO = XMLHttpRequest.prototype.open, XS = XMLHttpRequest.prototype.send;
  XMLHttpRequest.prototype.open = function (m, u) { this.__sk_m = m; this.__sk_u = u; return XO.apply(this, arguments); };
  XMLHttpRequest.prototype.send = function () {
    const rec = track(this.__sk_u, this.__sk_m);
    if (rec) {
      this.addEventListener('readystatechange', () => { if (this.readyState === 2) rec.t_head = now(); });
      this.addEventListener('loadend', () => {
        let body = ''; try { body = (!this.responseType || this.responseType === 'text') ? this.responseText : JSON.stringify(this.response); } catch (e) { /* ignore */ }
        done(rec, this.status, body, this.status === 0 ? 'network_error' : null);
      });
    }
    return XS.apply(this, arguments);
  };

  /* ---------- دکمه‌ی توقف فوری روی صفحه ---------- */
  function showOverlay() {
    if (S.ui || !S.cfg.overlay) return;
    const b = document.createElement('button');
    b.textContent = '⛔ توقف فوری ربات';
    b.setAttribute('style', 'position:fixed;left:12px;bottom:12px;z-index:2147483647;background:#c62828;color:#fff;' +
      'border:0;border-radius:8px;padding:10px 16px;font:600 14px Tahoma,sans-serif;cursor:pointer;box-shadow:0 2px 8px #0006');
    b.addEventListener('click', (e) => { e.stopPropagation(); abort('overlay_stop'); });
    (document.body || document.documentElement).appendChild(b);
    S.ui = b;
  }
  function hideOverlay() { if (S.ui) { S.ui.remove(); S.ui = null; } }

  /* ---------- زمان‌بندی ---------- */
  function confirmLater(rec) {
    const t0 = now();
    (function poll() {
      if (S.abort) return;
      let el = null; try { el = document.querySelector(S.cfg.confirm); } catch (e) { /* ignore */ }
      if (el && !el.disabled && el.offsetParent !== null) { rec.t_confirm = now(); el.click(); return; }
      if (now() - t0 > 1500) { rec.confirm_timeout = true; abort('confirm_not_found'); return; }
      setTimeout(poll, 2);
    })();
  }

  function prepare() {                         // قبل از busy-wait: همه‌ی بررسی‌های کند
    const lo = loggedOut(); if (lo) { abort(lo); return false; }
    let btn = null; try { btn = document.querySelector(S.cfg.submit); } catch (e) { /* ignore */ }
    if (!btn || btn.disabled) { abort('submit_unavailable'); return false; }
    S.btn = btn; S.prepared = S.i; return true;
  }

  function fire(i, target) {
    const t = now();
    const rec = { seq: i + 1, target_sys: target, t_fire: t, live: S.cfg.live };
    S.cur = rec; S.clicks.push(rec);
    if (!S.cfg.live) { rec.dry = true; rec.t_after = now(); return; }
    S.btn.click();
    rec.t_after = now();
    if (S.cfg.confirm) confirmLater(rec);
  }

  function tick() {
    S.timer = null;
    if (S.abort || S.state !== 'running') return;
    const c = S.cfg, target = c.targets[S.i];
    const wait = target - now();
    if (wait > c.spinMs + 5) { S.timer = setTimeout(tick, Math.min(wait - c.spinMs - 2, 250)); return; }
    if (S.prepared !== S.i && !prepare()) return;
    while (now() < target) { /* busy-wait */ }
    if (now() - target > c.maxLateMs) { abort('missed_deadline'); return; }
    if (S.abort) return;
    fire(S.i, target);
    S.i++;
    if (S.i >= c.targets.length) { S.state = 'finished'; hideOverlay(); return; }
    S.timer = setTimeout(tick, 0);
  }

  S.arm = (cfg) => {
    if (S.state === 'running') throw new Error('already armed');
    S.cfg = cfg; S.abort = false; S.abortReason = null; S.i = 0; S.pending = 0; S.prepared = -1;
    S.clicks = []; S.responses = []; S.cur = null; S.btn = null;
    anchor();
    S.state = 'running';
    showOverlay();
    tick();
    return true;
  };
  S.cleanup = () => { hideOverlay(); if (S.timer) { clearTimeout(S.timer); S.timer = null; } S.state = 'idle'; S.cfg = null; };

  S.snapshot = () => ({
    state: S.state, abort: S.abort, abortReason: S.abortReason, i: S.i,
    total: S.cfg ? S.cfg.targets.length : 0, pending: S.pending, now: now(),
    clicks: S.clicks.map(c => Object.assign({}, c)),
    responses: S.responses.map(r => { const o = Object.assign({}, r); o.body = (r.body_full || '').slice(0, 2000); delete o.body_full; return o; }),
  });
})();
