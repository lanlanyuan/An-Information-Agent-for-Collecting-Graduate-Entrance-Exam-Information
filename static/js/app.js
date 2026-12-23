/* 研序 · 应用外壳：路由、启动、全局搜索、专注计时 */
(function () {
  const { $, $$, esc, icon, toast, fmtDate, weekday } = UI;
  window.Views = window.Views || {};

  const App = {
    boot: null,
    view: 'overview',
    pending: null,
    cache: { papers: null, tasks: null, jobs: null },

    async start() {
      try {
        this.boot = await API.get('/api/bootstrap');
      } catch (e) {
        document.querySelector('#view-overview').innerHTML =
          '<div class="card"><div class="card-body"><div class="alert">无法连接后端：' + esc(e.message) +
          '<br>请在项目目录运行 <code>python server.py</code> 后刷新页面。</div></div></div>';
        return;
      }
      this.applyBoot();
      this.bindShell();
      this.bindSearch();
      this.initFocus();
      const hash = (location.hash || '').replace('#', '');
      this.navigate(window.Views[hash] ? hash : 'overview');
    },

    applyBoot() {
      const b = this.boot;
      document.querySelector('#profile-name').textContent = b.profile.name || '研究生';
      const sub = [b.profile.school, b.profile.major].filter(Boolean).join(' · ') || '研究生工作台';
      document.querySelector('#profile-major').textContent = sub;
      document.querySelector('#profile-avatar').textContent = (b.profile.name || '研').slice(0, 1);
      document.querySelector('#badge-papers').textContent = b.counts.papers;
      document.querySelector('#badge-tasks').textContent = b.counts.tasks;
      const on = b.feishu && b.feishu.configured;
      document.querySelector('#feishu-dot').classList.toggle('on', !!on);
      document.querySelector('#foot-feishu-dot').classList.toggle('on', !!on);
      document.querySelector('#foot-feishu-text').textContent = on ? '飞书已连接' : '飞书未连接';
      const d = new Date();
      const wd = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'][d.getDay()];
      document.querySelector('#today-chip').textContent = (d.getMonth() + 1) + '月' + d.getDate() + '日 · ' + wd;
    },

    async refreshBoot() {
      try {
        this.boot = await API.get('/api/bootstrap');
        this.applyBoot();
      } catch (e) { /* 静默 */ }
    },

    navigate(name) {
      if (!window.Views[name]) name = 'overview';
      this.view = name;
      $$('.nav-item').forEach(b => b.classList.toggle('active', b.dataset.view === name));
      $$('.view').forEach(v => v.classList.toggle('active', v.id === 'view-' + name));
      const meta = window.Views[name];
      document.querySelector('#view-title').textContent = meta.title;
      document.querySelector('#view-subtitle').textContent = meta.subtitle;
      document.title = meta.title + ' · 研序工作台';
      location.hash = name;
      const container = document.querySelector('#view-' + name);
      try {
        meta.render(container, this);
      } catch (e) {
        console.error(e);
        container.innerHTML = '<div class="card"><div class="card-body"><div class="alert">页面渲染失败：' + esc(e.message) + '</div></div></div>';
      }
      if (this.pending && meta.focus) {
        const p = this.pending;
        this.pending = null;
        setTimeout(() => meta.focus(p), 60);
      }
      document.querySelector('.main').scrollTo({ top: 0, behavior: 'smooth' });
      window.scrollTo({ top: 0, behavior: 'smooth' });
    },

    bindShell() {
      $$('.nav-item').forEach(btn => btn.addEventListener('click', () => {
        this.navigate(btn.dataset.view);
        this.closeSidebar();
      }));
      document.querySelector('#menu-btn').addEventListener('click', () => {
        document.querySelector('#sidebar').classList.add('open');
        document.querySelector('#scrim').classList.add('show');
      });
      document.querySelector('#scrim').addEventListener('click', () => this.closeSidebar());
    },

    closeSidebar() {
      document.querySelector('#sidebar').classList.remove('open');
      document.querySelector('#scrim').classList.remove('show');
    },

    bindSearch() {
      const input = document.querySelector('#global-search');
      const box = document.querySelector('#search-results');
      const run = UI.debounce(async () => {
        const q = input.value.trim().toLowerCase();
        if (!q) { box.hidden = true; return; }
        try {
          const [papers, tasks, jobs] = await Promise.all([
            this.cache.papers || API.get('/api/papers'),
            this.cache.tasks || API.get('/api/tasks'),
            this.cache.jobs || API.get('/api/jobs')
          ]);
          this.cache.papers = papers; this.cache.tasks = tasks; this.cache.jobs = jobs;
          const rows = [];
          papers.filter(p => (p.title + ' ' + p.authors + ' ' + p.venue).toLowerCase().includes(q)).slice(0, 5)
            .forEach(p => rows.push({ view: 'library', id: p.id, title: p.title, sub: '文献 · ' + (p.venue || '—') }));
          tasks.filter(t => (t.title + ' ' + (t.note || '')).toLowerCase().includes(q)).slice(0, 4)
            .forEach(t => rows.push({ view: 'planner', id: t.id, title: t.title, sub: '任务 · ' + (t.due || '未设截止') }));
          jobs.filter(j => (j.company + ' ' + j.title + ' ' + j.jd).toLowerCase().includes(q)).slice(0, 3)
            .forEach(j => rows.push({ view: 'career', id: j.id, title: j.company + ' · ' + j.title, sub: '岗位 · ' + j.status }));
          box.innerHTML = rows.length ? rows.map(r =>
            '<div class="search-row" data-view="' + r.view + '" data-id="' + esc(r.id) + '">' +
            icon(r.view === 'library' ? 'book' : r.view === 'planner' ? 'calendar' : 'brief') +
            '<div><b>' + esc(r.title) + '</b><span>' + esc(r.sub) + '</span></div></div>').join('')
            : '<div class="empty" style="padding:16px"><p>没有匹配结果</p></div>';
          box.hidden = false;
          box.querySelectorAll('.search-row').forEach(row => row.addEventListener('click', () => {
            box.hidden = true;
            input.value = '';
            this.pending = { type: row.dataset.view, id: row.dataset.id };
            this.navigate(row.dataset.view);
          }));
        } catch (e) { box.hidden = true; }
      }, 220);
      input.addEventListener('input', run);
      input.addEventListener('keydown', (e) => { if (e.key === 'Escape') box.hidden = true; });
      document.addEventListener('click', (e) => {
        if (!e.target.closest('#searchbox')) box.hidden = true;
      });
    },

    initFocus() {
      const wrap = document.querySelector('#focus-timer');
      const label = document.querySelector('#focus-time');
      const reset = document.querySelector('#focus-reset');
      let total = parseInt(localStorage.getItem('focus_total') || '25', 10) * 60;
      let left = parseInt(localStorage.getItem('focus_left') || String(total), 10);
      let endAt = parseInt(localStorage.getItem('focus_end') || '0', 10);
      let running = endAt > Date.now();
      if (running) left = Math.max(0, Math.round((endAt - Date.now()) / 1000));
      const paint = () => {
        const m = Math.floor(Math.max(0, left) / 60), s = Math.max(0, left) % 60;
        label.textContent = String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0');
        wrap.classList.toggle('running', running);
        document.querySelector('#focus-timer svg use').setAttribute('href', running ? '#i-pause' : '#i-play');
      };
      const save = () => {
        localStorage.setItem('focus_left', String(left));
        localStorage.setItem('focus_end', String(running ? endAt : 0));
        localStorage.setItem('focus_total', '25');
      };
      const tick = () => {
        if (!running) return;
        left = Math.max(0, Math.round((endAt - Date.now()) / 1000));
        paint();
        if (left <= 0) {
          running = false;
          endAt = 0;
          left = total;
          save(); paint();
          toast('专注结束，起来走动两分钟。', 'ok');
          try {
            if (window.Notification && Notification.permission === 'granted') {
              new Notification('研序 · 专注结束', { body: '这一轮 25 分钟完成了，休息一下。' });
            }
          } catch (e) { /* ignore */ }
        }
      };
      const toggle = () => {
        if (running) {
          running = false; endAt = 0;
        } else {
          if (left <= 0) left = total;
          running = true;
          endAt = Date.now() + left * 1000;
          if (window.Notification && Notification.permission === 'default') {
            try { Notification.requestPermission(); } catch (e) { /* ignore */ }
          }
        }
        save(); paint();
      };
      wrap.addEventListener('click', (e) => { if (!e.target.closest('#focus-reset')) toggle(); });
      reset.addEventListener('click', (e) => {
        e.stopPropagation();
        running = false; endAt = 0; left = total; save(); paint();
      });
      setInterval(tick, 1000);
      paint();
    }
  };

  window.App = App;
  window.addEventListener('DOMContentLoaded', () => App.start());
})();
