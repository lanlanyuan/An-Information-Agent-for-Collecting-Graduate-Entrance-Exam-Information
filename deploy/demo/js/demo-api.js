/* 在线演示版 API：纯前端模拟，数据来自构建时快照 + 本机 localStorage。
   不连接任何后端，也不调用外部接口；用于展示 AI 学习 / 科研工作流 / 教材知识库 / 公开数据集 四个模块。 */
(function () {
  const D = window.DEMO || {};
  const KEY_PROG = 'demo_learn_progress_v1';
  const KEY_WF = 'demo_wf_projects_v1';

  const read = (k, d) => {
    try { const v = JSON.parse(localStorage.getItem(k)); return v || d; } catch (e) { return d; }
  };
  const write = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* 忽略 */ } };

  /* ---------- 教材知识库：演示文本（本项目自写，非任何教材原文） ---------- */
  const KB = {
    books: [
      { id: 'demo-a', title: '演示教材甲 · 统计学习方法（示例文本）', author: '演示文本（非教材原文）',
        unit: '页', pages: 12, chars: 0, truncated: 0, publisher: '演示出版社', place: '北京', year: '2024', page_offset: 0 },
      { id: 'demo-b', title: '演示教材乙 · 社会研究方法（示例文本）', author: '演示文本（非教材原文）',
        unit: '页', pages: 9, chars: 0, truncated: 0, publisher: '演示大学出版社', place: '上海', year: '2023', page_offset: 8 },
      { id: 'demo-c', title: '演示教材丙 · 机器学习实践（示例文本）', author: '演示文本（非教材原文）',
        unit: '页', pages: 15, chars: 0, truncated: 0, publisher: '演示科技出版', place: '杭州', year: '2025', page_offset: 0 }
    ],
    chunks: [
      { id: 'ca1', book_id: 'demo-a', page: 33, seq: 1,
        text: '过拟合指模型把训练样本中的偶然波动也当成规律记住，于是训练误差很小，换到新样本上误差却明显变大。判断是否过拟合，通常要同时看训练误差与验证误差的走势：训练误差持续下降而验证误差回升，就是典型信号。' },
      { id: 'ca2', book_id: 'demo-a', page: 34, seq: 2,
        text: '正则化是在目标函数里加入对参数大小的惩罚项，例如 L2 惩罚会让参数整体偏小，从而降低模型对个别样本的敏感度。惩罚强度需要靠验证集选择：太弱抑制不住过拟合，太强会导致欠拟合。' },
      { id: 'ca3', book_id: 'demo-a', page: 36, seq: 3,
        text: '交叉验证把样本划分为若干折，轮流用其中一折做验证集、其余做训练集，最后取多次验证误差的均值作为泛化误差的估计。它比单次留出法更充分地利用了有限样本，代价是训练次数增加。' },
      { id: 'ca4', book_id: 'demo-a', page: 58, seq: 4,
        text: '假设检验先设定原假设，再根据样本统计量判断数据是否足以拒绝它。p 值表示在原假设成立的前提下，观察到当前或更极端结果的概率；它并不等于原假设为真的概率，也不能替代效应量的解释。' },
      { id: 'cb1', book_id: 'demo-b', page: 5, seq: 1,
        text: '抽样是从总体中按一定规则抽取样本的过程。概率抽样要求每个个体有已知的非零入样概率，常见形式包括简单随机抽样、分层抽样与整群抽样；非概率抽样便于探索，但不能直接推断总体。' },
      { id: 'cb2', book_id: 'demo-b', page: 7, seq: 2,
        text: '信度关注测量结果的一致性与稳定性，例如同一量表多次施测结果是否接近；效度关注是否真的测到了想测的构念。信度高不等于效度高，但效度通常以信度为前提。' },
      { id: 'cb3', book_id: 'demo-b', page: 8, seq: 3,
        text: '访谈法适合追问“为什么”和“如何发生”，需要事先设计半结构化提纲，并在访谈后尽快整理逐字稿。质性材料的分析要保留原始语句编号，方便在写作时回到原话核对。' },
      { id: 'cc1', book_id: 'demo-c', page: 21, seq: 1,
        text: '训练集用于拟合参数，验证集用于选择超参数，测试集只在最后评估一次。若反复用测试集调参，测试结果就会泄漏进模型选择过程，报告出来的性能会偏乐观。' },
      { id: 'cc2', book_id: 'demo-c', page: 22, seq: 2,
        text: '学习率过大会让损失震荡甚至发散，过小则收敛缓慢。实践中常用预热与余弦衰减，并配合梯度裁剪；判断学习率是否合适，可以观察前若干步的损失曲线是否平稳下降。' },
      { id: 'cc3', book_id: 'demo-c', page: 24, seq: 3,
        text: '正则化与数据增强都能缓解过拟合。数据增强通过对训练样本做保标签的变换扩大有效样本量；正则化直接限制模型容量，两者可以叠加使用，但都需要在验证集上确认收益。' }
    ]
  };
  KB.books.forEach(b => {
    const cs = KB.chunks.filter(c => c.book_id === b.id);
    b.chunks = cs.length;
    b.chars = cs.reduce((s, c) => s + c.text.length, 0);
  });

  const SYN = {
    '过拟合': ['overfitting', '泛化', '正则化'],
    '正则化': ['regularization', '惩罚项', '权重衰减'],
    '交叉验证': ['cross-validation', '验证集', 'k 折'],
    '假设检验': ['hypothesis', '显著性', 'p 值'],
    '抽样': ['sampling', '分层抽样', '总体'],
    '信度': ['reliability', '一致性'],
    '效度': ['validity', '构念'],
    '训练集': ['training', '验证集', '测试集']
  };

  const TERMS = ['过拟合', '正则化', '交叉验证', '假设检验', 'p 值', '泛化', '抽样', '分层抽样', '信度', '效度',
    '访谈', '训练集', '验证集', '测试集', '学习率', '损失', '梯度', '数据增强', '效应量', '显著性', '标注', '总体'];

  function grams(t) {
    const low = String(t || '').toLowerCase();
    const out = [];
    (low.match(/[\u4e00-\u9fff]+/g) || []).forEach(run => {
      if (run.length === 1) out.push(run);
      for (let i = 0; i < run.length - 1; i++) out.push(run.slice(i, i + 2));
      for (let i = 0; i < run.length - 2; i++) out.push(run.slice(i, i + 3));
    });
    (low.match(/[a-z][a-z0-9\-+.]{1,}/g) || []).forEach(w => out.push(w));
    return Array.from(new Set(out));
  }

  function expand(q) {
    const low = String(q || '').toLowerCase();
    const extra = [], used = [];
    Object.keys(SYN).forEach(k => {
      if (low.indexOf(k) < 0) return;
      const words = SYN[k].filter(w => low.indexOf(w) < 0);
      const toks = [];
      words.forEach(w => grams(w).forEach(g => { if (toks.indexOf(g) < 0) toks.push(g); }));
      if (toks.length) { used.push({ key: k, terms: words }); toks.slice(0, 6).forEach(g => { if (extra.indexOf(g) < 0) extra.push(g); }); }
    });
    return { extra: extra.slice(0, 14), used };
  }

  const books = () => KB.books.slice();
  const findBook = id => KB.books.find(b => b.id === id);
  const pageOf = (b, p) => Number(p || 0) + Number((b && b.page_offset) || 0);
  const citeOf = (b, p) => '《' + b.title + '》第 ' + pageOf(b, p) + ' ' + (b.unit || '页');

  function search(q, bookId, limit) {
    q = String(q || '').trim();
    if (!q) return { query: '', results: [], total: 0, expanded: [], terms: [] };
    const base = grams(q).slice(0, 24);
    const { extra, used } = expand(q);
    const terms = base.concat(extra);
    const rows = [];
    KB.chunks.forEach(c => {
      if (bookId && c.book_id !== bookId) return;
      const low = c.text.toLowerCase();
      let score = 0, hits = [];
      terms.forEach(t => {
        if (low.indexOf(t) >= 0) {
          score += t.length >= 3 ? 2 : 1;
          if (hits.indexOf(t) < 0) hits.push(t);
        }
      });
      if (score > 0) rows.push({ c, score, hits });
    });
    rows.sort((a, b) => b.score - a.score);
    const results = rows.slice(0, Math.max(1, Math.min(30, limit || 8))).map(({ c, score, hits }) => {
      const bk = findBook(c.book_id);
      return {
        chunk_id: c.id, book_id: c.book_id, book: bk.title,
        page: pageOf(bk, c.page), pdf_page: c.page, offset: Number(bk.page_offset || 0),
        unit: bk.unit, score: Math.round(score * 100) / 100,
        snippet: snippet(c.text, hits), matched: hits.slice(0, 8),
        cite: citeOf(bk, c.page)
      };
    });
    return { query: q, terms, base_terms: base, expanded: used, results, total: rows.length,
      notice: '演示版：检索结果是示例文本片段，页码为虚构示例；真实版本会索引你导入的教材并标注书名与页码。' };
  }

  function snippet(text, terms, width) {
    width = width || 260;
    const low = text.toLowerCase();
    let pos = -1;
    terms.forEach(t => { const p = low.indexOf(t); if (p >= 0 && (pos < 0 || p < pos)) pos = p; });
    let cut;
    if (pos < 0) cut = text.slice(0, width);
    else {
      const start = Math.max(0, pos - Math.floor(width / 3));
      cut = text.slice(start, start + width);
      if (start > 0) cut = '…' + cut;
      if (start + width < text.length) cut = cut + '…';
    }
    const marks = [];
    terms.forEach(t => {
      if (low.indexOf(t) >= 0 && marks.indexOf(t) < 0) {
        marks.push(t);
        const safe = t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
        cut = cut.replace(new RegExp('(' + safe + ')', 'gi'), '<mark>$1</mark>');
      }
    });
    return [cut, marks.slice(0, 8)];
  }

  const sentences = t => (String(t || '').match(/[^。！？!?；;\n]+[。！？!?；;]?/g) || [])
    .map(s => s.replace(/\s+/g, ' ').trim()).filter(s => s.length >= 12);

  function answer(q, bookId, limit) {
    const r = search(q, bookId, 8);
    const terms = (r.terms || []).filter(t => t.length >= 2).slice(0, 22);
    const cand = [];
    if (r.results.length) {
      r.results.slice(0, 6).forEach(h => {
        const c = KB.chunks.find(x => x.id === h.chunk_id);
        if (!c) return;
        sentences(c.text).forEach(s => {
          const low = s.toLowerCase();
          let distinct = 0, count = 0;
          terms.forEach(t => { const n = low.split(t).length - 1; if (n) { distinct++; count += n; } });
          if (!distinct) return;
          cand.push({ text: s, score: distinct * 2 + count, book: h.book, book_id: h.book_id,
            page: h.page, pdf_page: h.pdf_page, chunk_id: h.chunk_id, cite: h.cite,
            origin: '《' + h.book + '》第 ' + h.pdf_page + ' ' + h.unit });
        });
      });
    }
    cand.sort((a, b) => b.score - a.score);
    const out = [], seen = {};
    for (const s of cand) {
      const k = s.text.replace(/\s+/g, '').slice(0, 40);
      if (seen[k]) continue;
      seen[k] = 1; out.push(s);
      if (out.length >= (limit || 5)) break;
    }
    return { query: q, sentences: out, expanded: r.expanded,
      bases: r.results.slice(0, 6).map(h => ({ book: h.book, cite: h.cite, score: h.score, chunk_id: h.chunk_id })),
      hit_total: r.total,
      notice: '演示版答案卡：从示例文本中按句抽取，逐句标注出处；不做改写与推断，请回原文核对。' };
  }

  function compare(q, bookId) {
    const r = search(q, bookId, 30);
    const by = {};
    r.results.forEach(h => { (by[h.book_id] = by[h.book_id] || []).push(h); });
    const list = Object.keys(by).map(id => ({ book_id: id, book: by[id][0].book, best: by[id][0],
      matches: by[id].length, cite: by[id][0].cite })).sort((a, b) => b.best.score - a.best.score);
    return { query: q, books: list, expanded: r.expanded, only_one: list.length <= 1,
      notice: '演示版跨教材对比：并列各示例教材中得分最高的片段，用于比较讲法差异。' };
  }

  function graph(bookId) {
    const rows = KB.chunks.filter(c => !bookId || c.book_id === bookId);
    const count = {}, pair = {}, bookSet = {};
    rows.forEach(c => {
      const found = TERMS.filter(t => c.text.indexOf(t) >= 0).slice(0, 8);
      found.forEach(t => {
        count[t] = (count[t] || 0) + 1;
        bookSet[t] = bookSet[t] || {};
        bookSet[t][c.book_id] = 1;
      });
      for (let i = 0; i < found.length; i++) {
        for (let j = i + 1; j < found.length; j++) {
          const k = found[i] < found[j] ? found[i] + '|' + found[j] : found[j] + '|' + found[i];
          pair[k] = (pair[k] || 0) + 1;
        }
      }
    });
    const nodes = Object.keys(count).sort((a, b) => count[b] - count[a]).slice(0, 24).map(t => ({
      id: t, label: t, count: count[t], books: Object.keys(bookSet[t] || {}).length
    }));
    const ids = nodes.map(n => n.id);
    const edges = Object.keys(pair).map(k => { const [a, b] = k.split('|'); return { source: a, target: b, weight: pair[k] }; })
      .filter(e => ids.indexOf(e.source) >= 0 && ids.indexOf(e.target) >= 0)
      .sort((a, b) => b.weight - a.weight).slice(0, 40);
    return { nodes, edges, notice: '演示版图谱：仅基于 10 段示例文本共现统计，节点大小代表出现该概念的片段数。' };
  }

  function bookCite(id, page) {
    const b = findBook(id);
    if (!b) throw new Error('教材不存在');
    const who = (b.author || '').split(/[,，;；、]/).filter(Boolean);
    const name = !who.length ? '佚名' : (who.length > 3 ? who.slice(0, 3).join(', ') + ', 等' : who.join(', '));
    let text = name + '. ' + b.title + '[M]. ' + (b.place || '[出版地不详]') + ': ' +
      (b.publisher || '[出版者不详]') + ', ' + (b.year || '[出版年不详]');
    if (page !== undefined && page !== null && page !== '') text += ': ' + pageOf(b, page);
    return { text: text + '.', style: 'GB/T 7714-2015', missing: [],
      note: '演示数据为虚构的出版信息；真实版本请在导入后补全版权页字段。' };
  }

  function chunkDetail(id) {
    const c = KB.chunks.find(x => x.id === id);
    if (!c) throw new Error('片段不存在');
    const b = findBook(c.book_id);
    const idx = KB.chunks.filter(x => x.book_id === c.book_id).sort((a, b2) => a.seq - b2.seq);
    const i = idx.findIndex(x => x.id === id);
    const fmt = x => x ? { id: x.id, page: pageOf(b, x.page), seq: x.seq, text: x.text } : null;
    return {
      chunk: { id: c.id, book_id: c.book_id, book: b.title, page: pageOf(b, c.page), pdf_page: c.page,
        offset: Number(b.page_offset || 0), seq: c.seq, unit: b.unit, text: c.text, cite: citeOf(b, c.page) },
      prev: fmt(idx[i - 1]), next: fmt(idx[i + 1]),
      notice: '演示版原文回跳：示例文本按段展示，可核对上下文。'
    };
  }

  function addBook(payload) {
    const title = String(payload.title || '').trim();
    const text = String(payload.text || '').trim();
    if (!title) throw new Error('请填写教材名称');
    if (text.length < 60) throw new Error('演示版仅支持粘贴至少 60 字文本（PDF 解析需本地版）');
    const id = 'demo-' + Date.now();
    const paras = text.split(/\n\s*\n|\n/).filter(p => p.trim());
    const chunks = [];
    let buf = '';
    paras.forEach(p => {
      if ((buf + p).length > 400) { if (buf) chunks.push(buf); buf = p; } else buf = buf ? buf + '\n' + p : p;
    });
    if (buf) chunks.push(buf);
    chunks.forEach((t, i) => KB.chunks.push({ id: id + '-c' + i, book_id: id, page: i + 1, seq: i + 1, text: t }));
    const b = { id, title, author: payload.author || '演示文本', unit: '段', pages: chunks.length,
      chunks: chunks.length, chars: chunks.reduce((s, t) => s + t.length, 0), truncated: 0,
      publisher: '', place: '', year: '', page_offset: 0 };
    KB.books.unshift(b);
    return books();
  }

  function datasetSearch(q, category, access, limit) {
    const list = (D.datasets && D.datasets.list) || [];
    q = String(q || '').trim().toLowerCase();
    const toks = q ? q.split(/\s+/).filter(Boolean) : [];
    let rows = list.filter(it => {
      if (category && category !== 'all' && it.category !== category) return false;
      if (access && access !== 'all' && String(it.access || '').indexOf(access) < 0) return false;
      if (!toks.length) return true;
      const hay = (it.name + ' ' + it.org + ' ' + it.desc + ' ' + (it.keywords || []).join(' ')).toLowerCase();
      return toks.some(t => hay.indexOf(t) >= 0);
    });
    if (q) {
      rows = rows.map(it => {
        const hay = (it.name + ' ' + it.desc + ' ' + (it.keywords || []).join(' ')).toLowerCase();
        const matched = toks.filter(t => hay.indexOf(t) >= 0);
        return Object.assign({}, it, { matched, _s: matched.length });
      }).sort((a, b) => b._s - a._s);
    } else rows = rows.map(it => Object.assign({}, it));
    const total = rows.length;
    return { query: q, total, category: category || 'all', access: access || 'all',
      results: rows.slice(0, limit || 12),
      note: '演示版检索在浏览器内完成，按关键词命中排序；真实版本使用 BM25 + 同义词扩展。' };
  }

  /* ---------- 学习进度 ---------- */
  function progress() {
    const state = read(KEY_PROG, {});
    const tracks = (D.learning && D.learning.tracks) || [];
    const rows = tracks.map(t => {
      const keys = t.items.map(it => t.id + '::' + it.title);
      const done = keys.filter(k => (state[k] || {}).done).length;
      return { id: t.id, name: t.name, total: keys.length, done,
        pct: keys.length ? Math.round(done * 100 / keys.length) : 0 };
    });
    let total = 0, doneAll = 0;
    rows.forEach(r => { total += r.total; doneAll += r.done; });
    return { state, tracks: rows, overall: { total, done: doneAll },
      notice: '演示版进度存在浏览器 localStorage；勾选与笔记不上传。' };
  }

  function setProgress(p) {
    const state = read(KEY_PROG, {});
    const key = String(p.key || '');
    if (!key) throw new Error('缺少资源标识');
    state[key] = state[key] || { done: 0, note: '' };
    if (p.done !== undefined) state[key].done = p.done ? 1 : 0;
    if (p.note !== undefined) state[key].note = String(p.note || '').slice(0, 1000);
    write(KEY_PROG, state);
    return progress();
  }

  /* ---------- 科研工作流 ---------- */
  const tpls = () => (D.workflow && D.workflow.templates) || [];
  function projects() {
    const raw = read(KEY_WF, null);
    if (!raw) return { projects: [] };
    return { projects: raw.map(p => decorate(p)) };
  }
  function decorate(p) {
    const tpl = tpls().find(t => t.id === p.template) || { stages: [] };
    const done = (p.state && p.state.done) || {};
    const total = (tpl.stages || []).length;
    const d = (tpl.stages || []).filter(s => (done[s.id] || {}).done).length;
    return Object.assign({}, p, {
      template_detail: tpl,
      progress: { done: d, total, percent: total ? Math.round(d * 100 / total) : 0 }
    });
  }
  function saveProjects(list) { write(KEY_WF, list.map(p => ({ id: p.id, title: p.title, template: p.template,
    question: p.question, state: p.state, created_at: p.created_at, updated_at: p.updated_at }))); }

  function route(q) {
    q = String(q || '').trim();
    if (!q) throw new Error('先用一句话描述卡点');
    const low = q.toLowerCase();
    const scored = tpls().map(t => {
      const matched = (t.keywords || []).filter(k => low.indexOf(String(k).toLowerCase()) >= 0);
      return { t, matched, score: matched.length };
    }).filter(x => x.score > 0).sort((a, b) => b.score - a.score).slice(0, 3);
    const list = (scored.length ? scored : tpls().slice(0, 1).map(t => ({ t, matched: [], score: 0 })));
    return {
      note: '演示版按关键词匹配模板，只做线索；真实版本逻辑相同，但模板与来源会随版本更新。',
      matches: list.map(({ t, matched }) => ({
        template: t.id, name: t.name, span: t.span, goal: t.goal, matched,
        stages: (t.stages || []).map(s => ({ name: s.name, deliverable: s.deliverable, why: s.detail }))
      }))
    };
  }

  /* ---------- 路由 ---------- */
  const ok = v => Promise.resolve(v);
  const fail = msg => Promise.reject(new Error(msg));
  const now = () => new Date().toISOString().slice(0, 16).replace('T', ' ');

  window.API = {
    get(path) {
      const u = new URL(path, location.href);
      const p = u.pathname, q = u.searchParams;
      if (p === '/api/learning/overview') {
        const d = JSON.parse(JSON.stringify(D.learning || {}));
        if (q.get('force') === '1') d.github = Object.assign({}, d.github, { stale: true });
        return ok(d);
      }
      if (p === '/api/learning/progress') return ok(progress());
      if (p === '/api/workflow/templates') return ok(D.workflow || { templates: [], notice: '' });
      if (p === '/api/workflow/projects') return ok(projects());
      if (p === '/api/workflow/stats') return ok({ projects: (projects().projects || []).length });
      if (/^\/api\/workflow\/projects\/[\w-]+$/.test(p)) {
        const id = p.split('/').pop();
        const one = (projects().projects || []).find(x => x.id === id);
        return one ? ok(one) : fail('项目不存在');
      }
      if (p === '/api/kb/books') return ok({ books: books(), notice: '演示版：教材为示例文本，非真实教材原文。' });
      if (/^\/api\/kb\/books\/[\w-]+\/cite$/.test(p)) {
        const id = p.split('/')[4];
        try { return ok(bookCite(id, q.get('page'))); } catch (e) { return fail(e.message); }
      }
      if (p === '/api/kb/search') return ok(search(q.get('q') || '', q.get('book'), Number(q.get('limit') || 8)));
      if (p === '/api/kb/answer') return ok(answer(q.get('q') || '', q.get('book'), Number(q.get('limit') || 5)));
      if (p === '/api/kb/compare') return ok(compare(q.get('q') || '', q.get('book')));
      if (p === '/api/kb/graph') return ok(graph(q.get('book')));
      if (p === '/api/kb/stats') return ok({ books: KB.books.length, chunks: KB.chunks.length });
      if (p === '/api/kb/concept') {
        const name = q.get('name') || '';
        const s = search(name, q.get('book'), 6);
        const g = graph(q.get('book'));
        const rel = [];
        g.edges.forEach(e => { if (e.source === name && rel.indexOf(e.target) < 0) rel.push(e.target); if (e.target === name && rel.indexOf(e.source) < 0) rel.push(e.source); });
        return ok({ name, hits: s.results, related: rel.slice(0, 8), notice: '演示版概念与出处基于示例文本。' });
      }
      if (/^\/api\/kb\/chunk\/[\w-]+$/.test(p)) {
        try { return ok(chunkDetail(p.split('/').pop())); } catch (e) { return fail(e.message); }
      }
      if (p === '/api/datasets/overview') return ok(D.datasets.overview);
      if (p === '/api/datasets') return ok(datasetSearch(q.get('q') || '', q.get('category'), q.get('access'), Number(q.get('limit') || 12)));
      if (p === '/api/journals/lookup') return ok({ crossref: [], openalex: [], local: [], letpub: null,
        errors: ['演示版未联网查询期刊库；本地版会调用 Crossref / OpenAlex 公开接口'] });
      return fail('演示版未提供该接口：' + p);
    },
    post(path, body) {
      body = body || {};
      if (path === '/api/learning/progress') {
        try { return ok(setProgress(body)); } catch (e) { return fail(e.message); }
      }
      if (path === '/api/workflow/route') {
        try { return ok(route(body.question)); } catch (e) { return fail(e.message); }
      }
      if (path === '/api/workflow/projects') {
        if (!String(body.title || '').trim()) return fail('请填写项目名称');
        const list = read(KEY_WF, []);
        const p = { id: 'wf' + Date.now().toString(36), title: String(body.title).trim(),
          template: body.template || 'topic', question: body.question || '',
          state: { done: {} }, created_at: now(), updated_at: now() };
        list.unshift(p); saveProjects(list);
        return ok(decorate(p));
      }
      const m = path.match(/^\/api\/workflow\/projects\/([\w-]+)\/stage$/);
      if (m) {
        const list = read(KEY_WF, []);
        const p = list.find(x => x.id === m[1]);
        if (!p) return fail('项目不存在');
        p.state = p.state || { done: {} };
        p.state.done = p.state.done || {};
        const st = p.state.done[body.stage_id] || {};
        if (body.done !== undefined) st.done = !!body.done;
        if (body.note !== undefined) st.note = body.note;
        if (body.artifact !== undefined) st.artifact = body.artifact;
        p.state.done[body.stage_id] = st;
        p.updated_at = now();
        saveProjects(list);
        return ok(decorate(p));
      }
      if (path === '/api/kb/books') {
        try { return ok(addBook(body)); } catch (e) { return fail(e.message); }
      }
      return fail('演示版未提供该接口：' + path);
    },
    put(path, body) {
      const m = path.match(/^\/api\/kb\/books\/([\w-]+)$/);
      if (m) {
        const b = findBook(m[1]);
        if (!b) return fail('教材不存在');
        ['title', 'author', 'publisher', 'place', 'year'].forEach(k => {
          if (body && body[k] !== undefined) b[k] = String(body[k] || '').slice(0, 120);
        });
        if (body && body.page_offset !== undefined) b.page_offset = Math.max(-50, Math.min(200, Number(body.page_offset) || 0));
        return ok(b);
      }
      return fail('演示版未提供该接口：' + path);
    },
    del(path) {
      const m = path.match(/^\/api\/kb\/books\/([\w-]+)$/);
      if (m) {
        const i = KB.books.findIndex(b => b.id === m[1]);
        if (i >= 0) KB.books.splice(i, 1);
        for (let j = KB.chunks.length - 1; j >= 0; j--) if (KB.chunks[j].book_id === m[1]) KB.chunks.splice(j, 1);
        return ok({ ok: true });
      }
      const w = path.match(/^\/api\/workflow\/projects\/([\w-]+)$/);
      if (w) {
        saveProjects(read(KEY_WF, []).filter(x => x.id !== w[1]));
        return ok({ ok: true });
      }
      return fail('演示版未提供该接口：' + path);
    }
  };
})();
