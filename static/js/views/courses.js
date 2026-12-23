/* 课程与绩点 */
(function () {
  const { esc, icon, toast, modal, confirm, setBusy, empty, ringSvg, fmtDate } = UI;
  const PERIODS = { 1: '08:00', 2: '08:55', 3: '10:10', 4: '11:05', 5: '14:00', 6: '14:55', 7: '16:10', 8: '17:05', 9: '19:00', 10: '19:55' };

  function gpaPoint(score) {
    if (score >= 90) return 4.0;
    if (score >= 85) return 3.7;
    if (score >= 82) return 3.3;
    if (score >= 78) return 3.0;
    if (score >= 75) return 2.7;
    if (score >= 72) return 2.3;
    if (score >= 68) return 2.0;
    if (score >= 64) return 1.5;
    if (score >= 60) return 1.0;
    return 0;
  }

  window.Views.courses = {
    title: '课程与绩点',
    subtitle: '研究生课程、成绩与加权绩点',
    async render(el) {
      el.innerHTML = '<div class="loading"><span class="spin"></span>读取成绩…</div>';
      let grades = [], courses = [], summary = {};
      try {
        const [gs, cs, sm] = await Promise.all([API.get('/api/grades'), API.get('/api/courses'), API.get('/api/grades/summary')]);
        grades = gs; courses = cs; summary = sm;
      } catch (e) {
        el.innerHTML = '<div class="alert">加载失败：' + esc(e.message) + '</div>'; return;
      }

      el.innerHTML =
        '<div class="gpa-hero"><div class="gpa-ring">' + ringSvg((summary.gpa || 0) / 4 * 100) +
          '<div class="gpa-center"><b>' + (summary.gpa || 0).toFixed(2) + '</b><span>GPA / 4.0</span></div></div>' +
          '<div class="gpa-stats">' +
            '<div class="gpa-stat"><b>' + (summary.avg || 0).toFixed(1) + '</b><span>加权平均分</span></div>' +
            '<div class="gpa-stat"><b>' + summary.credits + '</b><span>已获学分</span></div>' +
            '<div class="gpa-stat"><b>' + summary.count + '</b><span>计入课程</span></div>' +
          '</div></div>' +
        '<div class="card" style="margin-bottom:16px"><div class="card-head"><h3>成绩明细</h3><button class="btn sm" id="g-add">' + icon('plus') + '添加成绩</button></div>' +
          '<div class="card-body"><div class="table-wrap"><table class="table"><thead><tr><th>课程</th><th>学分</th><th>成绩</th><th>绩点</th><th>计入</th><th>学期</th><th></th></tr></thead><tbody id="g-body"></tbody></table></div>' +
          '<div class="tiny muted" style="margin-top:9px">绩点规则：90+ = 4.0，85–89 = 3.7，82–84 = 3.3，78–81 = 3.0，75–77 = 2.7，72–74 = 2.3，68–71 = 2.0，64–67 = 1.5，60–63 = 1.0。可在后端 score_to_gpa 中调整。</div>' +
          '</div></div>' +
        '<div class="card" style="margin-bottom:16px"><div class="card-head"><h3>课程表</h3><button class="btn sm" id="c-add">' + icon('plus') + '添加课程</button></div>' +
          '<div class="card-body"><div class="table-wrap"><table class="table"><thead><tr><th>课程</th><th>教师</th><th>时间</th><th>周次</th><th>地点</th><th></th></tr></thead><tbody id="c-body"></tbody></table></div></div></div>' +
        '<div class="card"><div class="card-head"><h3>周课表</h3><span class="hint">按节次时间排列</span></div><div class="card-body" style="overflow:auto"><div class="schedule-grid" id="sched-grid"></div></div></div>';

      function paintGrades() {
        const body = el.querySelector('#g-body');
        body.innerHTML = grades.length ? grades.map(g =>
          '<tr><td><b style="font-size:11.5px">' + esc(g.name) + '</b></td><td>' + g.credit + '</td><td>' + g.score + '</td>' +
          '<td>' + gpaPoint(g.score).toFixed(1) + '</td><td>' + (g.included ? '<span class="pill green">计入</span>' : '<span class="pill">不计</span>') + '</td>' +
          '<td class="tiny muted">' + esc(g.term || '—') + '</td>' +
          '<td><div class="row-actions"><button class="mini-btn" data-gedit="' + esc(g.id) + '">' + icon('edit') + '</button>' +
          '<button class="mini-btn" data-gdel="' + esc(g.id) + '">' + icon('trash') + '</button></div></td></tr>').join('')
          : '<tr><td colspan="7">' + empty('cap', '还没有成绩', '添加已修课程与成绩。') + '</td></tr>';

        body.querySelectorAll('[data-gdel]').forEach(b => b.addEventListener('click', () => confirm('删除成绩', '确定删除这条成绩吗？', async () => {
          await API.del('/api/grades/' + b.dataset.gdel);
          grades = grades.filter(x => x.id !== b.dataset.gdel);
          paintGrades(); refreshSummary(); toast('已删除', 'ok');
        })));
        body.querySelectorAll('[data-gedit]').forEach(b => b.addEventListener('click', () => gradeForm(grades.find(x => x.id === b.dataset.gedit))));
      }

      function gradeForm(g) {
        modal({
          title: g ? '编辑成绩' : '添加成绩',
          body: '<div class="field"><label>课程名称 *</label><input class="input" id="gf-name" value="' + esc(g ? g.name : '') + '"></div>' +
            '<div class="field-row"><div class="field"><label>学分</label><input class="input" id="gf-credit" type="number" step="0.5" value="' + esc(g ? g.credit : 3) + '"></div>' +
            '<div class="field"><label>成绩</label><input class="input" id="gf-score" type="number" value="' + esc(g ? g.score : 90) + '"></div></div>' +
            '<div class="field-row"><div class="field"><label>学期</label><input class="input" id="gf-term" value="' + esc(g ? g.term : '研一上') + '"></div>' +
            '<div class="field"><label>是否计入</label><select class="select" id="gf-inc"><option value="1"' + (!g || g.included ? ' selected' : '') + '>计入</option><option value="0"' + (g && !g.included ? ' selected' : '') + '>不计入</option></select></div></div>',
          footer: '<button class="btn" data-close="1">取消</button><button class="btn primary" id="gf-save">保存</button>',
          onMount: (root, close) => {
            root.querySelector('#gf-save').addEventListener('click', async () => {
              const p = {
                name: root.querySelector('#gf-name').value.trim(),
                credit: Number(root.querySelector('#gf-credit').value) || 0,
                score: Number(root.querySelector('#gf-score').value) || 0,
                term: root.querySelector('#gf-term').value.trim(),
                included: root.querySelector('#gf-inc').value === '1'
              };
              if (!p.name) return toast('课程名称不能为空', 'err');
              try {
                if (g) await API.put('/api/grades/' + g.id, p);
                else await API.post('/api/grades', p);
                grades = await API.get('/api/grades');
                close(); paintGrades(); refreshSummary(); toast('成绩已保存', 'ok');
              } catch (e) { toast(e.message, 'err'); }
            });
          }
        });
      }

      function paintCourses() {
        const body = el.querySelector('#c-body');
        body.innerHTML = courses.length ? courses.map(c =>
          '<tr><td><b style="font-size:11.5px">' + esc(c.name) + '</b><div class="tiny muted">' + esc(c.kind) + '</div></td>' +
          '<td>' + esc(c.teacher || '—') + '</td><td>' + ['周一', '周二', '周三', '周四', '周五', '周六', '周日'][c.weekday - 1] + ' ' + (PERIODS[c.start_period] || '') + '–' + (PERIODS[c.end_period] || '') + '</td>' +
          '<td>' + esc(c.weeks) + '</td><td>' + esc(c.location || '—') + '</td>' +
          '<td><div class="row-actions"><button class="mini-btn" data-cedit="' + esc(c.id) + '">' + icon('edit') + '</button>' +
          '<button class="mini-btn" data-cdel="' + esc(c.id) + '">' + icon('trash') + '</button></div></td></tr>').join('')
          : '<tr><td colspan="6">' + empty('calendar', '还没有课程', '添加研究生课程或组会。') + '</td></tr>';
        body.querySelectorAll('[data-cdel]').forEach(b => b.addEventListener('click', () => confirm('删除课程', '确定删除这门课程吗？', async () => {
          await API.del('/api/courses/' + b.dataset.cdel);
          courses = courses.filter(x => x.id !== b.dataset.cdel);
          paintCourses(); paintSchedule(); toast('已删除', 'ok');
        })));
        body.querySelectorAll('[data-cedit]').forEach(b => b.addEventListener('click', () => courseForm(courses.find(x => x.id === b.dataset.cedit))));
      }

      function courseForm(c) {
        modal({
          title: c ? '编辑课程' : '添加课程',
          body: '<div class="field"><label>课程名称 *</label><input class="input" id="cf-name" value="' + esc(c ? c.name : '') + '"></div>' +
            '<div class="field-row"><div class="field"><label>教师</label><input class="input" id="cf-teacher" value="' + esc(c ? c.teacher : '') + '"></div>' +
            '<div class="field"><label>类型</label><select class="select" id="cf-kind">' + ['专业课', '公共课', '讲座', '组会', '其他'].map(k => '<option' + (c && c.kind === k ? ' selected' : '') + '>' + k + '</option>').join('') + '</select></div></div>' +
            '<div class="field-row-3"><div class="field"><label>星期</label><select class="select" id="cf-wd">' + [1, 2, 3, 4, 5, 6, 7].map(d => '<option value="' + d + '"' + (c && c.weekday === d ? ' selected' : '') + '>周' + ['一', '二', '三', '四', '五', '六', '日'][d - 1] + '</option>').join('') + '</select></div>' +
            '<div class="field"><label>开始节次</label><input class="input" id="cf-start" type="number" min="1" max="10" value="' + esc(c ? c.start_period : 1) + '"></div>' +
            '<div class="field"><label>结束节次</label><input class="input" id="cf-end" type="number" min="1" max="10" value="' + esc(c ? c.end_period : 2) + '"></div></div>' +
            '<div class="field-row"><div class="field"><label>周次</label><input class="input" id="cf-weeks" value="' + esc(c ? c.weeks : '1-16') + '"></div>' +
            '<div class="field"><label>地点</label><input class="input" id="cf-loc" value="' + esc(c ? c.location : '') + '"></div></div>',
          footer: '<button class="btn" data-close="1">取消</button><button class="btn primary" id="cf-save">保存</button>',
          onMount: (root, close) => {
            root.querySelector('#cf-save').addEventListener('click', async () => {
              const p = {
                name: root.querySelector('#cf-name').value.trim(),
                teacher: root.querySelector('#cf-teacher').value.trim(),
                kind: root.querySelector('#cf-kind').value,
                weekday: Number(root.querySelector('#cf-wd').value),
                start_period: Number(root.querySelector('#cf-start').value),
                end_period: Number(root.querySelector('#cf-end').value),
                weeks: root.querySelector('#cf-weeks').value.trim(),
                location: root.querySelector('#cf-loc').value.trim()
              };
              if (!p.name) return toast('课程名称不能为空', 'err');
              try {
                if (c) await API.put('/api/courses/' + c.id, p);
                else await API.post('/api/courses', p);
                courses = await API.get('/api/courses');
                close(); paintCourses(); paintSchedule(); toast('课程已保存', 'ok');
              } catch (e) { toast(e.message, 'err'); }
            });
          }
        });
      }

      function paintSchedule() {
        el.querySelector('#sched-grid').innerHTML = [1, 2, 3, 4, 5, 6, 7].map(wd =>
          '<div class="sg-col"><div class="sg-head">' + ['周一', '周二', '周三', '周四', '周五', '周六', '周日'][wd - 1] + '</div>' +
            courses.filter(c => c.weekday === wd).sort((a, b) => a.start_period - b.start_period).map(c =>
              '<div class="course-block ' + (c.kind === '组会' ? 'copper' : '') + '"><b>' + esc(c.name) + '</b><span>' + (PERIODS[c.start_period] || '') + ' · ' + esc(c.location || '') + '</span></div>').join('') +
          '</div>').join('');
      }

      async function refreshSummary() {
        try {
          const sm = await API.get('/api/grades/summary');
          const ring = el.querySelector('.gpa-ring');
          ring.innerHTML = ringSvg((sm.gpa || 0) / 4 * 100) + '<div class="gpa-center"><b>' + (sm.gpa || 0).toFixed(2) + '</b><span>GPA / 4.0</span></div>';
          const stats = el.querySelectorAll('.gpa-stat b');
          stats[0].textContent = (sm.avg || 0).toFixed(1);
          stats[1].textContent = sm.credits;
          stats[2].textContent = sm.count;
        } catch (e) { /* ignore */ }
      }

      el.querySelector('#g-add').addEventListener('click', () => gradeForm(null));
      el.querySelector('#c-add').addEventListener('click', () => courseForm(null));
      paintGrades(); paintCourses(); paintSchedule();
    }
  };
})();
