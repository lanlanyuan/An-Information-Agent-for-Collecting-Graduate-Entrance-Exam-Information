/* 文献库 */
(function () {
  const { esc, icon, fmtDate, statusPill, empty, toast, modal, confirm, setBusy } = UI;

  function themeOf(id) {
    const list = (App.boot && App.boot.themes) || [];
    return list.find(t => t.id === id) || { name: '其他', color: '#7c8794' };
  }

  window.Views.library = {
    title: '文献库',
    subtitle: '集中管理题录、关键点与批注',
    async render(el) {
      const meta = this;
      let papers = [], edges = [], current = null, filter = 'all', sort = 'year_desc', q = '';
      el.innerHTML = '<div class="loading"><span class="spin"></span>读取文献库…</div>';
      try {
        const [ps, es] = await Promise.all([API.get('/api/papers'), API.get('/api/edges')]);
        papers = ps; edges = es;
      } catch (e) {
        el.innerHTML = '<div class="alert">加载失败：' + esc(e.message) + '</div>'; return;
      }

      el.innerHTML =
        '<div class="lib-toolbar">' +
          '<div class="searchbox">' + icon('search') + '<input id="lib-q" placeholder="搜索标题 / 作者 / 期刊…"></div>' +
          '<div class="seg" id="lib-filter">' +
            ['all|全部', 'unread|未读', 'reading|在读', 'done|精读'].map(x => {
              const v = x.split('|');
              return '<button data-f="' + v[0] + '" class="' + (v[0] === 'all' ? 'active' : '') + '">' + v[1] + '</button>';
            }).join('') +
          '</div>' +
          '<select class="select" id="lib-sort" style="width:120px">' +
            '<option value="year_desc">年份 ↓</option><option value="year_asc">年份 ↑</option>' +
            '<option value="title">标题</option><option value="venue">期刊</option>' +
          '</select>' +
          '<div class="spacer"></div>' +
          '<button class="btn" id="lib-analyze">' + icon('star') + '智能分析</button>' +
          '<button class="btn" id="lib-import">' + icon('upload') + '导入题录</button>' +
          '<button class="btn primary" id="lib-add">' + icon('plus') + '新增文献</button>' +
        '</div>' +
        '<div class="lib-layout">' +
          '<div><div class="papers-grid" id="papers-grid"></div></div>' +
          '<aside class="detail-panel" id="detail-panel"><div class="empty" style="padding:70px 20px">' +
            '<div class="empty-ico">' + icon('book') + '</div><b style="font-size:13px">选择一篇文献</b>' +
            '<p>查看摘要、关键点、批注与关联关系。</p></div></aside>' +
        '</div>';

      function filtered() {
        let list = papers.slice();
        if (filter !== 'all') list = list.filter(p => p.status === filter);
        if (q) {
          const s = q.toLowerCase();
          list = list.filter(p => (p.title + ' ' + p.authors + ' ' + p.venue + ' ' + p.keypoints).toLowerCase().includes(s));
        }
        list.sort((a, b) => {
          if (sort === 'year_asc') return (a.year || 0) - (b.year || 0);
          if (sort === 'title') return String(a.title).localeCompare(String(b.title), 'zh');
          if (sort === 'venue') return String(a.venue).localeCompare(String(b.venue), 'zh');
          return (b.year || 0) - (a.year || 0);
        });
        return list;
      }

      function paintGrid() {
        const list = filtered();
        const grid = el.querySelector('#papers-grid');
        if (!list.length) {
          grid.innerHTML = '<div style="grid-column:1/-1">' + empty('book', '没有匹配的文献', '换一个筛选条件，或导入新的题录。') + '</div>';
          return;
        }
        grid.innerHTML = list.map(p => {
          const t = themeOf(p.theme);
          return '<div class="paper-card ' + (current && current.id === p.id ? 'selected' : '') + '" data-id="' + esc(p.id) + '">' +
            '<div class="pc-top"><span class="pill"><i class="theme-dot" style="background:' + t.color + '"></i>' + esc(t.name) + '</span>' + statusPill(p.status) + '</div>' +
            '<h4>' + esc(p.title) + '</h4>' +
            '<div class="pc-meta">' + esc(p.authors || '未填写作者') + '</div>' +
            '<div class="pc-foot"><span class="pc-meta">' + esc(p.venue || '未填写期刊') + ' · ' + (p.year || '—') + '</span>' +
            '<span class="muted tiny">' + icon('arrow') + '</span></div></div>';
        }).join('');
        grid.querySelectorAll('.paper-card').forEach(card => card.addEventListener('click', () => select(card.dataset.id)));
      }

      async function select(id) {
        current = papers.find(p => p.id === id) || null;
        paintGrid();
        const panel = el.querySelector('#detail-panel');
        if (!current) return;
        panel.innerHTML = '<div class="loading"><span class="spin"></span>读取详情…</div>';
        let notes = [];
        try { notes = await API.get('/api/papers/' + current.id + '/notes'); } catch (e) { /* ignore */ }
        const t = themeOf(current.theme);
        const related = edges.filter(e => e.source === current.id || e.target === current.id).map(e => {
          const other = papers.find(p => p.id === (e.source === current.id ? e.target : e.source));
          const dir = e.source === current.id ? '→' : '←';
          return { ...e, other, dir };
        }).filter(x => x.other);
        const edgeName = { cites: '引用', extends: '方法拓展', contradicts: '结论反驳', basis: '理论基础', compares: '对比' };
        panel.innerHTML =
          '<div class="dp-head"><div class="dp-title">' + esc(current.title) + '</div>' +
            '<div class="dp-meta">' + esc(current.authors || '—') + '</div>' +
            '<div style="margin-top:8px;display:flex;gap:6px;flex-wrap:wrap">' + statusPill(current.status) +
              '<span class="pill"><i class="theme-dot" style="background:' + t.color + '"></i>' + esc(t.name) + '</span>' +
              '<span class="pill">' + esc(current.venue || '—') + ' ' + (current.year || '') + '</span></div>' +
            '<div style="display:flex;gap:4px;margin-top:10px">' +
              '<button class="btn sm" id="dp-edit">' + icon('edit') + '编辑</button>' +
              '<button class="btn sm" id="dp-status">' + icon('check') + '更新状态</button>' +
              '<button class="btn sm" id="dp-note">' + icon('plus') + '批注</button>' +
              '<button class="btn sm danger" id="dp-del">' + icon('trash') + '</button>' +
            '</div></div>' +
          '<div class="dp-body">' +
            (current.doi ? '<div class="dp-meta" style="margin-bottom:10px">DOI：' + esc(current.doi) + '</div>' : '') +
            '<div class="dp-section"><h5>摘要</h5><div class="text">' + esc(current.abstract || '暂无摘要') + '</div></div>' +
            '<div class="dp-section"><h5>关键点</h5><div class="text">' + esc(current.keypoints || '还没有关键点，点「智能分析」自动生成。') + '</div></div>' +
            '<div class="dp-section"><h5>我的笔记</h5><div class="text">' + esc(current.notes || '暂无笔记') + '</div></div>' +
            '<div class="dp-section"><h5>批注（' + notes.length + '）</h5><div class="notes-list">' +
              (notes.length ? notes.map(n => '<div class="note-item"><b>' + (n.kind === 'question' ? '疑问' : n.kind === 'todo' ? '待办' : '想法') + ' · ' + esc(fmtDate(n.created_at)) + '</b>' +
                (n.quote ? '<div class="quote">「' + esc(n.quote) + '」</div>' : '') + esc(n.body) +
                ' <button class="mini-btn" data-delnote="' + esc(n.id) + '" style="float:right">' + icon('trash') + '</button></div>').join('')
                : '<span class="muted tiny">还没有批注。</span>') + '</div></div>' +
            '<div class="dp-section"><h5>关联文献（' + related.length + '）</h5>' +
              (related.length ? related.map(r => '<div class="related-item" data-rel="' + esc(r.other.id) + '"><span class="pill">' + esc(edgeName[r.type] || r.type) + '</span><span>' + r.dir + ' ' + esc(r.other.title) + '</span></div>').join('')
                : '<span class="muted tiny">还没有建立关系，可在「逻辑网络」里添加。</span>') + '</div>' +
          '</div>';

        panel.querySelector('#dp-edit').addEventListener('click', () => editPaper(current));
        panel.querySelector('#dp-del').addEventListener('click', () => confirm('删除文献', '将同时删除它的批注与关联关系，确定吗？', async () => {
          await API.del('/api/papers/' + current.id);
          papers = papers.filter(p => p.id !== current.id);
          current = null;
          paintGrid();
          panel.innerHTML = '<div class="empty" style="padding:70px 20px"><div class="empty-ico">' + icon('book') + '</div><b style="font-size:13px">已删除</b><p>选择另一篇文献继续。</p></div>';
          toast('文献已删除', 'ok');
          App.refreshBoot();
        }));
        panel.querySelector('#dp-status').addEventListener('click', async () => {
          const order = ['unread', 'reading', 'done'];
          const next = order[(order.indexOf(current.status) + 1) % order.length];
          await API.put('/api/papers/' + current.id, { status: next });
          current.status = next;
          const idx = papers.findIndex(p => p.id === current.id);
          if (idx >= 0) papers[idx] = current;
          select(current.id);
          toast('状态已更新为「' + ({ unread: '未读', reading: '在读', done: '精读' })[next] + '」', 'ok');
        });
        panel.querySelector('#dp-note').addEventListener('click', () => addNote(current, () => select(current.id)));
        panel.querySelectorAll('[data-rel]').forEach(x => x.addEventListener('click', () => select(x.dataset.rel)));
        panel.querySelectorAll('[data-delnote]').forEach(x => x.addEventListener('click', async () => {
          await API.del('/api/notes/' + x.dataset.delnote);
          select(current.id);
        }));
      }

      function addNote(paper, done) {
        modal({
          title: '添加批注',
          body:
            '<div class="field"><label>引用原文（可选）</label><input class="input" id="n-quote" placeholder="粘贴需要批注的句子"></div>' +
            '<div class="field"><label>类型</label><select class="select" id="n-kind"><option value="idea">想法</option><option value="question">疑问</option><option value="todo">待办</option></select></div>' +
            '<div class="field"><label>批注内容</label><textarea class="textarea" id="n-body" rows="4" placeholder="这段说明了什么？和你的研究有什么关系？"></textarea></div>',
          footer: '<button class="btn" data-close="1">取消</button><button class="btn primary" id="n-save">保存批注</button>',
          onMount: (root, close) => {
            root.querySelector('#n-save').addEventListener('click', async () => {
              const body = root.querySelector('#n-body').value.trim();
              if (!body) return toast('批注内容不能为空', 'err');
              try {
                await API.post('/api/notes', {
                  paper_id: paper.id, quote: root.querySelector('#n-quote').value.trim(),
                  body: body, kind: root.querySelector('#n-kind').value
                });
                close(); toast('批注已保存', 'ok'); done && done();
              } catch (e) { toast(e.message, 'err'); }
            });
          }
        });
      }

      function paperForm(p) {
        const themes = (App.boot && App.boot.themes) || [];
        const val = (k, d) => esc(p && p[k] !== undefined ? p[k] : (d || ''));
        return '<div class="field"><label>标题 *</label><input class="input" id="f-title" value="' + val('title') + '" placeholder="论文标题"></div>' +
          '<div class="field-row"><div class="field"><label>作者</label><input class="input" id="f-authors" value="' + val('authors') + '" placeholder="Author A., Author B."></div>' +
          '<div class="field"><label>年份</label><input class="input" id="f-year" type="number" value="' + val('year', new Date().getFullYear()) + '"></div></div>' +
          '<div class="field-row"><div class="field"><label>期刊 / 会议</label><input class="input" id="f-venue" value="' + val('venue') + '"></div>' +
          '<div class="field"><label>DOI</label><input class="input" id="f-doi" value="' + val('doi') + '" placeholder="10.xxxx/xxxxx"></div></div>' +
          '<div class="field-row"><div class="field"><label>主题</label><select class="select" id="f-theme">' +
            themes.map(t => '<option value="' + t.id + '"' + (p && p.theme === t.id ? ' selected' : '') + '>' + esc(t.name) + '</option>').join('') + '</select></div>' +
          '<div class="field"><label>状态</label><select class="select" id="f-status">' +
            [['unread', '未读'], ['reading', '在读'], ['done', '精读']].map(s => '<option value="' + s[0] + '"' + (p && p.status === s[0] ? ' selected' : '') + '>' + s[1] + '</option>').join('') + '</select></div></div>' +
          '<div class="field"><label>摘要</label><textarea class="textarea" id="f-abstract" rows="4">' + val('abstract') + '</textarea></div>' +
          '<div class="field"><label>关键点（每行一条）</label><textarea class="textarea" id="f-keypoints" rows="3">' + val('keypoints') + '</textarea></div>' +
          '<div class="field"><label>我的笔记</label><textarea class="textarea" id="f-notes" rows="2">' + val('notes') + '</textarea></div>';
      }

      function editPaper(p) {
        modal({
          title: p ? '编辑文献' : '新增文献', wide: true,
          body: paperForm(p),
          footer: '<button class="btn" data-close="1">取消</button><button class="btn primary" id="f-save">保存</button>',
          onMount: (root, close) => {
            root.querySelector('#f-save').addEventListener('click', async () => {
              const payload = {
                title: root.querySelector('#f-title').value.trim(),
                authors: root.querySelector('#f-authors').value.trim(),
                year: Number(root.querySelector('#f-year').value) || 0,
                venue: root.querySelector('#f-venue').value.trim(),
                doi: root.querySelector('#f-doi').value.trim(),
                theme: root.querySelector('#f-theme').value,
                status: root.querySelector('#f-status').value,
                abstract: root.querySelector('#f-abstract').value.trim(),
                keypoints: root.querySelector('#f-keypoints').value.trim(),
                notes: root.querySelector('#f-notes').value.trim()
              };
              if (!payload.title) return toast('标题不能为空', 'err');
              try {
                if (p) await API.put('/api/papers/' + p.id, payload);
                else await API.post('/api/papers', payload);
                close(); toast(p ? '文献已更新' : '文献已添加', 'ok');
                reload();
              } catch (e) { toast(e.message, 'err'); }
            });
          }
        });
      }

      function importDialog() {
        modal({
          title: '导入题录', wide: true,
          body: '<div class="alert info">支持 BibTeX、RIS 与 DOI 列表。导入后可点「智能分析」自动补全主题与关键点。</div>' +
            '<div class="field"><label>格式</label><select class="select" id="im-fmt"><option value="bibtex">BibTeX</option><option value="ris">RIS</option><option value="doi">DOI 列表（每行一个）</option></select></div>' +
            '<div class="field"><label>粘贴内容</label><textarea class="textarea" id="im-text" rows="12" placeholder="@article{...} 或 TY  - JOUR ..."></textarea></div>',
          footer: '<button class="btn" data-close="1">取消</button><button class="btn primary" id="im-go">导入</button>',
          onMount: (root, close) => {
            root.querySelector('#im-go').addEventListener('click', async (e) => {
              const btn = e.currentTarget;
              const text = root.querySelector('#im-text').value.trim();
              if (!text) return toast('请先粘贴题录内容', 'err');
              setBusy(btn, true, '导入中…');
              try {
                const res = await API.post('/api/papers/import', { format: root.querySelector('#im-fmt').value, text: text });
                close(); toast('成功导入 ' + res.created + ' 篇文献', 'ok'); reload();
              } catch (err) { toast(err.message, 'err'); setBusy(btn, false); }
            });
          }
        });
      }

      async function reload() {
        try {
          const [ps, es] = await Promise.all([API.get('/api/papers'), API.get('/api/edges')]);
          papers = ps; edges = es;
          paintGrid();
          if (current) select(current.id);
          App.refreshBoot();
          App.cache.papers = null;
        } catch (e) { toast(e.message, 'err'); }
      }

      el.querySelector('#lib-q').addEventListener('input', UI.debounce((e) => { q = e.target.value.trim(); paintGrid(); }, 180));
      el.querySelectorAll('#lib-filter button').forEach(b => b.addEventListener('click', () => {
        filter = b.dataset.f;
        el.querySelectorAll('#lib-filter button').forEach(x => x.classList.toggle('active', x === b));
        paintGrid();
      }));
      el.querySelector('#lib-sort').addEventListener('change', (e) => { sort = e.target.value; paintGrid(); });
      el.querySelector('#lib-add').addEventListener('click', () => editPaper(null));
      el.querySelector('#lib-import').addEventListener('click', importDialog);
      el.querySelector('#lib-analyze').addEventListener('click', async (e) => {
        const btn = e.currentTarget;
        setBusy(btn, true, '分析中…');
        try {
          const res = await API.post('/api/papers/analyze', {});
          toast('已分析 ' + res.updated + ' 篇文献', 'ok');
          await reload();
        } catch (err) { toast(err.message, 'err'); }
        setBusy(btn, false);
      });

      paintGrid();
      if (papers.length) select(papers[0].id);
      window.Views.library.focus = (payload) => {
        if (payload && payload.id) select(payload.id);
      };
      meta._select = select;
    }
  };
})();
