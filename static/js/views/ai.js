/* AI 学习 · 开发者社区排行 · TRAE 专区 · 术语速查 */
(function () {
  const { esc, icon, toast, modal, setBusy } = UI;

  function notice(text) {
    return '<div class="notice"><span class="notice-dot"></span><div>' + esc(text) +
      '<b>所有数据都给出处，请再次自行核实。</b></div></div>';
  }

  function traeCard(trae) {
    return '<div class="trae-hero">' +
      '<div class="trae-head">' +
        '<div class="trae-badge">TRAE</div>' +
        '<div class="trae-title"><h2>' + esc(trae.slogan) + '</h2><p>' + esc(trae.intro) + '</p></div>' +
      '</div>' +
      '<div class="trae-forms">' + trae.forms.map(f =>
        '<div class="trae-form"><b>' + esc(f.name) + '</b><span>' + esc(f.detail) + '</span></div>').join('') + '</div>' +
      '<div class="trae-cols">' +
        '<div><h5>关键能力</h5><ul class="dot-list">' + trae.capabilities.map(c => '<li>' + esc(c) + '</li>').join('') + '</ul></div>' +
        '<div><h5>可以怎么用（使用建议，非官方承诺）</h5><ul class="dot-list">' + trae.for_students.map(c => '<li>' + esc(c) + '</li>').join('') + '</ul></div>' +
      '</div>' +
      '<div class="trae-links">' + trae.links.map(l =>
        '<a class="link-chip" href="' + esc(l.url) + '" target="_blank" rel="noopener">' + icon('link') + esc(l.label) + '</a>').join('') + '</div>' +
      '<div class="trae-note">' + esc(trae.note) + '</div>' +
    '</div>';
  }

  window.Views.ai = {
    title: 'AI 学习',
    subtitle: '学习路线、术语速查、开发者社区公开指标、TRAE 专区',
    async render(el) {
      el.innerHTML = '<div class="loading"><span class="spin"></span>加载学习路线与公开指标…</div>';
      let data, prog = { state: {}, tracks: [], overall: { total: 0, done: 0 }, notice: '' };
      try {
        data = await API.get('/api/learning/overview');
      } catch (e) {
        el.innerHTML = '<div class="alert">加载失败：' + esc(e.message) + '</div>';
        return;
      }
      try { prog = await API.get('/api/learning/progress'); } catch (e) { /* 进度失败不影响主内容 */ }

      el.innerHTML =
        notice(data.notice) +
        traeCard(data.trae) +
        '<div class="tabs" id="ai-tabs">' +
          '<button data-tab="track" class="active">AI 学习路线</button>' +
          '<button data-tab="glossary">术语速查</button>' +
          '<button data-tab="community">开发者社区与排行</button>' +
        '</div>' +
        '<div id="ai-body"></div>';

      const body = el.querySelector('#ai-body');
      const state = prog.state || {};

      function keyOf(t, it) { return t.id + '::' + it.title; }

      function pctOf(trackId) {
        const t = (prog.tracks || []).find(x => x.id === trackId);
        return t || { done: 0, total: 0, pct: 0 };
      }

      function paintTracks() {
        const done = (prog.overall || {}).done || 0;
        const total = (prog.overall || {}).total || 0;
        body.innerHTML =
          '<div class="prog-head"><div><b>我的进度</b><span class="tiny muted"> 已学完 ' + done + ' / ' + total + ' 个资源</span></div>' +
          '<span class="tiny muted">' + esc(prog.notice || '') + '</span></div>' +
          '<div class="track-grid">' + data.tracks.map(t => {
            const p = pctOf(t.id);
            return '<div class="card"><div class="card-head"><h3>' + esc(t.name) + '</h3>' +
              '<span class="hint">' + esc(t.weeks) + ' · 完成 ' + p.done + '/' + p.total + '</span></div>' +
              '<div class="card-body">' +
                '<div class="prog-bar"><i style="width:' + p.pct + '%"></i></div>' +
                '<p class="track-goal">' + esc(t.goal) + '</p>' +
                '<div class="res-list">' + t.items.map(it => {
                  const k = keyOf(t, it);
                  const st = state[k] || {};
                  return '<div class="res-item' + (st.done ? ' done' : '') + '">' +
                    '<label class="res-check" title="标记学完"><input type="checkbox" data-k="' + esc(k) + '"' +
                      (st.done ? ' checked' : '') + '><span></span></label>' +
                    '<div class="res-main"><a href="' + esc(it.url) + '" target="_blank" rel="noopener"><b>' +
                      esc(it.title) + '</b></a><span>' + esc(it.note) + '</span>' +
                      (st.note ? '<div class="res-note">' + icon('pen') + esc(st.note) + '</div>' : '') + '</div>' +
                    '<div class="res-side"><span class="pill">' + esc(it.type) + '</span>' +
                      '<button class="mini-link" data-note="' + esc(k) + '">' + (st.note ? '改笔记' : '记笔记') + '</button>' +
                      '<a class="tiny muted" href="' + esc(it.url) + '" target="_blank" rel="noopener">' + esc(it.source) + ' ↗</a></div>' +
                  '</div>';
                }).join('') + '</div>' +
              '</div></div>';
          }).join('') + '</div>' +
          '<div class="card" style="margin-top:16px"><div class="card-body tiny muted">' +
            '路线只是顺序建议，不替代课程大纲与导师意见。每个链接都指向原始页面：课程可能改版、视频可能下架，' +
            '打开后请以页面当前内容为准。进度与笔记只存本机。' +
          '</div></div>';

        body.querySelectorAll('input[data-k]').forEach(cb => cb.addEventListener('change', async () => {
          const k = cb.dataset.k;
          try {
            const r = await API.post('/api/learning/progress', { key: k, done: cb.checked });
            prog = r;
            Object.keys(state).forEach(x => delete state[x]);
            Object.assign(state, prog.state || {});
            paintTracks();
            toast(cb.checked ? '已标记学完' : '已取消标记', 'ok');
          } catch (e) {
            cb.checked = !cb.checked;
            toast(e.message, 'err');
          }
        }));

        body.querySelectorAll('[data-note]').forEach(b => b.addEventListener('click', () => {
          const k = b.dataset.note;
          const old = (state[k] || {}).note || '';
          modal({
            title: '学习笔记',
            body: '<div class="field"><label>这条资源你记了什么（只存本机）</label>' +
              '<textarea class="textarea" id="nt" rows="5" placeholder="例如：第 3 节讲清了 attention 的维度约定，回去补一遍代码">' + esc(old) + '</textarea></div>',
            footer: '<button class="btn" data-close="1">取消</button>' +
              '<button class="btn primary" id="nt-save">保存</button>' +
              (old ? '<button class="btn danger" id="nt-del">清空</button>' : ''),
            onMount: (root, close) => {
              root.querySelector('#nt-save').addEventListener('click', async () => {
                try {
                  prog = await API.post('/api/learning/progress', { key: k, note: root.querySelector('#nt').value });
                  Object.keys(state).forEach(x => delete state[x]);
                  Object.assign(state, prog.state || {});
                  close(); paintTracks();
                  toast('笔记已保存', 'ok');
                } catch (e) { toast(e.message, 'err'); }
              });
              const del = root.querySelector('#nt-del');
              if (del) del.addEventListener('click', async () => {
                try {
                  prog = await API.post('/api/learning/progress', { key: k, note: '' });
                  Object.keys(state).forEach(x => delete state[x]);
                  Object.assign(state, prog.state || {});
                  close(); paintTracks();
                  toast('已清空', 'ok');
                } catch (e) { toast(e.message, 'err'); }
              });
            }
          });
        }));
      }

      function paintGlossary() {
        const terms = data.glossary || [];
        const tags = Array.from(new Set(terms.map(t => t.tag)));
        body.innerHTML =
          '<div class="card"><div class="card-head"><h3>术语速查</h3>' +
            '<span class="hint">' + terms.length + ' 条 · 每条附论文或官方文档</span></div>' +
            '<div class="card-body">' +
              '<div class="gloss-search"><input class="input" id="gl-q" placeholder="搜术语、英文名或解释，例如：正则化 / attention / 假设检验">' +
                '<div class="gloss-tags">' + tags.map(t => '<button class="chip" data-tag="' + esc(t) + '">' + esc(t) + '</button>').join('') + '</div></div>' +
              '<div id="gl-list"></div>' +
              '<div class="tiny muted" style="margin-top:10px">' + esc(data.glossary_notice || '定义为一句话概括，细节与符号约定以所附文献与教材为准。') + '</div>' +
            '</div></div>';

        const list = body.querySelector('#gl-list');
        let tag = '';
        function paint() {
          const q = body.querySelector('#gl-q').value.trim().toLowerCase();
          const rows = terms.filter(t => (!tag || t.tag === tag) &&
            (!q || (t.term + ' ' + (t.en || '') + ' ' + t.def).toLowerCase().includes(q)));
          list.innerHTML = rows.length ? '<div class="gloss-grid">' + rows.map(t =>
            '<div class="gloss-card"><div class="gloss-top"><b>' + esc(t.term) + '</b>' +
              (t.en && t.en !== t.term ? '<span class="tiny muted">' + esc(t.en) + '</span>' : '') +
              '<span class="pill">' + esc(t.tag) + '</span></div>' +
              '<p>' + esc(t.def) + '</p>' +
              '<a class="tiny" href="' + esc(t.url) + '" target="_blank" rel="noopener">' + esc(t.source) + ' ↗</a></div>').join('') + '</div>'
            : '<div class="tiny muted" style="padding:12px 0">没有匹配的术语；换成英文名或更短的关键词试试。</div>';
        }
        body.querySelector('#gl-q').addEventListener('input', paint);
        body.querySelectorAll('[data-tag]').forEach(b => b.addEventListener('click', () => {
          tag = tag === b.dataset.tag ? '' : b.dataset.tag;
          body.querySelectorAll('[data-tag]').forEach(x => x.classList.toggle('on', x.dataset.tag === tag));
          paint();
        }));
        paint();
      }

      function paintCommunity(gh) {
        const rows = (gh.items || []).map(it =>
          '<tr class="' + (it.highlight ? 'rank-hl' : '') + '">' +
            '<td><b>' + it.rank + '</b></td>' +
            '<td><a href="' + esc(it.url) + '" target="_blank" rel="noopener"><b>' + esc(it.repo) + '</b></a>' +
              '<div class="tiny muted">' + esc(it.label || '') + (it.highlight ? ' · 本平台' : '') + '</div></td>' +
            '<td class="num">' + Number(it.stars).toLocaleString() + '</td>' +
            '<td class="num">' + Number(it.forks).toLocaleString() + '</td>' +
            '<td class="tiny muted">' + esc(it.pushed_at || '—') + '</td>' +
          '</tr>').join('');

        body.innerHTML =
          '<div class="planner-layout">' +
            '<div class="card"><div class="card-head"><h3>GitHub 公开 stars 排行</h3>' +
              '<div style="display:flex;gap:8px;align-items:center"><span class="hint">抓取于 ' + esc(gh.fetched_at || '—') +
              (gh.stale ? ' · 缓存数据' : '') + '</span><button class="btn sm" id="gh-refresh">' + icon('refresh') + '刷新</button></div></div>' +
              '<div class="card-body">' +
                (rows ? '<div class="table-wrap"><table class="table"><thead><tr><th>#</th><th>仓库</th><th>Stars</th><th>Forks</th><th>最近推送</th></tr></thead><tbody>' +
                  rows + '</tbody></table></div>' : '<div class="empty"><p>未获取到 GitHub 数据</p></div>') +
                (gh.errors && gh.errors.length ? '<div class="tiny muted" style="margin-top:10px">部分仓库抓取失败：' +
                  gh.errors.map(esc).join('；') + '</div>' : '') +
                '<div class="tiny muted" style="margin-top:10px">数据源：' +
                  '<a href="' + esc(gh.source) + '" target="_blank" rel="noopener">' + esc(gh.source) + '</a>' +
                  '（公开 REST API）。stars 只反映关注度，不代表质量或适合你的程度；TRAE Agent 是开源智能体项目，与 TRAE 客户端不是同一形态。</div>' +
              '</div></div>' +
            '<div class="card"><div class="card-head"><h3>社区入口</h3><span class="hint">只给链接，不做排名</span></div><div class="card-body">' +
              '<div class="com-list">' + data.communities.map(c =>
                '<div class="com-item"><div><a href="' + esc(c.url) + '" target="_blank" rel="noopener"><b>' + esc(c.name) + '</b></a>' +
                '<p>' + esc(c.desc) + '</p><span class="tiny muted">' + esc(c.metric) + '</span></div>' +
                (c.kind === 'ranked' ? '<span class="pill green">已抓取</span>' : '<span class="pill">外部</span>') + '</div>').join('') +
              '</div></div></div>' +
          '</div>';

        const btn = body.querySelector('#gh-refresh');
        if (btn) btn.addEventListener('click', async () => {
          setBusy(btn, true, '抓取中…');
          try {
            const fresh = await API.get('/api/learning/overview?force=1');
            data.github = fresh.github;
            paintCommunity(fresh.github);
            toast('已刷新 ' + (fresh.github.items || []).length + ' 个仓库的公开指标', 'ok');
          } catch (e) {
            toast(e.message, 'err');
            setBusy(btn, false);
          }
        });
      }

      el.querySelectorAll('#ai-tabs button').forEach(b => b.addEventListener('click', () => {
        el.querySelectorAll('#ai-tabs button').forEach(x => x.classList.toggle('active', x === b));
        const t = b.dataset.tab;
        if (t === 'track') paintTracks();
        else if (t === 'glossary') paintGlossary();
        else paintCommunity(data.github);
      }));

      paintTracks();
    }
  };
})();
