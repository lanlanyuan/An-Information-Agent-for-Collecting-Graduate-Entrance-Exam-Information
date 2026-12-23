/* 教材知识库：导入教材 → 问答式检索（RAG）→ 跨教材对比 → 概念图谱 → 期刊入口 */
(function () {
  const { esc, icon, toast, modal, confirm, setBusy, empty } = UI;

  const HIST_KEY = 'kb_search_history';

  function safeSnippet(s) {
    return String(s || '').split(/(<mark>|<\/mark>)/).map(p =>
      (p === '<mark>' || p === '</mark>') ? p : esc(p)).join('');
  }

  function fmtSize(n) {
    n = Number(n || 0);
    if (n > 1e6) return (n / 1e6).toFixed(1) + 'M 字符';
    if (n > 1e3) return (n / 1e3).toFixed(0) + 'K 字符';
    return n + ' 字符';
  }

  function loadHist() {
    try {
      const v = JSON.parse(localStorage.getItem(HIST_KEY) || '[]');
      return Array.isArray(v) ? v.slice(0, 8) : [];
    } catch (e) { return []; }
  }

  function saveHist(q) {
    const list = loadHist().filter(x => x !== q);
    list.unshift(q);
    try { localStorage.setItem(HIST_KEY, JSON.stringify(list.slice(0, 8))); } catch (e) { /* 隐私模式忽略 */ }
    return list.slice(0, 8);
  }

  async function copyText(text, okMsg) {
    try {
      await navigator.clipboard.writeText(text);
      toast(okMsg || '已复制', 'ok');
    } catch (e) {
      toast('复制失败，请手动选择文本', 'err');
    }
  }

  window.Views.knowledge = {
    title: '教材知识库',
    subtitle: '导入教材 / 原文问答 / 跨教材对比',
    async render(el) {
      el.innerHTML = '<div class="loading"><span class="spin"></span>加载知识库…</div>';
      let books = [];
      try {
        const r = await API.get('/api/kb/books');
        books = r.books || [];
      } catch (e) {
        el.innerHTML = '<div class="alert">加载失败：' + esc(e.message) + '</div>';
        return;
      }

      el.innerHTML =
        '<div class="notice"><span class="notice-dot"></span><div>' +
          '检索与答案卡只返回教材原文片段与逐句摘录，标注书名与页码，不做改写、不生成结论；引用前请回到原文核对上下文。' +
          '<b>页码取自 PDF 页序，可在教材卡里设置页码偏移对齐纸质版，请再次自行核实。</b></div></div>' +

        '<div class="kb-layout">' +
          '<div class="kb-left">' +
            '<div class="card"><div class="card-head"><h3>导入教材</h3><span class="hint">PDF / DOCX / TXT / MD</span></div><div class="card-body">' +
              '<div class="field-row"><div class="field"><label>教材名称 *</label><input class="input" id="kb-title" placeholder="例如：统计学习方法（第 2 版）"></div>' +
              '<div class="field"><label>作者（可选）</label><input class="input" id="kb-author" placeholder="李航"></div></div>' +
              '<input type="file" id="kb-file" accept=".pdf,.docx,.txt,.md,.markdown,.csv" class="input" style="padding:8px">' +
              '<div style="display:flex;gap:8px;margin-top:10px"><button class="btn primary" id="kb-up">' + icon('upload') + '导入并建索引</button>' +
              '<button class="btn" id="kb-paste">粘贴文本</button></div>' +
              '<div class="tiny muted" style="margin-top:8px">教材只存本机 SQLite；扫描版 PDF 需先 OCR。单个文件 12MB 以内，单本上限约 120 万字符。' +
              '导入后可在教材卡里补作者、出版社、年份与页码偏移，用于导出 GB/T 7714 引用。</div>' +
            '</div></div>' +

            '<div class="card" style="margin-top:16px"><div class="card-head"><h3>我的教材</h3><span class="hint" id="kb-count"></span></div>' +
              '<div class="card-body"><div class="kb-books" id="kb-books"></div></div></div>' +

            '<div class="card" style="margin-top:16px"><div class="card-head"><h3>检索原文</h3><span class="hint">BM25 + 中文 2/3-gram + 同义词扩展</span></div><div class="card-body">' +
              '<div style="display:flex;gap:8px"><input class="input" id="kb-q" placeholder="输入概念或问题，例如：正则化为什么能防止过拟合"><button class="btn primary" id="kb-go">' + icon('search') + '检索</button></div>' +
              '<div class="kb-filters"><select class="select" id="kb-scope"><option value="">全部教材</option></select>' +
                '<span class="tiny muted" id="kb-hint">回车也可检索 · 记录只存本机</span></div>' +
              '<div class="hist-row" id="kb-hist"></div>' +
              '<div class="seg" id="kb-seg">' +
                '<button data-mode="answer" class="on">答案卡（原句抽取）</button>' +
                '<button data-mode="raw">原文片段</button>' +
                '<button data-mode="compare">跨教材对比</button>' +
              '</div>' +
              '<div id="kb-expand"></div>' +
              '<div id="kb-results"></div>' +
            '</div></div>' +
          '</div>' +

          '<div class="kb-right">' +
            '<div class="card"><div class="card-head"><h3>概念图谱</h3><span class="hint">共现关系</span></div><div class="card-body">' +
              '<div id="kb-graph"></div>' +
              '<div class="tiny muted" style="margin-top:6px">节点大小 = 出现该概念的教材块数；连线 = 同一块内共现次数。点节点看原文出处。</div>' +
            '</div></div>' +
            '<div class="card" style="margin-top:16px"><div class="card-head"><h3>概念与出处</h3><span class="hint" id="kb-cpt-name">未选择</span></div>' +
              '<div class="card-body" id="kb-concept"><div class="tiny muted">点击图谱节点，或在上方检索后选择结果。</div></div></div>' +
            '<div class="card" style="margin-top:16px"><div class="card-head"><h3>期刊与文献入口</h3><span class="hint">Crossref / OpenAlex / LetPub</span></div>' +
              '<div class="card-body"><div id="kb-journal"><div class="tiny muted">在概念面板点“查相关期刊”，会用概念词查询公开期刊库。</div></div>' +
              '<div class="tiny muted" style="margin-top:8px">分区、影响因子与审稿周期以期刊官网与官方分区表为准，此处只做线索。</div></div></div>' +
          '</div>' +
        '</div>';

      const booksBox = el.querySelector('#kb-books');
      const scope = el.querySelector('#kb-scope');
      const results = el.querySelector('#kb-results');
      const expandBox = el.querySelector('#kb-expand');
      const histBox = el.querySelector('#kb-hist');
      let mode = 'answer';

      function paintBooks() {
        el.querySelector('#kb-count').textContent = books.length + ' 本';
        booksBox.innerHTML = books.length ? books.map(b => {
          const meta = [b.author || '未填作者', b.publisher || '', b.year || ''].filter(Boolean).join(' · ');
          return '<div class="kb-book"><div class="kb-book-main"><b>' + esc(b.title) + '</b>' +
            '<span>' + esc(meta) + ' · ' + b.chunks + ' 块 · ' + fmtSize(b.chars) +
            (Number(b.page_offset) ? ' · 页码偏移 ' + (b.page_offset > 0 ? '+' : '') + b.page_offset : '') +
            (b.truncated ? ' · 已截断 ' + fmtSize(b.truncated) : '') + '</span></div>' +
            '<div class="kb-book-actions">' +
              '<button class="mini-btn" data-meta="' + esc(b.id) + '" title="补全出版信息 / 页码偏移">' + icon('edit') + '</button>' +
              '<button class="mini-btn" data-cite="' + esc(b.id) + '" title="复制 GB/T 7714 引用">' + icon('doc') + '</button>' +
              '<button class="mini-btn" data-del="' + esc(b.id) + '" title="删除">' + icon('trash') + '</button>' +
            '</div></div>';
        }).join('')
          : empty('book', '还没有教材', '导入一本教材，就能按原文检索。');
        scope.innerHTML = '<option value="">全部教材</option>' + books.map(b =>
          '<option value="' + esc(b.id) + '">' + esc(b.title) + '</option>').join('');

        booksBox.querySelectorAll('[data-del]').forEach(btn => btn.addEventListener('click', () =>
          confirm('删除教材', '会同时删除其索引块，确定吗？', async () => {
            await API.del('/api/kb/books/' + btn.dataset.del);
            books = (await API.get('/api/kb/books')).books || [];
            paintBooks(); paintGraph();
            toast('已删除', 'ok');
          })));
        booksBox.querySelectorAll('[data-cite]').forEach(btn => btn.addEventListener('click', async () => {
          try {
            const r = await API.get('/api/kb/books/' + btn.dataset.cite + '/cite');
            await copyText(r.text, '已复制：' + r.text);
          } catch (e) { toast(e.message, 'err'); }
        }));
        booksBox.querySelectorAll('[data-meta]').forEach(btn => btn.addEventListener('click', () => {
          const b = books.find(x => x.id === btn.dataset.meta);
          if (!b) return;
          modal({
            title: '教材信息与页码校准',
            body:
              '<div class="field"><label>教材名称</label><input class="input" id="bm-title" value="' + esc(b.title) + '"></div>' +
              '<div class="field-row"><div class="field"><label>作者（多作者用逗号分隔）</label><input class="input" id="bm-author" value="' + esc(b.author || '') + '"></div>' +
              '<div class="field"><label>出版年</label><input class="input" id="bm-year" value="' + esc(b.year || '') + '" placeholder="2012"></div></div>' +
              '<div class="field-row"><div class="field"><label>出版社</label><input class="input" id="bm-pub" value="' + esc(b.publisher || '') + '" placeholder="清华大学出版社"></div>' +
              '<div class="field"><label>出版地</label><input class="input" id="bm-place" value="' + esc(b.place || '') + '" placeholder="北京"></div></div>' +
              '<div class="field"><label>页码偏移（页面页码 = PDF 页序 + 偏移）</label><input class="input" id="bm-off" type="number" value="' + Number(b.page_offset || 0) + '"></div>' +
              '<div class="tiny muted">例如 PDF 第 1 页是封面，正文第 1 页在 PDF 第 9 页，则偏移填 8。引用导出会使用校准后的页码。</div>' +
              '<div id="bm-preview" class="tiny muted" style="margin-top:8px"></div>',
            footer: '<button class="btn" data-close="1">取消</button><button class="btn primary" id="bm-save">保存</button>',
            onMount: (root, close) => {
              root.querySelector('#bm-save').addEventListener('click', async () => {
                try {
                  await API.put('/api/kb/books/' + b.id, {
                    title: root.querySelector('#bm-title').value.trim(),
                    author: root.querySelector('#bm-author').value.trim(),
                    publisher: root.querySelector('#bm-pub').value.trim(),
                    place: root.querySelector('#bm-place').value.trim(),
                    year: root.querySelector('#bm-year').value.trim(),
                    page_offset: Number(root.querySelector('#bm-off').value || 0)
                  });
                  close();
                  books = (await API.get('/api/kb/books')).books || [];
                  paintBooks();
                  toast('已保存；后续检索页码已按偏移校准', 'ok');
                } catch (e) { toast(e.message, 'err'); }
              });
            }
          });
        }));
      }

      function paintHist() {
        const list = loadHist();
        histBox.innerHTML = list.length
          ? '<span class="tiny muted">最近：</span>' + list.map(q =>
              '<button class="hist-chip" data-h="' + esc(q) + '">' + esc(q) + '</button>').join('') +
            '<button class="mini-link" id="kb-hist-clear">清除</button>'
          : '';
        histBox.querySelectorAll('[data-h]').forEach(b => b.addEventListener('click', () => {
          el.querySelector('#kb-q').value = b.dataset.h;
          doSearch(b.dataset.h);
        }));
        const clr = histBox.querySelector('#kb-hist-clear');
        if (clr) clr.addEventListener('click', () => {
          try { localStorage.removeItem(HIST_KEY); } catch (e) { /* ignore */ }
          paintHist();
        });
      }

      async function paintGraph() {
        const box = el.querySelector('#kb-graph');
        box.innerHTML = '<div class="tiny muted">加载图谱…</div>';
        let g;
        try { g = await API.get('/api/kb/graph' + (scope.value ? '?book=' + encodeURIComponent(scope.value) : '')); }
        catch (e) { box.innerHTML = '<div class="alert">' + esc(e.message) + '</div>'; return; }
        if (!g.nodes.length) { box.innerHTML = '<div class="tiny muted">导入教材后自动生成概念共现图。</div>'; return; }
        const W = 620, H = 430, cx = W / 2, cy = H / 2;
        const nodes = g.nodes.slice(0, 26);
        const pos = {};
        nodes.forEach((n, i) => {
          const ring = i < 10 ? 0 : 1;
          const count = ring === 0 ? 10 : nodes.length - 10;
          const idx = ring === 0 ? i : i - 10;
          const r = ring === 0 ? 120 : 185;
          const ang = (Math.PI * 2 * idx) / Math.max(1, count) - Math.PI / 2 + (ring ? 0.3 : 0);
          pos[n.id] = { x: cx + r * Math.cos(ang), y: cy + r * Math.sin(ang), n: n };
        });
        const edges = g.edges.filter(e => pos[e.source] && pos[e.target]);
        const maxW = Math.max(1, ...edges.map(e => e.weight));
        const svg = '<svg class="kg-svg" viewBox="0 0 ' + W + ' ' + H + '">' +
          edges.map(e => {
            const a = pos[e.source], b = pos[e.target];
            const op = 0.12 + 0.5 * (e.weight / maxW);
            return '<line x1="' + a.x.toFixed(1) + '" y1="' + a.y.toFixed(1) + '" x2="' + b.x.toFixed(1) + '" y2="' + b.y.toFixed(1) +
              '" stroke="#8fa79a" stroke-width="' + (0.6 + 1.6 * e.weight / maxW).toFixed(1) + '" stroke-opacity="' + op.toFixed(2) + '"/>';
          }).join('') +
          nodes.map(n => {
            const p = pos[n.id];
            const r = 5 + Math.min(9, Math.sqrt(n.count) * 1.1);
            const label = n.label.length > 9 ? n.label.slice(0, 8) + '…' : n.label;
            return '<g class="kg-node" data-node="' + esc(n.id) + '" transform="translate(' + p.x.toFixed(1) + ',' + p.y.toFixed(1) + ')">' +
              '<circle r="' + r.toFixed(1) + '"/><text y="' + (r + 11).toFixed(1) + '">' + esc(label) + '</text>' +
              '<title>' + esc(n.label) + ' · 出现于 ' + n.count + ' 块</title></g>';
          }).join('') + '</svg>';
        box.innerHTML = svg;

        box.querySelectorAll('.kg-node').forEach(gEl => gEl.addEventListener('click', () => {
          box.querySelectorAll('.kg-node').forEach(x => x.classList.remove('on'));
          gEl.classList.add('on');
          showConcept(gEl.dataset.node);
        }));
      }

      async function showConcept(name) {
        el.querySelector('#kb-cpt-name').textContent = name;
        const box = el.querySelector('#kb-concept');
        box.innerHTML = '<div class="tiny muted">检索中…</div>';
        try {
          const r = await API.get('/api/kb/concept?name=' + encodeURIComponent(name) +
            (scope.value ? '&book=' + encodeURIComponent(scope.value) : ''));
          box.innerHTML =
            '<div class="cpt-head"><b>' + esc(r.name) + '</b>' +
              '<button class="btn sm" id="kb-jq">' + icon('compass') + '查相关期刊</button></div>' +
            (r.related.length ? '<div class="cpt-rel">相关概念：' + r.related.map(x =>
              '<button class="chip" data-rel="' + esc(x) + '">' + esc(x) + '</button>').join('') + '</div>' : '') +
            '<div class="cpt-hits">' + (r.hits.length ? r.hits.map(h =>
              '<div class="cpt-hit"><div class="cite">' + esc(h.cite) + '</div>' +
                '<p>' + safeSnippet(h.snippet) + '</p></div>').join('') :
              '<div class="tiny muted">没有检索到原文片段，可能是该概念未被教材直接使用。</div>') + '</div>' +
            '<div class="tiny muted" style="margin-top:6px">以上为原文片段，不是解释性总结；请回原文核对。</div>';
          box.querySelector('#kb-jq').addEventListener('click', () => journalLookup(name));
          box.querySelectorAll('[data-rel]').forEach(b => b.addEventListener('click', () => showConcept(b.dataset.rel)));
        } catch (e) { box.innerHTML = '<div class="alert">' + esc(e.message) + '</div>'; }
      }

      async function journalLookup(name) {
        const box = el.querySelector('#kb-journal');
        box.innerHTML = '<div class="tiny muted">查询公开期刊库…</div>';
        try {
          const r = await API.get('/api/journals/lookup?q=' + encodeURIComponent(name));
          const cr = r.crossref || [], oa = r.openalex || [], lp = r.letpub, local = r.local || [];
          box.innerHTML =
            (lp ? '<div class="j-line"><b>LetPub 公开指标</b><span>IF ' + esc(lp.impact_factor) + ' · CiteScore ' + esc(lp.cite_score) +
              ' · 自引率 ' + esc(lp.self_citation) + '</span></div>' : '') +
            (local.length ? local.map(j => '<div class="j-line"><b>' + esc(j.name) + '</b><span>' + esc(j.field) + ' · ' +
              (j.cas ? '中科院 ' + j.cas + ' 区' : '分区未记') + ' · IF ' + (j.impact == null ? '—' : j.impact) + '</span></div>').join('') : '') +
            (cr.length ? cr.map(j => '<div class="j-line"><b>' + esc(j.name) + '</b><span>Crossref · ' +
              esc(j.publisher || '出版方未标注') + ' · ISSN ' + esc((j.issn || []).join(', ') || '—') + '</span></div>').join('') : '') +
            (oa.length ? oa.map(j => '<div class="j-line"><b>' + esc(j.name) + '</b><span>OpenAlex · h-index ' + (j.h_index || 0) +
              ' · 作品 ' + (j.works || 0) + (j.is_oa ? ' · OA' : '') + '</span></div>').join('') : '') +
            (!cr.length && !oa.length && !local.length ? '<div class="tiny muted">没有查到公开记录；换用英文术语或期刊全名再试。</div>' : '') +
            ((r.errors || []).length ? '<div class="tiny muted" style="margin-top:6px">' + r.errors.map(esc).join('<br>') + '</div>' : '') +
            '<div class="tiny muted" style="margin-top:6px">来源：Crossref / OpenAlex / LetPub 公开接口，结果会随时间变化。</div>';
        } catch (e) { box.innerHTML = '<div class="alert">' + esc(e.message) + '</div>'; }
      }

      async function showChunk(chunkId) {
        try {
          const r = await API.get('/api/kb/chunk/' + chunkId);
          const c = r.chunk;
          modal({
            title: c.cite,
            wide: true,
            body: '<div class="kb-origin">' +
              (r.prev ? '<div class="kb-origin-side"><div class="tiny muted">上一段 · 第 ' + r.prev.page + ' ' + esc(c.unit) + '</div><p>' + esc(r.prev.text) + '</p></div>' : '') +
              '<div class="kb-origin-main"><div class="cite">' + esc(c.cite) + '</div><p>' + esc(c.text) + '</p></div>' +
              (r.next ? '<div class="kb-origin-side"><div class="tiny muted">下一段 · 第 ' + r.next.page + ' ' + esc(c.unit) + '</div><p>' + esc(r.next.text) + '</p></div>' : '') +
              '</div>' +
              '<div class="tiny muted" style="margin-top:8px">原文按导入时的分块顺序展示；PDF 原始页序为第 ' + c.pdf_page + ' 页' +
              (c.offset ? '，偏移 ' + (c.offset > 0 ? '+' : '') + c.offset : '') + '。请与纸书或 PDF 对照。</div>',
            footer: '<button class="btn" data-close="1">关闭</button>'
          });
        } catch (e) { toast(e.message, 'err'); }
      }

      function paintExpand(expanded) {
        if (!expanded || !expanded.length) {
          expandBox.innerHTML = '';
          return;
        }
        expandBox.innerHTML = '<div class="expand-line"><span class="tiny muted">本次扩展词：</span>' +
          expanded.map(e => '<span class="pill">' + esc(e.key) + ' → ' + esc(e.terms.join('、')) + '</span>').join('') +
          '<span class="tiny muted">（用于提高中文召回，权重低于原词；不想扩展就换更精确的原词）</span></div>';
      }

      async function doSearch(qArg) {
        const q = (qArg || el.querySelector('#kb-q').value || '').trim();
        if (!q) return toast('请输入检索词', 'err');
        el.querySelector('#kb-q').value = q;
        paintHist(saveHist(q));
        results.innerHTML = '<div class="tiny muted" style="margin-top:10px">检索中…</div>';
        const scopeQ = scope.value ? '&book=' + encodeURIComponent(scope.value) : '';
        try {
          if (mode === 'answer') {
            const r = await API.get('/api/kb/answer?q=' + encodeURIComponent(q) + scopeQ + '&limit=5');
            paintExpand(r.expanded);
            renderAnswer(r);
          } else if (mode === 'compare') {
            const r = await API.get('/api/kb/compare?q=' + encodeURIComponent(q) + scopeQ);
            paintExpand(r.expanded);
            renderCompare(r);
          } else {
            const r = await API.get('/api/kb/search?q=' + encodeURIComponent(q) + scopeQ + '&limit=10');
            paintExpand(r.expanded);
            renderRaw(r);
          }
        } catch (e) { results.innerHTML = '<div class="alert">' + esc(e.message) + '</div>'; }
      }

      function bindResultActions(root) {
        root.querySelectorAll('[data-jump]').forEach(b => b.addEventListener('click', () => showChunk(b.dataset.jump)));
        root.querySelectorAll('[data-cpt]').forEach(b => b.addEventListener('click', () => showConcept(b.dataset.cpt)));
        root.querySelectorAll('[data-journal]').forEach(b => b.addEventListener('click', () => journalLookup(b.dataset.journal)));
        root.querySelectorAll('[data-citebook]').forEach(b => b.addEventListener('click', async () => {
          try {
            const r = await API.get('/api/kb/books/' + b.dataset.citebook + '/cite?page=' + (b.dataset.page || ''));
            await copyText(r.text, '已复制 GB/T 7714 引用');
          } catch (e) { toast(e.message, 'err'); }
        }));
      }

      function renderAnswer(r) {
        if (!r.sentences.length) {
          results.innerHTML = '<div style="margin-top:10px">' + empty('search', '没有抽取到相关原句', '换更具体的中文术语，或先导入对应教材。') + '</div>';
          return;
        }
        const copyAll = r.sentences.map((s, i) => (i + 1) + '. ' + s.text + '（' + s.cite + '）').join('\n');
        results.innerHTML =
          '<div class="ans-card">' +
            '<div class="ans-head"><div><b>答案卡 · 原文抽取</b>' +
              '<span class="tiny muted"> 从 ' + r.bases.length + ' 个命中片段中抽 ' + r.sentences.length + ' 句</span></div>' +
              '<button class="btn sm" id="ans-copy">' + icon('doc') + '复制全部（含出处）</button></div>' +
            '<ol class="ans-list">' + r.sentences.map(s =>
              '<li><p>' + esc(s.text) + '</p>' +
              '<div class="ans-cite"><span class="cite">' + esc(s.cite) + '</span>' +
                '<button class="mini-link" data-jump="' + esc(s.chunk_id) + '">回到原文</button>' +
                '<button class="mini-link" data-citebook="' + esc(s.book_id) + '" data-page="' + s.page + '">GB/T 7714</button>' +
              '</div></li>').join('') + '</ol>' +
            '<div class="tiny muted">' + esc(r.notice) + '</div>' +
          '</div>' +
          '<div class="ans-bases tiny muted">依据的命中片段：' + r.bases.map((b, i) =>
            '<button class="mini-link" data-jump="' + esc(b.chunk_id) + '">' + (i + 1) + '. ' + esc(b.cite) + '</button>').join('') + '</div>';
        bindResultActions(results);
        const btn = results.querySelector('#ans-copy');
        if (btn) btn.addEventListener('click', () => copyText(copyAll, '已复制 ' + r.sentences.length + ' 句及出处'));
      }

      function renderRaw(r) {
        results.innerHTML = r.results.length ?
          '<div class="tiny muted" style="margin:10px 0 6px">命中 ' + r.total + ' 个教材块，显示前 ' + r.results.length + ' 条（按 BM25 相关度）</div>' +
          r.results.map(h =>
            '<div class="kb-hit"><div class="kb-hit-head"><span class="cite">' + esc(h.cite) + '</span>' +
              '<span class="tiny muted">相关度 ' + h.score + (h.offset ? ' · PDF 第 ' + h.pdf_page + ' 页' : '') + '</span></div>' +
              '<p>' + safeSnippet(h.snippet) + '</p>' +
              '<div class="kb-hit-foot">' +
                '<button class="mini-link" data-jump="' + esc(h.chunk_id) + '">回到原文</button>' +
                '<button class="mini-link" data-citebook="' + esc(h.book_id) + '" data-page="' + h.page + '">GB/T 7714</button>' +
                '<button class="mini-link" data-cpt="' + esc(h.matched[0] || '') + '">看相关概念</button>' +
                '<button class="mini-link" data-journal="' + esc(h.matched[0] || '') + '">查相关期刊</button>' +
              '</div></div>').join('') +
          '<div class="tiny muted" style="margin-top:8px">片段为原文摘录，未做改写；请打开教材核对上下文。</div>'
          : '<div style="margin-top:10px">' + empty('search', '没有命中', '换更具体的中文术语，或先导入对应教材。') + '</div>';
        bindResultActions(results);
      }

      function renderCompare(r) {
        if (!r.books.length) {
          results.innerHTML = '<div style="margin-top:10px">' + empty('search', '没有命中', '换更具体的中文术语，或先导入对应教材。') + '</div>';
          return;
        }
        results.innerHTML =
          (r.only_one ? '<div class="tiny muted" style="margin:10px 0 6px">目前只有一本教材命中；再导入一本同主题教材，才能横向对比讲法。</div>' : '') +
          '<div class="cmp-grid">' + r.books.map(b =>
            '<div class="cmp-card"><div class="cmp-head"><b>' + esc(b.book) + '</b>' +
              '<span class="tiny muted">最高分 ' + b.best.score + ' · 命中 ' + b.matches + ' 块</span></div>' +
              '<div class="cite">' + esc(b.cite) + '</div>' +
              '<p>' + safeSnippet(b.best.snippet) + '</p>' +
              '<div class="kb-hit-foot"><button class="mini-link" data-jump="' + esc(b.best.chunk_id) + '">回到原文</button>' +
              '<button class="mini-link" data-citebook="' + esc(b.book_id) + '" data-page="' + b.best.page + '">GB/T 7714</button></div>' +
            '</div>').join('') + '</div>' +
          '<div class="tiny muted" style="margin-top:8px">' + esc(r.notice) + '</div>';
        bindResultActions(results);
      }

      el.querySelectorAll('#kb-seg button').forEach(b => b.addEventListener('click', () => {
        mode = b.dataset.mode;
        el.querySelectorAll('#kb-seg button').forEach(x => x.classList.toggle('on', x === b));
        const q = el.querySelector('#kb-q').value.trim();
        if (q) doSearch(q);
        else results.innerHTML = '<div class="tiny muted" style="margin-top:10px">输入检索词后按回车，或点右上角“检索”。</div>';
      }));

      el.querySelector('#kb-go').addEventListener('click', () => doSearch());
      el.querySelector('#kb-q').addEventListener('keydown', (e) => { if (e.key === 'Enter') doSearch(); });
      scope.addEventListener('change', () => {
        paintGraph();
        const q = el.querySelector('#kb-q').value.trim();
        if (q) doSearch(q);
      });

      async function upload(payload, btn) {
        setBusy(btn, true, '解析中…');
        try {
          await API.post('/api/kb/books', payload);
          books = (await API.get('/api/kb/books')).books || [];
          paintBooks(); paintGraph();
          el.querySelector('#kb-title').value = '';
          el.querySelector('#kb-author').value = '';
          el.querySelector('#kb-file').value = '';
          toast('教材已导入并建索引', 'ok');
        } catch (e) { toast(e.message, 'err'); }
        setBusy(btn, false);
      }

      el.querySelector('#kb-up').addEventListener('click', (e) => {
        const file = el.querySelector('#kb-file').files[0];
        if (!file) return toast('请先选择文件', 'err');
        const title = el.querySelector('#kb-title').value.trim() || file.name.replace(/\.[^.]+$/, '');
        const reader = new FileReader();
        const btn = e.currentTarget;
        reader.onload = () => {
          const b64 = String(reader.result).split(',')[1] || '';
          upload({ title: title, author: el.querySelector('#kb-author').value.trim(),
            filename: file.name, data: b64 }, btn);
        };
        reader.onerror = () => toast('文件读取失败', 'err');
        reader.readAsDataURL(file);
      });

      el.querySelector('#kb-paste').addEventListener('click', () => {
        modal({
          title: '粘贴教材文本',
          wide: true,
          body: '<div class="field"><label>教材名称 *</label><input class="input" id="kp-title" placeholder="例如：社会研究方法（节选）"></div>' +
            '<div class="field"><label>正文</label><textarea class="textarea" id="kp-text" rows="12" placeholder="粘贴章节正文，建议一次一章"></textarea></div>',
          footer: '<button class="btn" data-close="1">取消</button><button class="btn primary" id="kp-save">导入</button>',
          onMount: (root, close) => {
            root.querySelector('#kp-save').addEventListener('click', async () => {
              const title = root.querySelector('#kp-title').value.trim();
              const text = root.querySelector('#kp-text').value.trim();
              if (!title || text.length < 60) return toast('请填写名称并至少粘贴 60 字', 'err');
              try {
                await API.post('/api/kb/books', { title: title, filename: 'pasted.txt', text: text });
                close();
                books = (await API.get('/api/kb/books')).books || [];
                paintBooks(); paintGraph();
                toast('已导入', 'ok');
              } catch (e) { toast(e.message, 'err'); }
            });
          }
        });
      });

      paintBooks();
      paintHist();
      paintGraph();
    }
  };
})();
