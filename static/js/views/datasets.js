/* 公开数据源与数据集：检索增强入口推荐 */
(function () {
  const { esc, icon, toast, setBusy, empty } = UI;

  const EXAMPLES = ['人口老龄化 省级面板', '上市公司 财务 治理', '城市空气质量 PM2.5', '县域经济 农业生产', '家庭教育支出 追踪调查', '专利 技术创新 申请人'];

  function citation(it) {
    const d = new Date();
    const day = d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
    return it.org + '. ' + it.name + '[EB/OL]. ' + it.url + ', ' + day + '.';
  }

  window.Views.datasets = {
    title: '公开数据集',
    subtitle: '国内公开数据源检索，先找到入口再去核对',
    async render(el) {
      el.innerHTML = '<div class="loading"><span class="spin"></span>加载数据源目录…</div>';
      let ov;
      try { ov = await API.get('/api/datasets/overview'); }
      catch (e) { el.innerHTML = '<div class="alert">加载失败：' + esc(e.message) + '</div>'; return; }

      el.innerHTML =
        '<div class="notice"><span class="notice-dot"></span><div>' + esc(ov.notice) + '</div></div>' +

        '<div class="stat-grid ds-stats">' +
          '<div class="stat"><span class="stat-label">收录入口</span><b>' + ov.total + '</b><div class="stat-sub">国家级 / 平台 / 微观调查</div></div>' +
          '<div class="stat"><span class="stat-label">分类</span><b>' + ov.categories.length + '</b><div class="stat-sub">覆盖社科与理工</div></div>' +
          '<div class="stat"><span class="stat-label">可开放检索</span><b>' + ov.access.filter(a => a.name.indexOf('开放') >= 0).reduce((s, a) => s + a.count, 0) + '</b>' +
            '<div class="stat-sub">其余需注册或机构授权</div></div>' +
          '<div class="stat"><span class="stat-label">检索方式</span><b style="font-size:18px">BM25</b><div class="stat-sub">同义词扩展 + 关键词命中</div></div>' +
        '</div>' +

        '<div class="card"><div class="card-body">' +
          '<div class="ds-search"><input class="input" id="ds-q" placeholder="按“学科 + 指标 + 范围”描述，例如：省级人口老龄化 面板数据">' +
            '<button class="btn primary" id="ds-go">' + icon('search') + '找数据</button></div>' +
          '<div class="ds-examples">' + EXAMPLES.map(x => '<button class="chip" data-ex="' + esc(x) + '">' + esc(x) + '</button>').join('') + '</div>' +
          '<div class="ds-filters">' +
            '<select class="select" id="ds-cat"><option value="all">全部分类</option>' +
              ov.categories.map(c => '<option value="' + esc(c.name) + '">' + esc(c.name) + '（' + c.count + '）</option>').join('') + '</select>' +
            '<select class="select" id="ds-access"><option value="all">全部获取方式</option>' +
              '<option value="开放">开放检索 / 下载</option><option value="注册">注册申请</option><option value="订阅">机构订阅</option></select>' +
            '<div class="spacer"></div><span class="tiny muted" id="ds-count"></span>' +
          '</div>' +
        '</div></div>' +

        '<div class="ds-layout">' +
          '<div id="ds-results" style="display:flex;flex-direction:column;gap:12px"></div>' +
          '<div class="ds-side">' +
            '<div class="card"><div class="card-head"><h3>检索建议</h3></div><div class="card-body tiny">' +
              '<ol class="num-list">' +
                '<li>先写清 <b>分析单位</b>：个人 / 家庭 / 企业 / 城市 / 省。</li>' +
                '<li>再写 <b>核心指标</b> 与单位，例如“人均可支配收入（元）”。</li>' +
                '<li>最后加 <b>时间与范围</b>：2015–2023、地级市。</li>' +
                '<li>微观调查（CFPS/CHARLS/CGSS 等）都要注册并签署使用协议。</li>' +
                '<li>找不到时，换官方叫法：如“社融”“规上工业增加值”。</li>' +
              '</ol></div></div>' +
            '<div class="card" style="margin-top:14px"><div class="card-head"><h3>引用与合规</h3></div><div class="card-body tiny muted">' +
              '论文中需写明 <b>数据名称、发布机构、版本/年份、获取日期</b>；商业库（CSMAR、Wind）要按授权范围使用，' +
              '不得二次分发。涉及个人数据的调查务必遵守伦理与保密要求。</div></div>' +
          '</div>' +
        '</div>';

      const results = el.querySelector('#ds-results');
      const countEl = el.querySelector('#ds-count');
      const qEl = el.querySelector('#ds-q');
      const catEl = el.querySelector('#ds-cat');
      const accEl = el.querySelector('#ds-access');

      function paint(r) {
        countEl.textContent = r.query ? ('命中 ' + r.total + ' 个入口') : ('共 ' + r.total + ' 个入口');
        if (!r.results.length) {
          results.innerHTML = '<div class="card"><div class="card-body">' +
            empty('db', '没有匹配的数据源', '换更通用的指标名，或先选一个分类浏览。') + '</div></div>';
          return;
        }
        results.innerHTML = (r.note ? '<div class="tiny muted" style="padding:0 2px">' + esc(r.note) + '</div>' : '') +
          r.results.map(it =>
            '<div class="ds-card"><div class="ds-head">' +
              '<div><a href="' + esc(it.url) + '" target="_blank" rel="noopener"><b>' + esc(it.name) + '</b></a>' +
                '<div class="tiny muted">' + esc(it.org) + ' · ' + esc(it.category) + '</div></div>' +
              '<div class="ds-tags"><span class="pill ' + (it.access.indexOf('开放') >= 0 ? 'green' : it.access.indexOf('订阅') >= 0 ? 'copper' : 'blue') + '">' +
                esc(it.access) + '</span><span class="pill">' + esc(it.formats) + '</span></div>' +
            '</div>' +
            '<p class="ds-desc">' + esc(it.desc) + '</p>' +
            (it.matched && it.matched.length ? '<div class="ds-match">命中：' + it.matched.map(m => '<span class="chip">' + esc(m) + '</span>').join('') + '</div>' : '') +
            '<div class="ds-kw">' + it.keywords.slice(0, 8).map(k => '<span>' + esc(k) + '</span>').join('') + '</div>' +
            '<div class="ds-tip">' + icon('bell') + '<span>' + esc(it.tips) + '</span></div>' +
            '<div class="ds-actions"><a class="btn sm primary" href="' + esc(it.url) + '" target="_blank" rel="noopener">' + icon('link') + '打开官网</a>' +
              '<button class="btn sm" data-cite="' + esc(it.id) + '">复制引用格式</button></div>' +
            '</div>').join('');

        results.querySelectorAll('[data-cite]').forEach(b => b.addEventListener('click', async () => {
          const it = r.results.find(x => x.id === b.dataset.cite);
          if (!it) return;
          try {
            await navigator.clipboard.writeText(citation(it));
            toast('已复制引用（访问日期为今天）', 'ok');
          } catch (e) { toast('复制失败，请手动选择文本', 'err'); }
        }));
      }

      async function run(btn) {
        const q = qEl.value.trim();
        if (btn) setBusy(btn, true, '检索中…');
        try {
          const r = await API.get('/api/datasets?q=' + encodeURIComponent(q) +
            '&category=' + encodeURIComponent(catEl.value) + '&access=' + encodeURIComponent(accEl.value) + '&limit=30');
          paint(r);
        } catch (e) { toast(e.message, 'err'); }
        if (btn) setBusy(btn, false);
      }

      el.querySelector('#ds-go').addEventListener('click', (e) => run(e.currentTarget));
      qEl.addEventListener('keydown', (e) => { if (e.key === 'Enter') run(el.querySelector('#ds-go')); });
      catEl.addEventListener('change', () => run(null));
      accEl.addEventListener('change', () => run(null));
      el.querySelectorAll('[data-ex]').forEach(b => b.addEventListener('click', () => {
        qEl.value = b.dataset.ex;
        run(el.querySelector('#ds-go'));
      }));

      run(null);
    }
  };
})();
