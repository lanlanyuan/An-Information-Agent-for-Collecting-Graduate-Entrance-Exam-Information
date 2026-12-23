/* 日程与任务 */
(function () {
  const { esc, icon, fmtDate, weekday, relDay, daysUntil, statusPill, toast, modal, confirm, empty, setBusy } = UI;
  const PERIODS = { 1: '08:00', 2: '08:55', 3: '10:10', 4: '11:05', 5: '14:00', 6: '14:55', 7: '16:10', 8: '17:05', 9: '19:00', 10: '19:55' };
  const TYPES = { research: '科研', experiment: '实验', writing: '写作', meeting: '组会', career: '求职', other: '其他' };

  window.Views.planner = {
    title: '日程与任务',
    subtitle: '课程、截止日期与下一件要做的事',
    async render(el) {
      if (window.__plannerTimer) clearInterval(window.__plannerTimer);
      el.innerHTML = '<div class="loading"><span class="spin"></span>加载日程…</div>';
      let tasks = [], courses = [];
      try {
        const [ts, cs] = await Promise.all([API.get('/api/tasks'), API.get('/api/courses')]);
        tasks = ts; courses = cs;
      } catch (e) {
        el.innerHTML = '<div class="alert">加载失败：' + esc(e.message) + '</div>'; return;
      }
      let filter = 'open';

      const now = new Date();
      const monday = new Date(now.getFullYear(), now.getMonth(), now.getDate() - ((now.getDay() + 6) % 7));
      const weekDays = Array.from({ length: 7 }, (_, i) => {
        const d = new Date(monday.getFullYear(), monday.getMonth(), monday.getDate() + i);
        return { date: d, iso: d.toISOString().slice(0, 10), wd: i + 1 };
      });

      el.innerHTML =
        '<div class="week-strip">' + weekDays.map(d => {
          const isToday = d.iso === new Date().toISOString().slice(0, 10);
          const hasCourse = courses.some(c => c.weekday === d.wd);
          return '<div class="day-cell ' + (isToday ? 'today' : '') + '"><span>' + ['一', '二', '三', '四', '五', '六', '日'][d.wd - 1] + '</span><b>' + d.date.getDate() + '</b>' + (hasCourse ? '<i></i>' : '') + '</div>';
        }).join('') + '</div>' +
        '<div class="planner-layout">' +
          '<div class="card"><div class="card-head"><h3>任务清单</h3>' +
            '<div style="display:flex;gap:6px"><button class="btn sm" id="t-add">' + icon('plus') + '新增任务</button>' +
            '<button class="btn sm ghost" id="t-push">' + icon('send') + '推送今日计划</button></div></div>' +
            '<div class="card-body"><div class="tabs" id="t-filter">' +
              '<button data-f="open" class="active">进行中</button><button data-f="today">今天</button>' +
              '<button data-f="done">已完成</button><button data-f="all">全部</button></div>' +
              '<div class="task-list" id="task-list"></div>' +
            '</div></div>' +
          '<div style="display:flex;flex-direction:column;gap:14px">' +
            '<div class="next-box"><div class="nb-label">NEXT CLASS</div><b id="next-name">—</b><span id="next-meta">—</span><div class="countdown" id="next-count">--:--:--</div></div>' +
            '<div class="card"><div class="card-head"><h3>今日课程</h3><span class="hint">' + weekday(new Date().toISOString().slice(0, 10)) + '</span></div><div class="card-body"><div id="today-courses"></div></div></div>' +
            '<div class="card"><div class="card-head"><h3>飞书同步</h3></div><div class="card-body">' +
              '<p class="tiny muted" style="margin-bottom:10px">把任务同步为飞书任务，或把今日计划发到群里。</p>' +
              '<div style="display:flex;gap:7px;flex-wrap:wrap"><button class="btn sm" id="push-week">' + icon('doc') + '推送周报</button>' +
              '<button class="btn sm ghost" data-go="feishu">' + icon('gear') + '飞书设置</button></div></div></div>' +
          '</div>' +
        '</div>' +
        '<div class="card" style="margin-top:16px"><div class="card-head"><h3>本周课表</h3><span class="hint">按星期排列</span></div><div class="card-body" style="overflow:auto"><div class="week-grid" id="week-grid"></div></div></div>';

      function filtered() {
        let list = tasks.slice();
        const t = new Date().toISOString().slice(0, 10);
        if (filter === 'open') list = list.filter(x => !x.done);
        if (filter === 'done') list = list.filter(x => x.done);
        if (filter === 'today') list = list.filter(x => !x.done && x.due && x.due <= t);
        list.sort((a, b) => {
          if (a.done !== b.done) return a.done - b.done;
          if (!a.due) return 1;
          if (!b.due) return -1;
          return String(a.due).localeCompare(String(b.due));
        });
        return list;
      }

      function paintTasks() {
        const list = filtered();
        const box = el.querySelector('#task-list');
        if (!list.length) {
          box.innerHTML = empty('check', filter === 'done' ? '还没有完成的任务' : '这里空着', '添加一个具体、可完成的小任务。');
          return;
        }
        box.innerHTML = list.map(t => {
          const dn = daysUntil(t.due);
          const overdue = dn !== null && dn < 0 && !t.done;
          return '<div class="task-row ' + (t.done ? 'done' : '') + '" data-tid="' + esc(t.id) + '">' +
            '<div class="prio ' + esc(t.priority) + '"></div>' +
            '<button class="task-check ' + (t.done ? 'done' : '') + '" data-toggle="' + esc(t.id) + '">' + (t.done ? icon('check') : '') + '</button>' +
            '<div class="task-main"><b>' + esc(t.title) + '</b>' +
              '<div class="task-meta"><span class="tag">' + esc(TYPES[t.type] || t.type) + '</span>' +
                (t.due ? '<span style="color:' + (overdue ? 'var(--danger)' : 'var(--muted)') + '">' + icon('clock') + ' ' + esc(relDay(t.due)) + '</span>' : '<span>未设截止</span>') +
                (t.feishu_task_id ? '<span class="pill green">已同步飞书</span>' : '') +
              '</div>' +
              (t.note ? '<div class="tiny muted" style="margin-top:4px">' + esc(t.note) + '</div>' : '') + '</div>' +
            '<div class="task-actions">' +
              '<button class="mini-btn" data-edit="' + esc(t.id) + '" title="编辑">' + icon('edit') + '</button>' +
              '<button class="mini-btn" data-feishu="' + esc(t.id) + '" title="同步到飞书任务">' + icon('send') + '</button>' +
              '<button class="mini-btn" data-del="' + esc(t.id) + '" title="删除">' + icon('trash') + '</button>' +
            '</div></div>';
        }).join('');
        box.querySelectorAll('[data-toggle]').forEach(b => b.addEventListener('click', async () => {
          const t = tasks.find(x => x.id === b.dataset.toggle);
          const done = t.done ? 0 : 1;
          await API.put('/api/tasks/' + t.id, { done: done });
          t.done = done; paintTasks(); App.refreshBoot();
        }));
        box.querySelectorAll('[data-edit]').forEach(b => b.addEventListener('click', () => editTask(tasks.find(x => x.id === b.dataset.edit))));
        box.querySelectorAll('[data-del]').forEach(b => b.addEventListener('click', () => confirm('删除任务', '确定删除这个任务吗？', async () => {
          await API.del('/api/tasks/' + b.dataset.del);
          tasks = tasks.filter(x => x.id !== b.dataset.del);
          paintTasks(); App.refreshBoot(); toast('任务已删除', 'ok');
        })));
        box.querySelectorAll('[data-feishu]').forEach(b => b.addEventListener('click', async (e) => {
          const btn = e.currentTarget;
          try {
            const r = await API.post('/api/feishu/task', { task_id: b.dataset.feishu });
            const t = tasks.find(x => x.id === b.dataset.feishu);
            if (t) t.feishu_task_id = r.task_id || 'synced';
            paintTasks(); toast('已创建飞书任务', 'ok');
          } catch (err) { toast(err.message, 'err'); }
        }));
      }

      function editTask(t) {
        modal({
          title: t ? '编辑任务' : '新增任务',
          body: '<div class="field"><label>任务标题 *</label><input class="input" id="tf-title" value="' + esc(t ? t.title : '') + '" placeholder="例如：完成 Related Work 初稿"></div>' +
            '<div class="field-row"><div class="field"><label>类型</label><select class="select" id="tf-type">' +
              Object.keys(TYPES).map(k => '<option value="' + k + '"' + (t && t.type === k ? ' selected' : '') + '>' + TYPES[k] + '</option>').join('') + '</select></div>' +
            '<div class="field"><label>优先级</label><select class="select" id="tf-prio">' +
              [['high', '高'], ['medium', '中'], ['low', '低']].map(x => '<option value="' + x[0] + '"' + (t && t.priority === x[0] ? ' selected' : '') + '>' + x[1] + '</option>').join('') + '</select></div></div>' +
            '<div class="field"><label>截止日期</label><input class="input" type="date" id="tf-due" value="' + esc(t && t.due ? t.due : '') + '"></div>' +
            '<div class="field"><label>备注</label><textarea class="textarea" id="tf-note" rows="3">' + esc(t ? t.note : '') + '</textarea></div>',
          footer: '<button class="btn" data-close="1">取消</button><button class="btn primary" id="tf-save">保存</button>',
          onMount: (root, close) => {
            root.querySelector('#tf-save').addEventListener('click', async () => {
              const payload = {
                title: root.querySelector('#tf-title').value.trim(),
                type: root.querySelector('#tf-type').value,
                priority: root.querySelector('#tf-prio').value,
                due: root.querySelector('#tf-due').value,
                note: root.querySelector('#tf-note').value.trim()
              };
              if (!payload.title) return toast('任务标题不能为空', 'err');
              try {
                if (t) {
                  const updated = await API.put('/api/tasks/' + t.id, payload);
                  const i = tasks.findIndex(x => x.id === t.id);
                  tasks[i] = updated;
                } else {
                  await API.post('/api/tasks', payload);
                  tasks = await API.get('/api/tasks');
                }
                close(); paintTasks(); App.refreshBoot(); toast(t ? '任务已更新' : '任务已添加', 'ok');
              } catch (e) { toast(e.message, 'err'); }
            });
          }
        });
      }

      function paintCourses() {
        const today = new Date().getDay() === 0 ? 7 : new Date().getDay();
        const todays = courses.filter(c => c.weekday === today).sort((a, b) => a.start_period - b.start_period);
        el.querySelector('#today-courses').innerHTML = todays.length ? '<div class="today-courses">' + todays.map(c =>
          '<div class="tc-item"><span class="tc-time">' + (PERIODS[c.start_period] || '') + '</span><div style="flex:1"><b style="font-size:11.5px">' + esc(c.name) + '</b><div class="tiny muted">' + esc(c.location || '地点待定') + '</div></div><span class="pill">' + esc(c.kind) + '</span></div>').join('') + '</div>'
          : '<div class="empty" style="padding:16px"><p>今天没有课。</p></div>';

        el.querySelector('#week-grid').innerHTML = [1, 2, 3, 4, 5, 6, 7].map(wd =>
          '<div class="wg-col"><div class="wg-head">' + ['周一', '周二', '周三', '周四', '周五', '周六', '周日'][wd - 1] + '</div>' +
          courses.filter(c => c.weekday === wd).sort((a, b) => a.start_period - b.start_period).map(c =>
            '<div class="course-block ' + (c.kind === '组会' ? 'copper' : '') + '"><b>' + esc(c.name) + '</b><span>' + (PERIODS[c.start_period] || '') + ' ' + esc(c.location || '') + '</span></div>').join('') +
          '</div>').join('');

        const tick = () => {
          const now = new Date();
          const wd = now.getDay() === 0 ? 7 : now.getDay();
          let best = null;
          for (let offset = 0; offset < 8; offset++) {
            const day = new Date(now.getFullYear(), now.getMonth(), now.getDate() + offset);
            const d = day.getDay() === 0 ? 7 : day.getDay();
            for (const c of courses.filter(x => x.weekday === d)) {
              const hm = (PERIODS[c.start_period] || '08:00').split(':');
              const start = new Date(day.getFullYear(), day.getMonth(), day.getDate(), Number(hm[0]), Number(hm[1]));
              if (start > now && (!best || start < best.start)) best = { c, start };
            }
            if (best) break;
          }
          if (!best) {
            el.querySelector('#next-name').textContent = '暂无课程';
            el.querySelector('#next-meta').textContent = '本周课程已结束';
            el.querySelector('#next-count').textContent = '--:--:--';
            return;
          }
          const diff = Math.max(0, best.start - now);
          const h = Math.floor(diff / 3600000), m = Math.floor(diff % 3600000 / 60000), s = Math.floor(diff % 60000 / 1000);
          el.querySelector('#next-name').textContent = best.c.name;
          el.querySelector('#next-meta').textContent = (PERIODS[best.c.start_period] || '') + ' · ' + (best.c.location || '地点待定') + ' · ' + (best.c.teacher || '');
          el.querySelector('#next-count').textContent = [h, m, s].map(x => String(x).padStart(2, '0')).join(':');
        };
        tick();
        window.__plannerTimer = setInterval(tick, 1000);
      }

      el.querySelectorAll('#t-filter button').forEach(b => b.addEventListener('click', () => {
        filter = b.dataset.f;
        el.querySelectorAll('#t-filter button').forEach(x => x.classList.toggle('active', x === b));
        paintTasks();
      }));
      el.querySelector('#t-add').addEventListener('click', () => editTask(null));
      el.querySelector('#t-push').addEventListener('click', async (e) => {
        const btn = e.currentTarget;
        setBusy(btn, true, '推送中…');
        try { await API.post('/api/feishu/push', { kind: 'daily' }); toast('今日计划已推送到飞书', 'ok'); }
        catch (err) { toast(err.message, 'err'); }
        setBusy(btn, false);
      });
      el.querySelector('#push-week').addEventListener('click', async (e) => {
        const btn = e.currentTarget;
        setBusy(btn, true, '推送中…');
        try { await API.post('/api/feishu/push', { kind: 'weekly' }); toast('周报已推送到飞书', 'ok'); }
        catch (err) { toast(err.message, 'err'); }
        setBusy(btn, false);
      });
      el.querySelectorAll('[data-go]').forEach(b => b.addEventListener('click', () => App.navigate(b.dataset.go)));

      paintTasks();
      paintCourses();

      window.Views.planner.focus = (payload) => {
        const t = tasks.find(x => x.id === payload.id);
        if (!t) return;
        filter = t.done ? 'done' : 'open';
        el.querySelectorAll('#t-filter button').forEach(x => x.classList.toggle('active', x.dataset.f === filter));
        paintTasks();
        const row = el.querySelector('[data-tid="' + t.id + '"]');
        if (row) {
          row.style.boxShadow = '0 0 0 2px rgba(184,107,61,.35)';
          row.scrollIntoView({ block: 'center', behavior: 'smooth' });
          setTimeout(() => { row.style.boxShadow = ''; }, 1800);
        }
      };
    }
  };
})();
