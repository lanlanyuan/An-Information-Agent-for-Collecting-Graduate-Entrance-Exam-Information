/* 在线演示外壳：首页 + 四个模块的路由（无后端） */
(function () {
  const { esc, icon } = UI;

  const FEATURES = [
    { view: 'ai', icon: 'bolt', name: 'AI 学习', desc: '4 段学习路线、29 条术语速查、资源级进度与笔记、GitHub 公开 stars 排行。',
      try: '在「术语速查」搜 attention；回到路线勾一个资源看进度变化。' },
    { view: 'workflow', icon: 'flow', name: '科研工作流', desc: '一句话描述卡点，匹配到阶段清单，每步给产出与可核验来源。',
      try: '输入「我的综述读不下去了，怎么收敛」再匹配。' },
    { view: 'knowledge', icon: 'stack', name: '教材知识库（RAG）', desc: '原文检索 + 抽取式答案卡 + 跨教材对比 + 页码偏移校准 + GB/T 7714 引用。',
      try: '检索「正则化为什么能防止过拟合」，再切到「跨教材对比」。' },
    { view: 'datasets', icon: 'db', name: '公开数据集', desc: '国内公开数据源目录，按学科、指标、范围检索，给出官网入口与引用格式。',
      try: '搜「人口老龄化 省级面板」。' }
  ];

  window.Views = window.Views || {};
  window.Views.home = {
    title: '研序 · 在线演示',
    subtitle: '四个新模块的入口',
    async render(el) {
      el.innerHTML =
        '<div class="notice"><span class="notice-dot"></span><div>' +
          '这是纯前端在线演示：没有后端、没有数据库，教材为自写示例文本，写入只存在你的浏览器。' +
          '<b>每个结论都标出处，请再次自行核实。</b></div></div>' +

        '<div class="home-hero">' +
          '<h2>四个模块，直接点进去试。</h2>' +
          '<p>学 AI、把科研拆成流程、用教材原文问答、找国内公开数据。每个页面都会标出处，并提醒你回到原文核对。</p>' +
          '<div class="hero-actions">' + FEATURES.map(f =>
            '<button class="btn ' + (f.view === 'knowledge' ? 'primary' : '') + '" data-go="' + f.view + '">' +
            icon(f.icon) + esc(f.name) + '</button>').join('') + '</div>' +
        '</div>' +

        '<div class="feature-grid">' + FEATURES.map(f =>
          '<div class="card"><div class="card-head"><h3>' + esc(f.name) + '</h3><span class="hint">在线可试</span></div>' +
          '<div class="card-body"><p class="track-goal">' + esc(f.desc) + '</p>' +
          '<div class="ds-tip">' + icon('target') + '<span>建议这样试：' + esc(f.try) + '</span></div>' +
          '<button class="btn sm primary" data-go="' + f.view + '" style="margin-top:10px">进入模块</button>' +
          '</div></div>').join('') + '</div>' +

        '<div class="card"><div class="card-head"><h3>这个演示版做了什么、没做什么</h3></div><div class="card-body">' +
          '<div class="demo-two">' +
            '<div><h5>已包含</h5><ul class="dot-list">' +
              '<li>四个模块的完整交互：检索、答案卡、对比、进度、工作流阶段。</li>' +
              '<li>数据源目录、学习路线、工作流模板来自真实构建快照。</li>' +
              '<li>写入类操作（进度、笔记、项目、教材）用浏览器存储模拟。</li>' +
            '</ul></div>' +
            '<div><h5>未包含</h5><ul class="dot-list">' +
              '<li>PDF 解析与全文索引（需本地 Python 版）。</li>' +
              '<li>GitHub 实时抓取、Crossref / OpenAlex 期刊查询（需联网后端）。</li>' +
              '<li>文献库、日程、求职、心理等模块的本地数据。</li>' +
            '</ul></div>' +
          '</div>' +
          '<div class="tiny muted" style="margin-top:10px">需要真实教材、真实项目库与飞书推送，请在本机运行 <code>python server.py</code> 使用完整版。</div>' +
        '</div></div>';

      el.querySelectorAll('[data-go]').forEach(b => b.addEventListener('click', () => App.navigate(b.dataset.go)));
    }
  };

  const App = {
    boot: {},
    view: 'home',
    pending: null,
    navigate(name) {
      if (!window.Views[name]) name = 'home';
      this.view = name;
      document.querySelectorAll('.nav-item').forEach(b => b.classList.toggle('active', b.dataset.view === name));
      document.querySelectorAll('.view').forEach(v => v.classList.toggle('active', v.id === 'view-' + name));
      const meta = window.Views[name];
      document.querySelector('#view-title').textContent = meta.title;
      document.querySelector('#view-subtitle').textContent = meta.subtitle;
      document.title = meta.title + ' · 研序工作台';
      location.hash = name;
      const box = document.querySelector('#view-' + name);
      try { meta.render(box, this); }
      catch (e) { box.innerHTML = '<div class="card"><div class="card-body"><div class="alert">页面渲染失败：' + esc(e.message) + '</div></div></div>'; }
      document.querySelector('.scrim').classList.remove('show');
      document.querySelector('#sidebar').classList.remove('open');
      document.querySelector('.main').scrollTo({ top: 0 });
    }
  };
  window.App = App;

  function start() {
    document.querySelectorAll('.nav-item').forEach(btn => btn.addEventListener('click', () => App.navigate(btn.dataset.view)));
    document.querySelector('#menu-btn').addEventListener('click', () => {
      document.querySelector('#sidebar').classList.add('open');
      document.querySelector('.scrim').classList.add('show');
    });
    document.querySelector('.scrim').addEventListener('click', () => {
      document.querySelector('#sidebar').classList.remove('open');
      document.querySelector('.scrim').classList.remove('show');
    });
    const d = new Date();
    const wd = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'][d.getDay()];
    document.querySelector('#today-chip').textContent = (d.getMonth() + 1) + '月' + d.getDate() + '日 · ' + wd;

    const hash = (location.hash || '').replace('#', '');
    App.navigate(window.Views[hash] ? hash : 'home');
    window.addEventListener('hashchange', () => {
      const h = (location.hash || '').replace('#', '');
      if (window.Views[h] && h !== App.view) App.navigate(h);
    });
  }

  window.addEventListener('DOMContentLoaded', start);
})();
