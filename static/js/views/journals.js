/* 期刊与投稿 */
(function () {
  const { esc, icon, toast, modal, confirm, setBusy, empty, statusPill } = UI;

  const STAGES = ['准备中', '已投稿', '外审', '返修', '录用'];

  window.Views.journals = {
    title: '期刊与投稿',
    subtitle: '分区、影响因子与投稿进度',
    async render(el) {
      el.innerHTML = '<div class="loading"><span class="spin"></span>加载期刊库…</div>';
      let journals = [], subs = [];
      try {
        const [js, ss] = await Promise.all([API.get('/api/journals'), API.get('/api/submissions')]);
        journals = js; subs = ss;
      } catch (e) {
        el.innerHTML = '<div class="alert">加载失败：' + esc(e.message) + '</div>'; return;
      }
      let q = '', field = 'all', jcr = 'all';

      el.innerHTML =
        '<div class="card" style="margin-bottom:16px"><div class="card-head"><h3>在线期刊情报</h3><span class="hint">Crossref · OpenAlex · LetPub</span></div><div class="card-body">' +
          '<div class="lookup-form"><input class="input" id="lk-q" placeholder="输入期刊名或 ISSN，例如 IEEE TKDE"><button class="btn primary" id="lk-go">' + icon('search') + '查询</button></div>' +
          '<div id="lk-out"></div>' +
        '</div></div>' +
        '<div class="planner-layout">' +
          '<div class="card"><div class="card-head"><h3>期刊库</h3><span class="hint" id="j-count">' + journals.length + ' 条</span></div><div class="card-body">' +
            '<div class="toolbar" style="margin-bottom:10px">' +
              '<input class="input" id="j-q" placeholder="搜索名称 / 缩写 / 学科" style="max-width:240px">' +
              '<select class="select" id="j-field" style="width:130px"><option value="all">全部学科</option></select>' +
              '<select class="select" id="j-jcr" style="width:120px"><option value="all">全部分区</option><option>Q1</option><option>Q2</option><option>Q3</option><option>Q4</option></select>' +
              '<div class="spacer"></div><button class="btn sm" id="j-add">' + icon('plus') + '新增期刊</button>' +
            '</div>' +
            '<div class="table-wrap"><table class="table"><thead><tr><th>期刊</th><th>学科</th><th>JCR</th><th>中科院</th><th>IF</th><th>操作</th></tr></thead><tbody id="j-body"></tbody></table></div>' +
          '</div></div>' +
          '<div style="display:flex;flex-direction:column;gap:16px">' +
            '<div class="card"><div class="card-head"><h3>我的投稿</h3><button class="btn sm" id="s-add">' + icon('plus') + '新增</button></div><div class="card-body"><div class="sub-list" id="s-list"></div></div></div>' +
            '<div class="card"><div class="card-head"><h3>投稿检查清单</h3></div><div class="card-body"><div class="checklist">' +
              ['确认研究范围与期刊 aim & scope 匹配', '核对最新分区、影响因子与 APC', '查近年审稿周期与录用率经验', '按模板排版：摘要、图表、参考文献', '准备伦理审批、数据可用性声明', '检查作者署名与通讯作者信息', '准备 Cover Letter 与推荐审稿人']
                .map(x => '<label><input type="checkbox"> ' + x + '</label>').join('') +
            '</div></div></div>' +
          '</div>' +
        '</div>';

      const fields = Array.from(new Set(journals.map(j => j.field).filter(Boolean)));
      el.querySelector('#j-field').innerHTML += fields.map(f => '<option>' + esc(f) + '</option>').join('');

      function paintJournals() {
        const list = journals.filter(j => {
          if (field !== 'all' && j.field !== field) return false;
          if (jcr !== 'all' && j.jcr !== jcr) return false;
          if (q && !(j.name + ' ' + j.abbr + ' ' + j.field).toLowerCase().includes(q.toLowerCase())) return false;
          return true;
        });
        el.querySelector('#j-count').textContent = list.length + ' 条';
        const body = el.querySelector('#j-body');
        body.innerHTML = list.length ? list.map(j =>
          '<tr><td><b style="font-size:11.5px">' + esc(j.name) + '</b><div class="tiny muted">' + esc(j.abbr || '') + '</div></td>' +
          '<td>' + esc(j.field || '—') + '</td><td>' + esc(j.jcr || '—') + '</td>' +
          '<td>' + (j.cas ? j.cas + ' 区' : '—') + (j.tier ? '<div class="tiny muted">' + esc(j.tier) + '</div>' : '') + '</td>' +
          '<td>' + (j.impact == null ? '—' : j.impact) + '</td>' +
          '<td><div class="row-actions"><button class="mini-btn" data-jdel="' + j.id + '" title="删除">' + icon('trash') + '</button></div></td></tr>').join('')
          : '<tr><td colspan="6">' + empty('compass', '没有匹配的期刊', '换个关键词，或新增一条。') + '</td></tr>';
        body.querySelectorAll('[data-jdel]').forEach(b => b.addEventListener('click', () => confirm('删除期刊', '确定从期刊库移除这条记录吗？', async () => {
          await API.del('/api/journals/' + b.dataset.jdel);
          journals = journals.filter(j => String(j.id) !== b.dataset.jdel);
          paintJournals(); toast('已删除', 'ok');
        })));
      }

      function paintSubs() {
        const list = el.querySelector('#s-list');
        list.innerHTML = subs.length ? subs.map(s => {
          const idx = STAGES.indexOf(s.stage);
          return '<div class="sub-item"><div class="si-main"><b>' + esc(s.journal) + '</b><span>' + esc(s.title) + '</span>' +
            '<div class="stage-line">' + STAGES.map((_, i) => '<i class="' + (i <= idx ? 'on' : '') + '"></i>').join('') + '</div>' +
            '<div class="tiny muted" style="margin-top:5px">' + esc(s.note || '') + ' · 更新 ' + esc(s.updated_at || '') + '</div></div>' +
            '<div style="display:flex;flex-direction:column;gap:4px;align-items:flex-end">' + statusPill(s.stage) +
            '<div style="display:flex;gap:3px"><button class="mini-btn" data-snext="' + esc(s.id) + '" title="推进阶段">' + icon('arrow') + '</button>' +
            '<button class="mini-btn" data-sdel="' + esc(s.id) + '" title="删除">' + icon('trash') + '</button></div></div></div>';
        }).join('') : empty('compass', '还没有投稿记录', '记录目标期刊与阶段，方便跟进。');
        list.querySelectorAll('[data-snext]').forEach(b => b.addEventListener('click', async () => {
          const s = subs.find(x => x.id === b.dataset.snext);
          if (!s) return;
          const next = STAGES[Math.min(STAGES.length - 1, STAGES.indexOf(s.stage) + 1)];
          await API.put('/api/submissions/' + s.id, { stage: next });
          s.stage = next; s.updated_at = new Date().toISOString().slice(0, 10);
          paintSubs(); toast('已推进到「' + next + '」', 'ok');
        }));
        list.querySelectorAll('[data-sdel]').forEach(b => b.addEventListener('click', () => confirm('删除投稿记录', '确定删除这条投稿记录吗？', async () => {
          await API.del('/api/submissions/' + b.dataset.sdel);
          subs = subs.filter(x => x.id !== b.dataset.sdel);
          paintSubs(); toast('已删除', 'ok');
        })));
      }

      el.querySelector('#j-q').addEventListener('input', UI.debounce((e) => { q = e.target.value.trim(); paintJournals(); }, 160));
      el.querySelector('#j-field').addEventListener('change', (e) => { field = e.target.value; paintJournals(); });
      el.querySelector('#j-jcr').addEventListener('change', (e) => { jcr = e.target.value; paintJournals(); });
      el.querySelector('#j-add').addEventListener('click', () => {
        modal({
          title: '新增期刊',
          body: '<div class="field"><label>期刊名称 *</label><input class="input" id="jf-name"></div>' +
            '<div class="field-row"><div class="field"><label>缩写</label><input class="input" id="jf-abbr"></div><div class="field"><label>学科</label><input class="input" id="jf-field"></div></div>' +
            '<div class="field-row-3"><div class="field"><label>JCR</label><select class="select" id="jf-jcr"><option>Q1</option><option>Q2</option><option>Q3</option><option>Q4</option><option>—</option></select></div>' +
            '<div class="field"><label>中科院</label><select class="select" id="jf-cas"><option value="1">1 区</option><option value="2">2 区</option><option value="3">3 区</option><option value="4">4 区</option><option value="0">—</option></select></div>' +
            '<div class="field"><label>IF</label><input class="input" id="jf-if" type="number" step="0.1"></div></div>' +
            '<div class="field"><label>出版商</label><input class="input" id="jf-pub"></div>',
          footer: '<button class="btn" data-close="1">取消</button><button class="btn primary" id="jf-save">保存</button>',
          onMount: (root, close) => {
            root.querySelector('#jf-save').addEventListener('click', async () => {
              const name = root.querySelector('#jf-name').value.trim();
              if (!name) return toast('期刊名称不能为空', 'err');
              try {
                await API.post('/api/journals', {
                  name: name, abbr: root.querySelector('#jf-abbr').value.trim(),
                  field: root.querySelector('#jf-field').value.trim(), jcr: root.querySelector('#jf-jcr').value,
                  cas: Number(root.querySelector('#jf-cas').value), impact: Number(root.querySelector('#jf-if').value) || null,
                  publisher: root.querySelector('#jf-pub').value.trim()
                });
                close(); journals = await API.get('/api/journals'); paintJournals(); toast('期刊已添加', 'ok');
              } catch (e) { toast(e.message, 'err'); }
            });
          }
        });
      });

      el.querySelector('#s-add').addEventListener('click', () => {
        modal({
          title: '新增投稿记录',
          body: '<div class="field"><label>目标期刊</label><input class="input" id="sf-j" list="j-list"><datalist id="j-list">' +
            journals.map(j => '<option value="' + esc(j.name) + '">').join('') + '</datalist></div>' +
            '<div class="field"><label>论文题目</label><input class="input" id="sf-t"></div>' +
            '<div class="field-row"><div class="field"><label>阶段</label><select class="select" id="sf-s">' + STAGES.map(s => '<option>' + s + '</option>').join('') + '</select></div>' +
            '<div class="field"><label>投稿日期</label><input class="input" id="sf-d" type="date"></div></div>' +
            '<div class="field"><label>备注</label><textarea class="textarea" id="sf-n" rows="3" placeholder="审稿周期、版面费、待办事项…"></textarea></div>',
          footer: '<button class="btn" data-close="1">取消</button><button class="btn primary" id="sf-save">保存</button>',
          onMount: (root, close) => {
            root.querySelector('#sf-save').addEventListener('click', async () => {
              const j = root.querySelector('#sf-j').value.trim(), t = root.querySelector('#sf-t').value.trim();
              if (!j || !t) return toast('期刊与论文题目都要填', 'err');
              try {
                await API.post('/api/submissions', { journal: j, title: t, stage: root.querySelector('#sf-s').value,
                  submitted_at: root.querySelector('#sf-d').value, note: root.querySelector('#sf-n').value.trim() });
                close(); subs = await API.get('/api/submissions'); paintSubs(); toast('投稿记录已添加', 'ok');
              } catch (e) { toast(e.message, 'err'); }
            });
          }
        });
      });

      el.querySelector('#lk-go').addEventListener('click', async (e) => {
        const query = el.querySelector('#lk-q').value.trim();
        if (!query) return toast('请输入期刊名或 ISSN', 'err');
        const btn = e.currentTarget;
        setBusy(btn, true, '查询中…');
        try {
          const r = await API.get('/api/journals/lookup?q=' + encodeURIComponent(query));
          const local = r.local || [], cr = r.crossref || [], oa = r.openalex || [], lp = r.letpub;
          el.querySelector('#lk-out').innerHTML =
            '<div class="lookup-result">' +
              '<div style="display:flex;align-items:center;gap:8px"><b>查询：' + esc(query) + '</b><span class="pill">本地 ' + local.length + '</span></div>' +
              (lp ? '<h5>LetPub 公开指标</h5><div class="lookup-source">实时影响因子：<b>' + esc(lp.impact_factor) + '</b>　CiteScore：' + esc(lp.cite_score) + '　自引率：' + esc(lp.self_citation) + '<div class="tiny muted">' + esc(lp.note) + '</div></div>' : '') +
              (local.length ? '<h5>本地期刊库</h5>' + local.map(j => '<div class="lookup-source"><b>' + esc(j.name) + '</b>（' + esc(j.abbr) + '）<br><span class="tiny muted">' + esc(j.field) + ' · ' + esc(j.jcr) + ' · ' + (j.cas ? '中科院 ' + j.cas + ' 区' : '—') + ' · IF ' + (j.impact == null ? '—' : j.impact) + '</span></div>').join('') : '') +
              (cr.length ? '<h5>Crossref</h5>' + cr.map(j => '<div class="lookup-source"><b>' + esc(j.name) + '</b><br><span class="tiny muted">' + esc(j.publisher || '—') + ' · ISSN ' + esc((j.issn || []).join(', ') || '—') + '</span></div>').join('') : '') +
              (oa.length ? '<h5>OpenAlex</h5>' + oa.map(j => '<div class="lookup-source"><b>' + esc(j.name) + '</b><br><span class="tiny muted">h-index ' + (j.h_index || 0) + ' · 作品 ' + (j.works || 0) + ' · 被引 ' + (j.cites || 0) + (j.is_oa ? ' · OA' : '') + '</span></div>').join('') : '') +
              ((r.errors || []).length ? '<div class="tiny muted" style="margin-top:8px">' + r.errors.map(esc).join('<br>') + '</div>' : '') +
              '<div class="tiny muted" style="margin-top:8px">分区与影响因子仅供参考，投稿决策请以期刊官网和官方分区表为准。</div>' +
            '</div>';
        } catch (err) { toast(err.message, 'err'); }
        setBusy(btn, false);
      });

      paintJournals();
      paintSubs();
    }
  };
})();
