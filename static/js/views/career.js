/* 求职面试 */
(function () {
  const { esc, icon, toast, modal, confirm, setBusy, empty, statusPill } = UI;
  const STATUS = ['感兴趣', '已投递', '面试中', '已录用', '已结束'];

  function matchRing(score) {
    const r = 36, c = 2 * Math.PI * r, off = c - c * Math.max(0, Math.min(100, score)) / 100;
    return '<svg viewBox="0 0 84 84"><circle class="ring-bg" cx="42" cy="42" r="' + r + '" fill="none" stroke-width="7"/>' +
      '<circle class="ring-fg" cx="42" cy="42" r="' + r + '" fill="none" stroke-width="7" stroke-dasharray="' + c + '" stroke-dashoffset="' + off + '"/></svg>' +
      '<div class="match-center">' + Math.round(score) + '</div>';
  }

  window.Views.career = {
    title: '求职面试',
    subtitle: '简历匹配、STAR 表达与面试练习',
    async render(el) {
      el.innerHTML = '<div class="loading"><span class="spin"></span>加载求职数据…</div>';
      let jobs = [], settings = {}, questions = [], history = [];
      try {
        const [js, st, qs, hs] = await Promise.all([
          API.get('/api/jobs'), API.get('/api/settings'), API.get('/api/career/questions'), API.get('/api/career/history')
        ]);
        jobs = js; settings = st; questions = qs; history = hs;
      } catch (e) {
        el.innerHTML = '<div class="alert">加载失败：' + esc(e.message) + '</div>'; return;
      }
      let activeJob = jobs[0] || null;
      let currentQ = questions[0] || { q: '请介绍你的研究课题。', cat: '科研' };
      let matchData = null;

      el.innerHTML =
        '<div class="card" style="margin-bottom:16px"><div class="card-head"><h3>公开岗位 · 实时匹配</h3><span class="hint" id="feed-meta">加载中…</span><button class="btn sm" id="feed-sync">' + icon('refresh') + '同步数据</button></div><div class="card-body">' +
          '<div class="feed-toolbar">' +
            '<input class="input" id="feed-q" placeholder="搜索岗位 / 公司 / 技能，如：算法、Python、数据分析" style="flex:1;min-width:220px">' +
            '<select class="select" id="feed-source"><option value="">全部来源</option></select>' +
            '<select class="select" id="feed-cat"><option value="">全部职类</option></select>' +
            '<select class="select" id="feed-city"><option value="">全部城市</option></select>' +
            '<label class="check"><input type="checkbox" id="feed-newgrad"> 应届/校招</label>' +
            '<button class="btn primary" id="feed-search">搜索</button>' +
          '</div>' +
          '<div class="tiny muted" id="feed-note" style="margin-bottom:10px">岗位来自公开数据源，保留原始链接；投递前请点原站核验，不代投。</div>' +
          '<div class="feed-grid" id="feed-list"><div class="loading"><span class="spin"></span>加载公开岗位…</div></div>' +
          '<div style="display:flex;justify-content:center;margin-top:10px"><button class="btn sm" id="feed-more" style="display:none">加载更多</button></div>' +
        '</div></div>' +
        '<div class="career-layout">' +
          '<div class="dash-col">' +
            '<div class="card"><div class="card-head"><h3>我的简历</h3><span class="hint">PDF / DOCX / TXT / MD</span></div><div class="card-body resume-box">' +
              '<div class="resume-drop" id="resume-drop"><div class="rd-ico">' + icon('upload') + '</div>' +
                '<b>拖入简历，或点击选择文件</b><span>PDF · DOCX · TXT · MD　|　最大 12MB　|　仅在本机解析</span></div>' +
              '<input type="file" id="resume-file" class="hide" accept=".pdf,.docx,.txt,.md,.markdown,.csv,.json">' +
              '<div class="tiny muted" id="resume-status" style="margin-top:8px">未上传文件，也可以直接粘贴文本。</div>' +
              '<div class="field" style="margin-top:10px"><label>简历文本（可校对）</label>' +
                '<textarea class="textarea" id="resume" placeholder="上传文件后自动填充，或粘贴简历正文：教育背景、项目经历、科研成果、技能…">' + esc(settings.resume_text || '') + '</textarea></div>' +
              '<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap"><button class="btn primary" id="save-resume">' + icon('check') + '保存简历</button>' +
              '<button class="btn sm" id="reparse">' + icon('refresh') + '重新解析</button>' +
              '<span class="tiny muted" id="resume-len">' + (settings.resume_text || '').length + ' 字</span>' +
              '<span class="tiny muted">建议 400–2500 字</span></div>' +
            '</div></div>' +
            '<div class="card" id="profile-card" style="display:none"><div class="card-head"><h3>简历画像</h3><span class="hint" id="profile-meta"></span></div><div class="card-body" id="profile-out"></div></div>' +
            '<div class="card"><div class="card-head"><h3>推荐岗位</h3><span class="hint">按当前简历排序</span></div><div class="card-body" id="rank-out"><span class="muted tiny">上传简历后显示匹配排序。</span></div></div>' +
            '<div class="card"><div class="card-head"><h3>目标岗位</h3><button class="btn sm" id="job-add">' + icon('plus') + '添加岗位</button></div><div class="card-body"><div id="job-list"></div></div></div>' +
          '</div>' +
          '<div class="dash-col">' +
            '<div class="card"><div class="card-head"><h3>匹配分析</h3><span class="hint" id="match-job">' + (activeJob ? esc(activeJob.title) : '选择岗位') + '</span></div><div class="card-body" id="match-out">' +
              '<div class="empty" style="padding:26px"><div class="empty-ico">' + icon('target') + '</div><p>在左侧选择一个岗位，运行匹配分析。</p></div>' +
            '</div></div>' +
            '<div class="card"><div class="card-head"><h3>STAR 面试练习</h3><button class="btn sm" id="q-next">换一题</button></div><div class="card-body">' +
              '<div class="question-card"><div class="q-cat" id="q-cat">' + esc(currentQ.cat) + '</div><h4 id="q-text">' + esc(currentQ.q) + '</h4>' +
                '<div class="tiny muted">按 STAR 写：情境 → 任务 → 行动 → 结果。尽量包含数字与你的具体动作。</div></div>' +
              '<div class="field" style="margin-top:12px"><textarea class="textarea" id="star-answer" rows="7" placeholder="当时…… 我的任务是…… 我具体做了…… 最终结果是……"></textarea></div>' +
              '<button class="btn primary block" id="star-go">' + icon('star') + '评分并给建议</button>' +
              '<div id="star-out"></div>' +
            '</div></div>' +
            '<div class="card"><div class="card-head"><h3>练习记录</h3></div><div class="card-body" id="history">' +
              (history.length ? history.slice(0, 6).map(h => '<div class="history-row"><span class="history-score">' + Math.round(h.score) + '</span><span style="flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + esc(h.question) + '</span><span class="tiny muted">' + esc((h.created_at || '').slice(5, 10)) + '</span></div>').join('') : '<span class="muted tiny">还没有练习记录。</span>') +
            '</div></div>' +
          '</div>' +
        '</div>';

      function nameOf(j) { return (j.company || '') + ' · ' + (j.title || ''); }

      function fileBase64(file) {
        return new Promise((resolve, reject) => {
          const reader = new FileReader();
          reader.onload = () => resolve(String(reader.result || '').split(',')[1] || '');
          reader.onerror = () => reject(new Error('读取文件失败'));
          reader.readAsDataURL(file);
        });
      }

      function setStatus(msg, kind) {
        const s = el.querySelector('#resume-status');
        s.textContent = msg;
        s.style.color = kind === 'err' ? 'var(--warn)' : (kind === 'ok' ? 'var(--brand-2)' : 'var(--muted)');
      }

      function paintProfile(p) {
        if (!p) return;
        el.querySelector('#profile-card').style.display = '';
        el.querySelector('#profile-meta').textContent = '完整度 ' + (p.completeness || 0) + '%';
        const rows = [['姓名', p.name], ['学历', p.degree], ['学校', p.school], ['专业', p.major],
          ['毕业年份', p.grad_year], ['意向城市', p.city], ['目标岗位', p.target],
          ['联系方式', p.phone || p.email]];
        let html = '<div class="profile-grid">' + rows.map(x =>
          '<div class="profile-item"><label>' + x[0] + '</label><b>' + esc(x[1] || '—') + '</b></div>').join('') + '</div>';
        if (p.skills && p.skills.length) {
          html += '<div class="dp-section"><h5>识别到的技能</h5><div class="skill-tags">' +
            p.skills.map(s => '<span class="tag green">' + esc(s) + '</span>').join('') + '</div></div>';
        }
        if (p.highlights && p.highlights.length) {
          html += '<div class="dp-section"><h5>可量化亮点</h5><ul class="star-feedback">' +
            p.highlights.map(s => '<li>' + esc(s) + '</li>').join('') + '</ul></div>';
        }
        if (p.projects && p.projects.length) {
          html += '<div class="dp-section"><h5>项目 / 科研线索</h5><ul class="star-feedback">' +
            p.projects.map(s => '<li>' + esc(s) + '</li>').join('') + '</ul></div>';
        }
        el.querySelector('#profile-out').innerHTML = html;
      }

      function paintRanks(rows) {
        const box = el.querySelector('#rank-out');
        if (!rows || !rows.length) {
          box.innerHTML = '<span class="muted tiny">还没有可匹配的岗位，先添加目标岗位。</span>';
          return;
        }
        box.innerHTML = rows.map(r =>
          '<div class="rank-row" data-rank="' + esc(r.id) + '">' +
            '<span class="rank-score">' + Math.round(r.score) + '</span>' +
            '<div class="rank-main"><b>' + esc(r.company + ' · ' + r.title) + '</b>' +
              '<span>' + (r.matched && r.matched.length ? '匹配：' + esc(r.matched.join('、')) : '暂无技能命中') + '</span></div>' +
            '<span class="tiny muted">' + esc(r.status || '') + '</span>' +
          '</div>').join('');
        box.querySelectorAll('[data-rank]').forEach(row => row.addEventListener('click', () => {
          const job = jobs.find(j => j.id === row.dataset.rank);
          if (!job) return;
          activeJob = job;
          paintJobs();
          el.querySelector('#match-job').textContent = nameOf(job);
          runMatch();
          el.querySelector('#match-out').scrollIntoView({ behavior: 'smooth', block: 'center' });
        }));
      }

      let feedOffset = 0, feedTotal = 0, feedFacets = null;
      const wait = ms => new Promise(r => setTimeout(r, ms));

      function safeUrl(u) {
        return /^https?:\/\//i.test(String(u || '')) ? u : '';
      }

      function fillFeedFacets(f) {
        if (!f) return;
        const pairs = [['#feed-source', f.bySource || [], '全部来源'], ['#feed-cat', f.byCategory || [], '全部职类'], ['#feed-city', f.byCity || [], '全部城市']];
        pairs.forEach(([sel, rows, all]) => {
          const node = el.querySelector(sel);
          const cur = node.value;
          node.innerHTML = '<option value="">' + all + '</option>' + rows.map(x =>
            '<option value="' + esc(x.name) + '">' + esc((x.label || x.name) + '（' + x.count + '）') + '</option>').join('');
          node.value = cur;
        });
      }

      function feedCard(j) {
        const url = safeUrl(j.originUrl || j.url);
        const tags = (j.matched && j.matched.length ? j.matched : (j.skills || [])).slice(0, 5);
        const reason = (j.reasons || []).slice(0, 2).join('；');
        return '<div class="feed-item">' +
          '<div class="feed-top"><div><b>' + esc(j.displayTitle || j.title) + '</b>' +
            '<div class="feed-company">' + esc(j.company) + '</div></div>' +
            '<span class="feed-score">' + j.score + '</span></div>' +
          '<div class="feed-meta">' + esc([j.location, j.salaryText, j.level].filter(Boolean).join(' · ')) + '</div>' +
          (tags.length ? '<div class="feed-tags">' + tags.map(t => '<span class="tag green">' + esc(t) + '</span>').join('') + '</div>' : '') +
          (reason ? '<div class="feed-reason">' + esc(reason) + '</div>' : '') +
          '<div class="feed-foot"><span class="feed-src">' + esc(j.sourceName || '') + (j.publishedAt ? ' · ' + esc(String(j.publishedAt).slice(0, 10)) : '') + '</span>' +
            '<div class="feed-actions">' +
              (url ? '<a class="btn sm" href="' + esc(url) + '" target="_blank" rel="noopener">原站投递</a>' : '') +
              '<button class="btn sm" data-import="' + esc(j.id) + '">' + icon('plus') + '加入清单</button>' +
              '<button class="btn ghost sm" data-detail="' + esc(j.id) + '">详情</button>' +
            '</div></div></div>';
      }

      async function loadFeed(reset) {
        if (reset) feedOffset = 0;
        const list = el.querySelector('#feed-list');
        if (!list) return;
        if (reset) list.innerHTML = '<div class="loading"><span class="spin"></span>匹配公开岗位…</div>';
        const params = {
          q: el.querySelector('#feed-q').value.trim(),
          sources: el.querySelector('#feed-source').value,
          categories: el.querySelector('#feed-cat').value,
          cities: el.querySelector('#feed-city').value,
          newgrad: el.querySelector('#feed-newgrad').checked,
          resume: el.querySelector('#resume').value,
          limit: 12, offset: feedOffset, sort: 'score'
        };
        try {
          const r = await API.post('/api/jobs/feed/query', params);
          feedFacets = r.facets;
          fillFeedFacets(r.facets);
          feedTotal = r.total;
          if (reset) list.innerHTML = '';
          if (!r.items.length) {
            list.innerHTML = '<div class="empty" style="grid-column:1/-1;padding:26px"><div class="empty-ico">' + icon('brief') + '</div><p>没有匹配的公开岗位，换个关键词或取消筛选试试。</p></div>';
          } else {
            list.insertAdjacentHTML('beforeend', r.items.map(feedCard).join(''));
          }
          feedOffset += r.items.length;
          const st = r.status || {};
          el.querySelector('#feed-meta').textContent = r.total.toLocaleString() + ' 条 · 数据 ' + String(st.fetchedAt || '').slice(0, 10);
          el.querySelector('#feed-note').textContent = params.resume.trim()
            ? '按你的简历打分排序；每条都保留来源与原始链接，投递前请原站核验。'
            : '尚未上传简历，先按应届友好度与新鲜度排序；上传后会自动按匹配度重排。';
          el.querySelector('#feed-more').style.display = feedOffset < feedTotal ? '' : 'none';
        } catch (e) {
          list.innerHTML = '<div class="alert" style="grid-column:1/-1">公开岗位加载失败：' + esc(e.message) + '</div>';
        }
      }

      async function importFeed(j, btn) {
        if (btn) setBusy(btn, true, '加入中…');
        try {
          const r = await API.post('/api/jobs/feed/import', { id: j.id });
          jobs = await API.get('/api/jobs');
          paintJobs();
          toast(r.duplicated ? '该岗位已在投递清单' : '已加入投递清单', 'ok');
          if (btn) { btn.textContent = '已加入'; btn.disabled = true; }
        } catch (e) { toast(e.message, 'err'); if (btn) setBusy(btn, false); }
      }

      function feedDetail(j) {
        const url = safeUrl(j.originUrl || j.url);
        modal({
          title: j.displayTitle || j.title, wide: true,
          body: '<div class="tiny muted" style="margin-bottom:8px">' + esc(j.company + ' · ' + (j.location || '') + (j.salaryText ? ' · ' + j.salaryText : '')) + '</div>' +
            '<div style="font-size:12px;line-height:1.85;white-space:pre-wrap;color:var(--ink-2)">' + esc(j.description || '该来源只提供标题与链接，请到原站查看完整职位描述。') + '</div>' +
            '<div class="tiny muted" style="margin-top:12px">来源：' + esc(j.sourceName || '') + ' · 抓取 ' + esc(String(j.fetchedAt || '').slice(0, 10)) + '</div>',
          footer: (url ? '<a class="btn" href="' + esc(url) + '" target="_blank" rel="noopener">打开原站</a>' : '') +
            '<button class="btn primary" id="fd-import">加入投递清单</button>',
          onMount: (root, close) => {
            root.querySelector('#fd-import').addEventListener('click', async (e) => {
              await importFeed(j, e.currentTarget);
              close();
            });
          }
        });
      }

      async function syncFeed(btn) {
        setBusy(btn, true, '同步中…');
        try {
          const r = await API.post('/api/jobs/feed/sync', {});
          if (!r.started) toast('后台已在同步，请稍候', 'ok');
          for (let i = 0; i < 120; i++) {
            await wait(2000);
            const s = await API.get('/api/jobs/feed/status');
            el.querySelector('#feed-meta').textContent = '同步中 · 当前 ' + s.total.toLocaleString() + ' 条';
            if (!s.syncing) {
              toast('公开岗位已更新：' + s.total.toLocaleString() + ' 条', 'ok');
              await loadFeed(true);
              break;
            }
          }
        } catch (e) { toast(e.message, 'err'); }
        setBusy(btn, false);
      }

      function applyParsed(r) {
        if (r.text) {
          el.querySelector('#resume').value = r.text;
          el.querySelector('#resume-len').textContent = r.text.length + ' 字';
        }
        if (r.needs_ocr) {
          setStatus((r.warnings || ['未能提取文字'])[0] + '（可接入 OCR 识别密钥）', 'err');
          toast('这份文件需要 OCR 才能识别', 'err');
          return;
        }
        paintProfile(r.profile);
        paintRanks(r.jobs);
        setStatus((r.filename || '简历') + ' · ' + r.chars + ' 字' + (r.pages ? ' · ' + r.pages + ' 页' : '') + ' · 解析完成', 'ok');
        toast('简历解析完成', 'ok');
        if (activeJob) runMatch();
        loadFeed(true);
      }

      async function uploadResume(file) {
        if (!file) return;
        if (file.size > 12 * 1024 * 1024) return toast('文件超过 12MB', 'err');
        if (!/\.(pdf|docx|txt|md|markdown|csv|json)$/i.test(file.name)) {
          return toast('请上传 PDF / DOCX / TXT / MD 文件', 'err');
        }
        setStatus('正在解析 ' + file.name + '…');
        try {
          const data = await fileBase64(file);
          const r = await API.post('/api/career/resume', { filename: file.name, data: data });
          applyParsed(r);
        } catch (e) {
          setStatus('解析失败：' + e.message, 'err');
          toast(e.message, 'err');
        }
      }

      async function parseText() {
        const text = el.querySelector('#resume').value.trim();
        if (text.length < 30) return toast('简历文本太短，先补全内容', 'err');
        setStatus('正在重新解析文本…');
        try {
          const r = await API.post('/api/career/resume', { filename: 'pasted.txt', text: text });
          applyParsed(r);
        } catch (e) {
          setStatus('解析失败：' + e.message, 'err');
          toast(e.message, 'err');
        }
      }

      function paintJobs() {
        const box = el.querySelector('#job-list');
        box.innerHTML = jobs.length ? jobs.map(j =>
          '<div class="job-card ' + (activeJob && activeJob.id === j.id ? 'active' : '') + '" data-jid="' + esc(j.id) + '">' +
            '<div style="display:flex;justify-content:space-between;gap:8px"><b>' + esc(nameOf(j)) + '</b>' + statusPill(j.status) + '</div>' +
            '<span>' + (j.match ? '上次匹配 ' + Math.round(j.match) + ' 分' : '尚未分析') + '</span>' +
            '<p>' + esc((j.jd || '').slice(0, 110)) + '</p></div>').join('')
          : empty('brief', '还没有目标岗位', '添加一个岗位 JD，开始匹配分析。');
        box.querySelectorAll('[data-jid]').forEach(card => card.addEventListener('click', () => {
          activeJob = jobs.find(j => j.id === card.dataset.jid);
          paintJobs();
          el.querySelector('#match-job').textContent = nameOf(activeJob);
          runMatch();
        }));
      }

      async function runMatch() {
        if (!activeJob) return;
        const out = el.querySelector('#match-out');
        out.innerHTML = '<div class="loading"><span class="spin"></span>分析简历与岗位…</div>';
        try {
          const r = await API.post('/api/career/match', { job_id: activeJob.id, resume: el.querySelector('#resume').value });
          matchData = r;
          const level = r.score >= 75 ? '匹配度较高' : r.score >= 50 ? '有一定匹配，需补强' : '匹配度偏低';
          out.innerHTML =
            '<div class="match-head"><div class="match-ring">' + matchRing(r.score) + '</div>' +
              '<div><b style="font-size:13px">' + level + '</b><div class="tiny muted" style="margin-top:3px">技能覆盖 ' + Math.round(r.coverage * 100) + '% · 关键词重合 ' + Math.round(r.keyword_coverage * 100) + '%</div>' +
              '<div class="tiny muted">已识别模块：' + (r.sections.join('、') || '—') + '</div></div></div>' +
            '<div class="dp-section"><h5>已具备</h5><div class="skill-tags">' +
              (r.matched.length ? r.matched.map(x => '<span class="tag green">' + esc(x) + '</span>').join('') : '<span class="muted tiny">没有命中岗位技能</span>') + '</div></div>' +
            '<div class="dp-section"><h5>岗位要求但缺失</h5><div class="skill-tags">' +
              (r.missing.length ? r.missing.map(x => '<span class="tag red">' + esc(x) + '</span>').join('') : '<span class="muted tiny">没有明显缺口</span>') + '</div></div>' +
            '<div class="dp-section"><h5>建议</h5><ul class="star-feedback">' + r.suggestions.map(s => '<li>' + esc(s) + '</li>').join('') + '</ul></div>';
        } catch (e) {
          out.innerHTML = '<div class="alert">' + esc(e.message) + '</div>';
        }
      }

      function jobForm(j) {
        modal({
          title: j ? '编辑岗位' : '添加目标岗位', wide: true,
          body: '<div class="field-row"><div class="field"><label>公司 / 单位 *</label><input class="input" id="jf-company" value="' + esc(j ? j.company : '') + '"></div>' +
            '<div class="field"><label>岗位名称 *</label><input class="input" id="jf-title" value="' + esc(j ? j.title : '') + '"></div></div>' +
            '<div class="field"><label>岗位 JD</label><textarea class="textarea" id="jf-jd" rows="9" placeholder="粘贴岗位描述：职责、要求、加分项…">' + esc(j ? j.jd : '') + '</textarea></div>' +
            '<div class="field"><label>状态</label><select class="select" id="jf-status">' + STATUS.map(s => '<option' + (j && j.status === s ? ' selected' : '') + '>' + s + '</option>').join('') + '</select></div>',
          footer: '<button class="btn" data-close="1">取消</button><button class="btn primary" id="jf-save">保存</button>',
          onMount: (root, close) => {
            root.querySelector('#jf-save').addEventListener('click', async () => {
              const p = {
                company: root.querySelector('#jf-company').value.trim(),
                title: root.querySelector('#jf-title').value.trim(),
                jd: root.querySelector('#jf-jd').value.trim(),
                status: root.querySelector('#jf-status').value
              };
              if (!p.company || !p.title) return toast('公司与岗位名称都要填', 'err');
              try {
                if (j) { await API.put('/api/jobs/' + j.id, p); jobs = await API.get('/api/jobs'); }
                else { await API.post('/api/jobs', p); jobs = await API.get('/api/jobs'); }
                close(); paintJobs(); toast('岗位已保存', 'ok');
              } catch (e) { toast(e.message, 'err'); }
            });
          }
        });
      }

      el.querySelector('#save-resume').addEventListener('click', async (e) => {
        const btn = e.currentTarget;
        setBusy(btn, true, '保存中…');
        try {
          await API.post('/api/settings', { resume_text: el.querySelector('#resume').value });
          toast('简历已保存到本地', 'ok');
          if (activeJob) runMatch();
        } catch (err) { toast(err.message, 'err'); }
        setBusy(btn, false);
      });
      el.querySelector('#resume').addEventListener('input', (e) => {
        el.querySelector('#resume-len').textContent = e.target.value.length + ' 字';
      });
      el.querySelector('#job-add').addEventListener('click', () => jobForm(null));

      const drop = el.querySelector('#resume-drop');
      const fileInput = el.querySelector('#resume-file');
      drop.addEventListener('click', () => fileInput.click());
      ['dragenter', 'dragover'].forEach(ev => drop.addEventListener(ev, (e) => {
        e.preventDefault(); drop.classList.add('hover');
      }));
      ['dragleave', 'drop'].forEach(ev => drop.addEventListener(ev, (e) => {
        e.preventDefault(); drop.classList.remove('hover');
      }));
      drop.addEventListener('drop', (e) => {
        if (e.dataTransfer.files && e.dataTransfer.files[0]) uploadResume(e.dataTransfer.files[0]);
      });
      fileInput.addEventListener('change', () => {
        if (fileInput.files && fileInput.files[0]) uploadResume(fileInput.files[0]);
        fileInput.value = '';
      });
      el.querySelector('#reparse').addEventListener('click', parseText);

      const qs = questions;
      let qIndex = 0;
      el.querySelector('#q-next').addEventListener('click', () => {
        qIndex = (qIndex + 1 + Math.floor(Math.random() * (qs.length - 1))) % qs.length;
        currentQ = qs[qIndex];
        el.querySelector('#q-cat').textContent = currentQ.cat;
        el.querySelector('#q-text').textContent = currentQ.q;
        el.querySelector('#star-answer').value = '';
        el.querySelector('#star-out').innerHTML = '';
      });
      el.querySelector('#star-go').addEventListener('click', async (e) => {
        const answer = el.querySelector('#star-answer').value.trim();
        if (!answer) return toast('先写下你的回答', 'err');
        const btn = e.currentTarget;
        setBusy(btn, true, '评分中…');
        try {
          const r = await API.post('/api/career/star', { question: currentQ.q, category: currentQ.cat, answer: answer });
          el.querySelector('#star-out').innerHTML =
            '<div class="divider"></div><div style="display:flex;align-items:center;gap:12px;margin-bottom:10px"><div class="match-ring small">' + matchRing(r.score) + '</div>' +
              '<div><b style="font-size:12.5px">' + (r.score >= 70 ? '表达已比较完整' : '还可以再补强') + '</b><div class="tiny muted">总分 ' + r.score + ' / 100</div></div></div>' +
            r.dimensions.map(d => '<div class="dimension"><div class="dimension-head"><span>' + esc(d.name) + '</span><b>' + d.score + '/' + d.max + '</b></div>' +
              '<div class="progress"><i style="width:' + Math.round(d.score / d.max * 100) + '%"></i></div>' +
              '<div class="tiny muted" style="margin-top:2px">' + esc(d.hint) + '</div></div>').join('') +
            '<div class="dp-section"><h5>反馈</h5><ul class="star-feedback">' + r.feedback.map(x => '<li>' + esc(x) + '</li>').join('') + '</ul></div>';
          toast('评分完成', 'ok');
        } catch (err) { toast(err.message, 'err'); }
        setBusy(btn, false);
      });

      el.querySelector('#feed-search').addEventListener('click', () => loadFeed(true));
      el.querySelector('#feed-q').addEventListener('keydown', (e) => { if (e.key === 'Enter') loadFeed(true); });
      ['#feed-source', '#feed-cat', '#feed-city', '#feed-newgrad'].forEach(sel =>
        el.querySelector(sel).addEventListener('change', () => loadFeed(true)));
      el.querySelector('#feed-more').addEventListener('click', () => loadFeed(false));
      el.querySelector('#feed-sync').addEventListener('click', (e) => syncFeed(e.currentTarget));
      el.querySelector('#feed-list').addEventListener('click', (e) => {
        const imp = e.target.closest('[data-import]');
        if (imp) {
          API.get('/api/jobs/feed/detail?id=' + encodeURIComponent(imp.dataset.import))
            .then(j => importFeed(j, imp)).catch(err => toast(err.message, 'err'));
          return;
        }
        const det = e.target.closest('[data-detail]');
        if (det) {
          API.get('/api/jobs/feed/detail?id=' + encodeURIComponent(det.dataset.detail))
            .then(feedDetail).catch(err => toast(err.message, 'err'));
        }
      });

      loadFeed(true);
      paintJobs();
      if (activeJob) runMatch();
    }
  };
})();
