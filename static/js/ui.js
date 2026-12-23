/* 研序 · 通用 UI 工具 */
(function () {
  const $ = (sel, root) => (root || document).querySelector(sel);
  const $$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));

  function esc(s) {
    return String(s === undefined || s === null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  function icon(name, cls) {
    return '<svg class="' + (cls || '') + '"><use href="#i-' + name + '"/></svg>';
  }

  function md(text) {
    let s = esc(text || '');
    s = s.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
    s = s.replace(/`([^`]+)`/g, '<code>$1</code>');
    return s.replace(/\n/g, '<br>');
  }

  let toastTimer = 0;
  function toast(msg, type) {
    const root = $('#toast-root');
    if (!root) return;
    const el = document.createElement('div');
    el.className = 'toast ' + (type || '');
    el.textContent = msg;
    root.appendChild(el);
    setTimeout(() => {
      el.style.opacity = '0';
      el.style.transform = 'translateY(6px)';
      el.style.transition = 'all .25s';
      setTimeout(() => el.remove(), 260);
    }, 3200);
    clearTimeout(toastTimer);
  }

  function modal(opts) {
    const root = $('#modal-root');
    const mask = document.createElement('div');
    mask.className = 'modal-mask';
    const wide = opts.wide ? ' wide' : (opts.narrow ? ' narrow' : '');
    mask.innerHTML = '<div class="modal' + wide + '" role="dialog" aria-modal="true">' +
      '<div class="modal-head"><h3>' + esc(opts.title || '') + '</h3>' +
      '<button class="icon-btn" data-close="1" aria-label="关闭">' + icon('close') + '</button></div>' +
      '<div class="modal-body">' + (opts.body || '') + '</div>' +
      (opts.footer === false ? '' : '<div class="modal-foot">' +
        (opts.footer || '<button class="btn" data-close="1">关闭</button>') + '</div>') +
      '</div>';
    root.appendChild(mask);
    const close = () => {
      mask.style.opacity = '0';
      mask.style.transition = 'opacity .16s';
      setTimeout(() => mask.remove(), 170);
    };
    mask.addEventListener('click', (e) => {
      if (e.target === mask || e.target.closest('[data-close]')) close();
    });
    const onKey = (e) => {
      if (e.key === 'Escape') { document.removeEventListener('keydown', onKey); close(); }
    };
    document.addEventListener('keydown', onKey);
    if (typeof opts.onMount === 'function') opts.onMount(mask, close);
    const focusable = mask.querySelector('input,textarea,select,button.btn.primary');
    if (focusable) setTimeout(() => focusable.focus(), 60);
    return { el: mask, close: close };
  }

  function confirmDialog(title, text, onOk) {
    modal({
      title: title,
      narrow: true,
      body: '<p style="font-size:12.5px;line-height:1.8;color:var(--ink-2)">' + esc(text) + '</p>',
      footer: '<button class="btn" data-close="1">取消</button><button class="btn primary" id="ok-btn">确定</button>',
      onMount: (root, close) => {
        root.querySelector('#ok-btn').addEventListener('click', async () => {
          close();
          try { await onOk(); } catch (e) { toast(e.message, 'err'); }
        });
      }
    });
  }

  function fmtDate(d) {
    if (!d) return '—';
    const s = String(d).slice(0, 10);
    const m = s.match(/^(\d{4})-(\d{2})-(\d{2})$/);
    if (!m) return s;
    return parseInt(m[2], 10) + '月' + parseInt(m[3], 10) + '日';
  }

  function weekday(d) {
    const s = String(d || '').slice(0, 10);
    const dt = s ? new Date(s + 'T00:00:00') : new Date();
    return ['周日', '周一', '周二', '周三', '周四', '周五', '周六'][dt.getDay()];
  }

  function daysUntil(d) {
    if (!d) return null;
    const s = String(d).slice(0, 10);
    const t = new Date(s + 'T00:00:00');
    if (isNaN(t)) return null;
    const now = new Date();
    const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    return Math.round((t - today) / 86400000);
  }

  function relDay(d) {
    const n = daysUntil(d);
    if (n === null) return '未设截止';
    if (n < 0) return '已逾期 ' + Math.abs(n) + ' 天';
    if (n === 0) return '今天';
    if (n === 1) return '明天';
    if (n <= 7) return n + ' 天后';
    return fmtDate(d);
  }

  function statusPill(status) {
    const map = {
      unread: ['未读', 'gray'], reading: ['在读', 'copper'], done: ['精读', 'green'],
      high: ['高', 'red'], medium: ['中', 'warn'], low: ['低', 'green'],
      '感兴趣': ['感兴趣', 'blue'], '已投递': ['已投递', 'copper'], '面试中': ['面试中', 'violet'],
      '已录用': ['已录用', 'green'], '已结束': ['已结束', 'gray'],
      '准备中': ['准备中', 'gray'], '已投稿': ['已投稿', 'blue'], '外审': ['外审', 'copper'],
      '返修': ['返修', 'warn'], '录用': ['录用', 'green'], '拒稿': ['拒稿', 'red']
    };
    const x = map[status] || [status || '—', 'gray'];
    return '<span class="pill ' + x[1] + '">' + esc(x[0]) + '</span>';
  }

  function empty(iconName, title, text) {
    return '<div class="empty"><div class="empty-ico">' + icon(iconName || 'doc') + '</div>' +
      '<b style="font-size:13px">' + esc(title) + '</b><p>' + esc(text || '') + '</p></div>';
  }

  function setBusy(btn, busy, label) {
    if (!btn) return;
    if (busy) {
      btn.dataset.old = btn.innerHTML;
      btn.disabled = true;
      btn.innerHTML = '<span class="spin"></span>' + (label || '处理中…');
    } else {
      btn.disabled = false;
      if (btn.dataset.old) btn.innerHTML = btn.dataset.old;
    }
  }

  function debounce(fn, wait) {
    let t;
    return function () {
      const args = arguments, ctx = this;
      clearTimeout(t);
      t = setTimeout(() => fn.apply(ctx, args), wait || 220);
    };
  }

  function sparkBars(values, max) {
    const arr = (values || []).slice(-14);
    const m = max || 10;
    if (!arr.length) return '<div class="muted tiny">还没有记录</div>';
    return arr.map((v, i) => {
      const h = Math.max(4, Math.round((Number(v) / m) * 46));
      return '<i style="height:' + h + 'px" class="' + (i === arr.length - 1 ? 'today' : '') + '"></i>';
    }).join('');
  }

  function ringSvg(percent, size) {
    const r = 52, c = 2 * Math.PI * r;
    const p = Math.max(0, Math.min(100, Number(percent) || 0));
    const off = c - (c * p / 100);
    return '<svg viewBox="0 0 132 132"><circle class="ring-bg" cx="66" cy="66" r="' + r + '" fill="none" stroke-width="10"/>' +
      '<circle class="ring-fg" cx="66" cy="66" r="' + r + '" fill="none" stroke-width="10" stroke-dasharray="' + c + '" stroke-dashoffset="' + off + '"/></svg>';
  }

  window.UI = {
    $, $$, esc, icon, md, toast, modal, confirm: confirmDialog,
    fmtDate, weekday, daysUntil, relDay, statusPill, empty, setBusy, debounce,
    sparkBars, ringSvg
  };
})();
