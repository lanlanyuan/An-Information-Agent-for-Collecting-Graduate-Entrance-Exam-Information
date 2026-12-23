/* 论文工坊：多文献观点碰撞 + 综述拆解 */
(function () {
  const { esc, icon, toast, empty, setBusy, statusPill } = UI;

  window.Views.studio = {
    title: '论文工坊',
    subtitle: '让多篇文献互相碰撞，找出共识、分歧与空白',
    async render(el) {
      el.innerHTML = '<div class="loading"><span class="spin"></span>加载文献…</div>';
      let papers = [];
      try { papers = await API.get('/api/papers'); } catch (e) {
        el.innerHTML = '<div class="alert">加载失败：' + esc(e.message) + '</div>'; return;
      }
      const selected = new Set(papers.map(p => p.id));

      el.innerHTML =
        '<div class="studio-layout">' +
          '<div class="card"><div class="card-head"><h3>选择文献</h3><span class="hint" id="pick-count">' + papers.length + ' 篇</span></div>' +
            '<div class="card-body">' +
              '<div style="display:flex;gap:8px;align-items:center;margin-bottom:6px">' +
                '<button class="btn sm" id="pick-all">全选</button><button class="btn sm" id="pick-none">清空</button>' +
              '</div><div class="pick-list" id="pick-list">' +
                papers.map(p => '<label class="pick-row"><input type="checkbox" data-pid="' + esc(p.id) + '" checked>' +
                  '<span><b>' + esc(p.title) + '</b><span>' + esc(p.venue || '—') + ' · ' + (p.year || '') + '</span></span></label>').join('') +
              '</div></div></div>' +
          '<div class="studio-main">' +
            '<div class="collide-hero"><div><h3>观点碰撞</h3><p>比较所选文献的关键词、主题与转折表述，生成共识、可能分歧和研究空白。规则驱动，结果用于提示，不替代原文核对。</p></div>' +
              '<button class="btn primary" id="run-collide">' + icon('bolt') + '运行分析</button></div>' +
            '<div id="collide-out"></div>' +
            '<div class="card"><div class="card-head"><h3>综述拆解</h3><span class="hint">按主题生成写作骨架</span></div><div class="card-body">' +
              '<div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px">' +
                '<button class="btn" id="run-outline">' + icon('doc') + '生成提纲</button>' +
                '<button class="btn ghost" id="copy-outline" disabled>' + icon('link') + '复制</button>' +
                '<button class="btn ghost" id="push-outline" disabled>' + icon('send') + '推送到飞书文档</button>' +
              '</div>' +
              '<div id="outline-out"><div class="empty" style="padding:26px"><div class="empty-ico">' + icon('pen') + '</div><p>选择文献后生成综述结构草稿。</p></div></div>' +
            '</div></div>' +
            '<div class="card"><div class="card-head"><h3>综述写作检查清单</h3></div><div class="card-body"><div class="checklist">' +
              ['每个主题下都有「代表工作 + 转折点 + 当前状态」', '明确区分作者主张与自己的判断', '至少指出一个可验证的研究空白', '方法对比表包含数据、指标与局限', '参考文献格式统一（GB/T 7714 或期刊要求）', '避免只罗列不比较的「文献清单式」写法']
                .map(x => '<label><input type="checkbox"> ' + x + '</label>').join('') +
            '</div></div></div>' +
          '</div>' +
        '</div>';

      const list = el.querySelector('#pick-list');
      function ids() {
        return Array.from(list.querySelectorAll('input:checked')).map(x => x.dataset.pid);
      }
      function count() {
        const n = ids().length;
        el.querySelector('#pick-count').textContent = n + ' / ' + papers.length + ' 篇';
      }
      list.addEventListener('change', count);
      el.querySelector('#pick-all').addEventListener('click', () => { list.querySelectorAll('input').forEach(x => x.checked = true); count(); });
      el.querySelector('#pick-none').addEventListener('click', () => { list.querySelectorAll('input').forEach(x => x.checked = false); count(); });

      const out = el.querySelector('#collide-out');
      let lastOutline = '';

      function paperLabel(id) {
        const p = papers.find(x => x.id === id);
        return p ? p.title : id;
      }

      el.querySelector('#run-collide').addEventListener('click', async (e) => {
        const chosen = ids();
        if (chosen.length < 2) return toast('至少选择两篇文献', 'err');
        const btn = e.currentTarget;
        setBusy(btn, true, '分析中…');
        try {
          const r = await API.post('/api/studio/collide', { ids: chosen });
          out.innerHTML =
            '<div class="card"><div class="card-head"><h3>碰撞结果</h3><span class="hint">' + chosen.length + ' 篇文献</span></div><div class="card-body">' +
              '<div class="alert info">' + esc(r.summary) + '</div>' +
              '<div class="dp-section"><h5>主题分布</h5><div class="theme-cards">' +
                r.themes.map(t => '<div class="theme-card"><div class="tc-bar" style="background:' + t.color + '"></div><b>' + esc(t.name) + '</b><span>' + t.count + ' 篇</span></div>').join('') +
              '</div></div>' +
              '<div class="dp-section"><h5>共同关键词</h5><div class="shared-cloud">' +
                (r.shared.length ? r.shared.map(s => '<span class="shared-word">' + esc(s.word) + '<i>×' + s.count + '</i></span>').join('') : '<span class="muted tiny">没有出现两次以上的关键词，可能主题较分散。</span>') +
              '</div></div>' +
              (r.matrix.length ? '<div class="dp-section"><h5>关键词 × 文献矩阵</h5><div class="table-wrap"><table class="table matrix-table"><thead><tr><th>关键词</th>' +
                chosen.map((id, i) => '<th>P' + (i + 1) + '</th>').join('') + '</tr></thead><tbody>' +
                r.matrix.map(row => '<tr><td>' + esc(row.keyword) + '</td>' + row.cells.map(c => '<td><span class="matrix-dot ' + (c ? 'on' : '') + '"></span></td>').join('') + '</tr>').join('') +
                '</tbody></table></div><div class="tiny muted" style="margin-top:6px">' + chosen.map((id, i) => 'P' + (i + 1) + ' = ' + esc(paperLabel(id).slice(0, 26))).join('　') + '</div></div>' : '') +
              (r.conflicts.length ? '<div class="dp-section"><h5>可能的结论张力（需核对原文）</h5>' +
                r.conflicts.map(c => '<div class="conflict-item"><b>' + esc(c.a_title) + ' ↔ ' + esc(c.b_title) + '</b><p>' + esc(c.note) + '<br>共享词：' + esc(c.keywords.join('、')) + '</p></div>').join('') + '</div>' : '') +
              (r.gaps.length ? '<div class="dp-section"><h5>研究空白候选</h5>' + r.gaps.map(g => '<span class="tag amber">' + esc(g.name) + '（仅 1 篇）</span>').join('') + '</div>' : '') +
            '</div></div>';
        } catch (err) { toast(err.message, 'err'); }
        setBusy(btn, false);
      });

      el.querySelector('#run-outline').addEventListener('click', async (e) => {
        const chosen = ids();
        if (!chosen.length) return toast('先选择文献', 'err');
        const btn = e.currentTarget;
        setBusy(btn, true, '生成中…');
        try {
          const r = await API.post('/api/studio/outline', { ids: chosen });
          lastOutline = r.markdown;
          el.querySelector('#outline-out').innerHTML = '<div class="outline-box">' + esc(r.markdown) + '</div>';
          el.querySelector('#copy-outline').disabled = false;
          el.querySelector('#push-outline').disabled = false;
        } catch (err) { toast(err.message, 'err'); }
        setBusy(btn, false);
      });

      el.querySelector('#copy-outline').addEventListener('click', async () => {
        try { await navigator.clipboard.writeText(lastOutline); toast('提纲已复制', 'ok'); }
        catch (e) { toast('复制失败，请手动选择文本', 'err'); }
      });

      el.querySelector('#push-outline').addEventListener('click', async (e) => {
        const chosen = ids();
        const btn = e.currentTarget;
        setBusy(btn, true, '推送中…');
        try {
          const r = await API.post('/api/feishu/doc', { kind: 'outline', ids: chosen });
          toast('已创建飞书文档：' + (r.document_id || ''), 'ok');
        } catch (err) { toast(err.message, 'err'); }
        setBusy(btn, false);
      });

      count();
    }
  };
})();
