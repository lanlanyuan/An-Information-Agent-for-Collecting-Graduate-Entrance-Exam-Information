/* 科研工作流：任务路由 → 阶段模板 → 检查清单 → 产出 */
(function () {
  const { esc, icon, toast, modal, confirm, setBusy, empty } = UI;

  const EXAMPLES = ['我的综述读不下去了，怎么收敛', '样本量算不出来，实验该怎么设计', '想开始一个选题，但不确定有没有空白', '数据清洗完不知道怎么做稳健性检验'];

  window.Views.workflow = {
    title: '科研工作流',
    subtitle: '把研究拆成可执行阶段，每步都有来源',
    async render(el) {
      el.innerHTML = '<div class="loading"><span class="spin"></span>加载流程模板…</div>';
      let tpls, projs;
      try {
        const [t, p] = await Promise.all([API.get('/api/workflow/templates'), API.get('/api/workflow/projects')]);
        tpls = t; projs = p;
      } catch (e) {
        el.innerHTML = '<div class="alert">加载失败：' + esc(e.message) + '</div>';
        return;
      }
      const TPL = {};
      tpls.templates.forEach(t => { TPL[t.id] = t; });
      let current = null;

      el.innerHTML =
        '<div class="notice"><span class="notice-dot"></span><div>' + esc(tpls.notice) +
          '<b>模板只是行动清单，不是结论；请对照来源链接与导师意见自行核实。</b></div></div>' +
        '<div class="wf-layout">' +
          '<div class="wf-left">' +
            '<div class="card"><div class="card-head"><h3>任务路由</h3><span class="hint">一句话描述卡点</span></div><div class="card-body">' +
              '<textarea class="textarea" id="wf-q" rows="3" placeholder="例如：综述读了 40 篇还是写不出缺口，下一步该做什么？"></textarea>' +
              '<div class="wf-examples">' + EXAMPLES.map(x => '<button class="chip" data-ex="' + esc(x) + '">' + esc(x) + '</button>').join('') + '</div>' +
              '<div style="display:flex;gap:8px;margin-top:10px"><button class="btn primary" id="wf-go">' + icon('bolt') + '匹配工作流</button>' +
              '<button class="btn" id="wf-new">' + icon('plus') + '直接建项目</button></div>' +
              '<div id="wf-out"></div>' +
            '</div></div>' +
            '<div class="card" style="margin-top:16px"><div class="card-head"><h3>我的科研项目</h3><span class="hint" id="wf-count"></span></div>' +
              '<div class="card-body"><div class="wf-projects" id="wf-projects"></div></div></div>' +
          '</div>' +
          '<div class="card wf-detail" id="wf-detail"></div>' +
        '</div>';

      const out = el.querySelector('#wf-out');
      const detail = el.querySelector('#wf-detail');

      function paintProjects() {
        const list = projs.projects || [];
        el.querySelector('#wf-count').textContent = list.length + ' 个';
        el.querySelector('#wf-projects').innerHTML = list.length ? list.map(p =>
          '<button class="wf-proj" data-open="' + esc(p.id) + '">' +
            '<div class="wf-proj-top"><b>' + esc(p.title) + '</b><span class="tiny muted">' + esc((TPL[p.template] || {}).name || p.template) + '</span></div>' +
            '<div class="progress"><i style="width:' + p.progress.percent + '%"></i></div>' +
            '<div class="tiny muted">' + p.progress.done + '/' + p.progress.total + ' 阶段 · 更新 ' + esc(p.updated_at || '') + '</div>' +
          '</button>').join('') : empty('target', '还没有项目', '先做一次任务路由，或直接建一个。');
        el.querySelectorAll('[data-open]').forEach(b => b.addEventListener('click', () => openProject(b.dataset.open)));
      }

      async function openProject(id) {
        detail.innerHTML = '<div class="loading"><span class="spin"></span>加载项目…</div>';
        let proj;
        try { proj = await API.get('/api/workflow/projects/' + id); } catch (e) {
          detail.innerHTML = '<div class="alert">' + esc(e.message) + '</div>'; return;
        }
        current = proj;
        const tpl = proj.template_detail || {};
        const done = (proj.state && proj.state.done) || {};
        detail.innerHTML =
          '<div class="card-head"><h3>' + esc(proj.title) + '</h3>' +
            '<div style="display:flex;gap:6px"><button class="mini-btn" id="wf-del" title="删除">' + icon('trash') + '</button></div></div>' +
          '<div class="card-body">' +
            '<div class="wf-meta"><span class="pill">' + esc(tpl.name || '') + '</span>' +
              '<span class="tiny muted">' + esc(tpl.span || '') + ' · 进度 ' + proj.progress.percent + '%</span></div>' +
            (proj.question ? '<p class="tiny muted" style="margin:8px 0">待解决的问题：' + esc(proj.question) + '</p>' : '') +
            '<div class="progress" style="margin:8px 0 14px"><i style="width:' + proj.progress.percent + '%"></i></div>' +
            '<div class="flow-steps">' + (tpl.stages || []).map((s, i) => {
              const st = done[s.id] || {};
              return '<div class="flow-step ' + (st.done ? 'done' : '') + '">' +
                '<div class="fs-head"><span class="fs-idx">' + (i + 1) + '</span>' +
                  '<div class="fs-main"><b>' + esc(s.name) + '</b><span>' + esc(s.detail) + '</span></div>' +
                  '<label class="fs-check"><input type="checkbox" data-stage="' + esc(s.id) + '" ' + (st.done ? 'checked' : '') + '></label>' +
                '</div>' +
                '<div class="fs-body">' +
                  '<div class="fs-line"><span>产出</span><b>' + esc(s.deliverable) + '</b></div>' +
                  '<div class="fs-checks">' + (s.checks || []).map(c => '<label><input type="checkbox"> ' + esc(c) + '</label>').join('') + '</div>' +
                  '<div class="fs-src">来源：' + (s.sources || []).map(x =>
                    '<a href="' + esc(x.url) + '" target="_blank" rel="noopener">' + esc(x.title) + ' ↗</a>').join('　') + '</div>' +
                  '<textarea class="textarea tiny-note" rows="2" data-note="' + esc(s.id) + '" placeholder="记录这一阶段的产出位置或卡点…">' + esc(st.note || '') + '</textarea>' +
                '</div>' +
              '</div>';
            }).join('') + '</div>' +
            '<div class="tiny muted" style="margin-top:12px">项目状态只保存在本机；勾选阶段不会自动完成任何研究动作。</div>' +
          '</div>';

        detail.querySelectorAll('[data-stage]').forEach(cb => cb.addEventListener('change', async () => {
          try {
            const upd = await API.post('/api/workflow/projects/' + proj.id + '/stage', { stage_id: cb.dataset.stage, done: cb.checked });
            projs = await API.get('/api/workflow/projects');
            paintProjects();
            openProject(upd.id);
            toast(cb.checked ? '已标记完成' : '已取消完成', 'ok');
          } catch (e) { toast(e.message, 'err'); }
        }));
        detail.querySelectorAll('[data-note]').forEach(ta => ta.addEventListener('blur', async () => {
          const sid = ta.dataset.note;
          const st = done[sid] || {};
          try {
            await API.post('/api/workflow/projects/' + proj.id + '/stage',
              { stage_id: sid, done: !!st.done, note: ta.value.trim(), artifact: st.artifact || '' });
          } catch (e) { toast(e.message, 'err'); }
        }));
        detail.querySelector('#wf-del').addEventListener('click', () => confirm('删除项目', '删除后不可恢复，确定吗？', async () => {
          await API.del('/api/workflow/projects/' + proj.id);
          projs = await API.get('/api/workflow/projects');
          paintProjects();
          detail.innerHTML = '<div class="card-body">' + empty('target', '选择一个项目', '左侧列表点击即可查看阶段清单。') + '</div>';
          toast('已删除', 'ok');
        }));
      }

      function newProjectDialog(template) {
        modal({
          title: '新建科研项目',
          body: '<div class="field"><label>项目名称 *</label><input class="input" id="np-title" placeholder="例如：短视频使用与注意力研究"></div>' +
            '<div class="field"><label>工作流模板</label><select class="select" id="np-tpl">' +
              tpls.templates.map(t => '<option value="' + t.id + '"' + (t.id === template ? ' selected' : '') + '>' + esc(t.name) + '</option>').join('') +
            '</select></div>' +
            '<div class="field"><label>要解决的问题（可选）</label><textarea class="textarea" id="np-q" rows="2" placeholder="一句话写清研究问题"></textarea></div>',
          footer: '<button class="btn" data-close="1">取消</button><button class="btn primary" id="np-save">创建</button>',
          onMount: (root, close) => {
            root.querySelector('#np-save').addEventListener('click', async () => {
              const title = root.querySelector('#np-title').value.trim();
              if (!title) return toast('请填写项目名称', 'err');
              try {
                const proj = await API.post('/api/workflow/projects', {
                  title: title, template: root.querySelector('#np-tpl').value,
                  question: root.querySelector('#np-q').value.trim()
                });
                close();
                projs = await API.get('/api/workflow/projects');
                paintProjects();
                openProject(proj.id);
                toast('项目已创建', 'ok');
              } catch (e) { toast(e.message, 'err'); }
            });
          }
        });
      }

      el.querySelector('#wf-go').addEventListener('click', async (e) => {
        const q = el.querySelector('#wf-q').value.trim();
        if (!q) return toast('先用一句话描述你的卡点', 'err');
        const btn = e.currentTarget;
        setBusy(btn, true, '匹配中…');
        try {
          const r = await API.post('/api/workflow/route', { question: q });
          out.innerHTML = '<div class="wf-route">' +
            '<div class="tiny muted" style="margin:10px 0 6px">' + esc(r.note || '') + '</div>' +
            (r.matches || []).map(m =>
              '<div class="route-card"><div class="route-top"><b>' + esc(m.name) + '</b>' +
                '<span class="tiny muted">建议周期 ' + esc(m.span) + '</span></div>' +
                '<p>' + esc(m.goal) + '</p>' +
                (m.matched.length ? '<div class="tiny muted">命中关键词：' + esc(m.matched.join('、')) + '</div>' : '') +
                '<div class="route-steps">' + m.stages.map(s =>
                  '<div class="route-step"><b>' + esc(s.name) + '</b><span>' + esc(s.deliverable) + '</span>' +
                  '<i>' + esc(s.why) + '</i></div>').join('') + '</div>' +
                '<button class="btn sm primary" data-create="' + esc(m.template) + '">' + icon('plus') + '用这个流程建项目</button>' +
              '</div>').join('') +
            '</div>';
          out.querySelectorAll('[data-create]').forEach(b => b.addEventListener('click', () => newProjectDialog(b.dataset.create)));
        } catch (err) { toast(err.message, 'err'); }
        setBusy(btn, false);
      });

      el.querySelector('#wf-new').addEventListener('click', () => newProjectDialog('topic'));
      el.querySelectorAll('[data-ex]').forEach(b => b.addEventListener('click', () => {
        el.querySelector('#wf-q').value = b.dataset.ex;
      }));

      paintProjects();
      detail.innerHTML = '<div class="card-body">' + empty('target', '开始一个流程', '左侧做任务路由，或在“我的科研项目”里点开已有项目。') + '</div>';
    }
  };
})();
