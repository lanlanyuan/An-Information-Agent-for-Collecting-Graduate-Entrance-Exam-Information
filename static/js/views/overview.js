/* 总览 */
(function () {
  const { esc, icon, fmtDate, weekday, relDay, daysUntil, statusPill, sparkBars, setBusy, toast } = UI;
  const PERIODS = { 1: '08:00', 2: '08:55', 3: '10:10', 4: '11:05', 5: '14:00', 6: '14:55', 7: '16:10', 8: '17:05', 9: '19:00', 10: '19:55' };

  function greeting() {
    const h = new Date().getHours();
    if (h < 6) return '夜深了';
    if (h < 11) return '早上好';
    if (h < 14) return '中午好';
    if (h < 18) return '下午好';
    return '晚上好';
  }

  function courseTime(c) {
    return (PERIODS[c.start_period] || '') + '–' + (PERIODS[c.end_period] || '');
  }

  window.Views.overview = {
    title: '总览',
    subtitle: '今天该做什么，一屏看清',
    async render(el) {
      el.innerHTML = '<div class="loading"><span class="spin"></span>正在整理今天…</div>';
      let d;
      try { d = await API.get('/api/dashboard'); } catch (e) {
        el.innerHTML = '<div class="alert">加载失败：' + esc(e.message) + '</div>'; return;
      }
      const name = (App.boot && App.boot.profile.name) || '同学';
      const papers = d.papers || {};
      const totalPapers = (papers.unread || 0) + (papers.reading || 0) + (papers.done || 0);
      const due = d.next_due;
      const dn = due ? daysUntil(due.due) : null;
      const donePct = d.week.total ? Math.round(d.week.done / d.week.total * 100) : 0;
      const moodLatest = d.psy.moods.length ? d.psy.moods[0].score : null;

      const timeline = [];
      d.courses_today.forEach(c => timeline.push({
        time: courseTime(c), title: c.name, sub: (c.location || '地点待定') + ' · ' + (c.teacher || '—'),
        dot: 'copper', tag: c.kind
      }));
      (d.upcoming || []).filter(t => t.due && (t.due <= d.date)).forEach(t => timeline.push({
        time: t.due < d.date ? '逾期' : '今天', title: t.title, sub: t.note || '待办任务', dot: 'gray', tag: '截止'
      }));
      timeline.sort((a, b) => String(a.time).localeCompare(String(b.time)));

      el.innerHTML =
        '<div class="hero">' +
          '<div class="hero-left">' +
            '<div class="hero-kicker">' + weekday(d.date) + ' · ' + fmtDate(d.date) + '</div>' +
            '<h2>' + greeting() + '，' + esc(name) + '。</h2>' +
            '<p>' + (due
              ? '下一个节点是「' + esc(due.title) + '」，' + esc(relDay(due.due)) + '。先把最重要的一件事推进 25 分钟。'
              : '当前没有紧迫的截止任务，适合安排一段不被打断的深度工作。') + '</p>' +
            '<div class="hero-actions">' +
              '<button class="btn primary" data-go="planner">' + icon('calendar') + '安排今天</button>' +
              '<button class="btn" data-go="library">' + icon('book') + '读一篇文献</button>' +
              '<button class="btn" id="hero-push">' + icon('send') + '推送到飞书</button>' +
            '</div>' +
          '</div>' +
          '<div class="hero-side">' +
            '<div class="hero-metric"><b>' + totalPapers + '</b><span>文献</span></div>' +
            '<div class="hero-metric"><b>' + donePct + '%</b><span>本周任务</span></div>' +
            '<div class="hero-metric"><b>' + d.psy.streak + '</b><span>连续记录</span></div>' +
          '</div>' +
        '</div>' +

        '<div class="stat-grid">' +
          '<div class="stat accent"><span class="stat-ico">' + icon('book') + '</span><span class="stat-label">文献库</span><b>' + totalPapers + '</b><span class="stat-sub">在读 ' + (papers.reading || 0) + ' · 精读 ' + (papers.done || 0) + '</span></div>' +
          '<div class="stat"><span class="stat-ico">' + icon('check') + '</span><span class="stat-label">本周任务</span><b>' + d.week.done + '/' + d.week.total + '</b><span class="stat-sub">完成率 ' + donePct + '%</span></div>' +
          '<div class="stat copper"><span class="stat-ico">' + icon('compass') + '</span><span class="stat-label">进行中的投稿</span><b>' + (d.submissions || []).length + '</b><span class="stat-sub">' + ((d.submissions || [])[0] ? esc(d.submissions[0].journal) : '暂无记录') + '</span></div>' +
          '<div class="stat"><span class="stat-ico">' + icon('heart') + '</span><span class="stat-label">最近心情</span><b>' + (moodLatest !== null ? moodLatest : '—') + '</b><span class="stat-sub">' + (d.mood_avg ? '近 7 次均分 ' + d.mood_avg : '还没有签到') + '</span></div>' +
        '</div>' +

        '<div class="dash-grid">' +
          '<div class="dash-col">' +
            '<div class="card"><div class="card-head"><h3>今日时间轴</h3><span class="hint">' + (timeline.length ? timeline.length + ' 项安排' : '空白的一天') + '</span></div>' +
              '<div class="card-body"><div class="today-list">' +
                (timeline.length ? timeline.map((x, i) =>
                  '<div class="tl-item"><div class="tl-time">' + esc(x.time) + '</div><div class="tl-dot ' + x.dot + '"></div>' +
                  '<div class="tl-main"><b>' + esc(x.title) + '</b><span>' + esc(x.sub) + '</span>' +
                  (x.tag ? '<span class="tag">' + esc(x.tag) + '</span>' : '') + '</div>' +
                  (i < timeline.length - 1 ? '<div class="tl-line"></div>' : '') + '</div>').join('')
                  : UI.empty('calendar', '今天没有固定安排', '可以从待办里挑一件最重要的事，放进时间轴。')) +
              '</div></div></div>' +

            '<div class="card"><div class="card-head"><h3>近期截止</h3><span class="hint">按时间排序</span></div><div class="card-body">' +
              '<div class="deadline-list">' +
                ((d.upcoming || []).filter(t => t.due).slice(0, 6).map(t => {
                  const dt = new Date(t.due + 'T00:00:00');
                  return '<div class="deadline" data-task="' + esc(t.id) + '">' +
                    '<div class="deadline-date"><b>' + (dt.getMonth() + 1) + '/' + dt.getDate() + '</b><span>' + weekday(t.due) + '</span></div>' +
                    '<div class="deadline-main"><b>' + esc(t.title) + '</b><span>' + esc(relDay(t.due)) + ' · ' + esc(({ high: '高优先级', medium: '中优先级', low: '低优先级' })[t.priority] || '') + '</span></div>' +
                    statusPill(t.priority) + '</div>';
                }).join('') || UI.empty('check', '没有待办截止', '所有任务都完成了，或者还没有添加任务。')) +
              '</div></div></div>' +

            '<div class="card"><div class="card-head"><h3>研究进度</h3><span class="hint">文献状态分布</span></div><div class="card-body">' +
              '<div class="spot-list">' +
                [['精读', papers.done || 0, '#2f6f5e'], ['在读', papers.reading || 0, '#b86b3d'], ['未读', papers.unread || 0, '#b9c3ba']].map(x => {
                  const pct = totalPapers ? Math.round(x[1] / totalPapers * 100) : 0;
                  return '<div class="spot"><span style="width:34px">' + x[0] + '</span><div class="progress"><i style="width:' + pct + '%;background:' + x[2] + '"></i></div><b style="width:28px;text-align:right">' + x[1] + '</b></div>';
                }).join('') +
              '</div><div class="divider"></div>' +
              '<div class="spot-list">' + ((d.submissions || []).map(s =>
                '<div class="spot"><span style="max-width:180px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + esc(s.journal) + '</span>' + statusPill(s.stage) + '</div>').join('') || '<span class="muted tiny">还没有投稿记录</span>') + '</div>' +
              '</div></div>' +
          '</div>' +

          '<div class="dash-col">' +
            '<div class="card"><div class="card-head"><h3>状态与心情</h3><span class="hint">' + (d.psy.checked_today ? '今天已签到' : '今天还没签到') + '</span></div><div class="card-body">' +
              '<div class="mood-row"><div><div class="mood-big">' + (moodLatest !== null ? moodLatest : '—') + '</div><div class="muted tiny">最近一次心情 / 10</div></div>' +
              '<div class="mood-bars">' + sparkBars(d.psy.moods.map(m => m.score)) + '</div></div>' +
              '<div class="divider"></div>' +
              '<div class="tiny muted" style="margin-bottom:6px">快速签到</div>' +
              '<div class="mood-scale">' + [2, 4, 6, 8, 10].map(v => '<button data-mood="' + v + '">' + v + '</button>').join('') + '</div>' +
              '<div class="tiny muted" style="margin-top:9px">Lv.' + d.psy.level.index + ' · ' + esc(d.psy.level.name) + '　连续 ' + d.psy.streak + ' 天</div>' +
              '</div></div>' +

            '<div class="card"><div class="card-head"><h3>飞书</h3><span class="hint">' + (d.feishu.configured ? '已配置' : '未配置') + '</span></div><div class="card-body">' +
              '<div class="feishu-strip"><div><b>' + (d.feishu.configured ? '可以把今天推给自己' : '连接后自动同步') + '</b><br><span>' +
                (d.feishu.configured ? '今日计划、截止提醒、周报' : '在「飞书中心」配置群机器人或应用凭证') + '</span></div>' +
                '<button class="btn sm ' + (d.feishu.configured ? 'primary' : '') + '" data-go="feishu">' + icon('arrow') + '进入</button></div>' +
              '</div></div>' +

            '<div class="card"><div class="card-head"><h3>快捷入口</h3></div><div class="card-body"><div class="quick-grid">' +
              '<button class="quick-card" data-go="library"><span class="q-ico">' + icon('book') + '</span><span><b>文献库</b><span>导入与精读</span></span></button>' +
              '<button class="quick-card" data-go="studio"><span class="q-ico">' + icon('pen') + '</span><span><b>论文工坊</b><span>观点碰撞</span></span></button>' +
              '<button class="quick-card" data-go="career"><span class="q-ico">' + icon('brief') + '</span><span><b>求职面试</b><span>匹配与模拟</span></span></button>' +
              '<button class="quick-card" data-go="mind"><span class="q-ico">' + icon('heart') + '</span><span><b>心理支持</b><span>先照顾自己</span></span></button>' +
              '</div></div></div>' +

            '<div class="quote-card"><p>科研不是把已知的答案背下来，而是在不确定里，仍然愿意多走一步。</p><span>今天只推进一件小事，也算数。</span></div>' +
          '</div>' +
        '</div>';

      el.querySelectorAll('[data-go]').forEach(b => b.addEventListener('click', () => App.navigate(b.dataset.go)));
      el.querySelectorAll('[data-task]').forEach(b => b.addEventListener('click', () => {
        App.pending = { type: 'planner', id: b.dataset.task };
        App.navigate('planner');
      }));
      el.querySelectorAll('[data-mood]').forEach(b => b.addEventListener('click', async () => {
        try {
          await API.post('/api/psy/checkin', { score: Number(b.dataset.mood) });
          toast('心情已记录，+6 经验', 'ok');
          window.Views.overview.render(el);
        } catch (e) { toast(e.message, 'err'); }
      }));
      const push = el.querySelector('#hero-push');
      if (push) push.addEventListener('click', async () => {
        if (!d.feishu.configured) { App.navigate('feishu'); return; }
        setBusy(push, true, '推送中…');
        try {
          await API.post('/api/feishu/push', { kind: 'daily' });
          toast('今日计划已推送到飞书', 'ok');
        } catch (e) { toast(e.message, 'err'); }
        setBusy(push, false);
      });
    }
  };
})();
