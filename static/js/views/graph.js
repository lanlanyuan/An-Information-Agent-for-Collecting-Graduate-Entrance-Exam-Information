/* 逻辑网络（Canvas 力导向图） */
(function () {
  const { esc, icon, modal, toast, empty, statusPill } = UI;

  window.Views.graph = {
    title: '学术逻辑网络',
    subtitle: '把文献之间的关系画出来',
    async render(el) {
      el.innerHTML = '<div class="loading"><span class="spin"></span>构建网络…</div>';
      let papers = [], edges = [];
      try {
        const [ps, es] = await Promise.all([API.get('/api/papers'), API.get('/api/edges')]);
        papers = ps; edges = es;
      } catch (e) {
        el.innerHTML = '<div class="alert">加载失败：' + esc(e.message) + '</div>'; return;
      }
      const themes = (App.boot && App.boot.themes) || [];
      const edgeTypes = (App.boot && App.boot.edge_types) || [];
      const pmap = {};
      papers.forEach(p => pmap[p.id] = p);

      el.innerHTML =
        '<div class="graph-toolbar">' +
          '<select class="select" id="g-theme"><option value="all">全部主题</option>' +
            themes.map(t => '<option value="' + t.id + '">' + esc(t.name) + '</option>').join('') + '</select>' +
          '<select class="select" id="g-edge"><option value="all">全部关系</option>' +
            edgeTypes.map(t => '<option value="' + t.id + '">' + esc(t.name) + '</option>').join('') + '</select>' +
          '<label class="check"><input type="checkbox" id="g-labels" checked> 显示标题</label>' +
          '<div class="spacer"></div>' +
          '<button class="btn" id="g-reset">' + icon('refresh') + '重置视图</button>' +
          '<button class="btn primary" id="g-add">' + icon('plus') + '添加关系</button>' +
        '</div>' +
        '<div class="graph-shell">' +
          '<div class="graph-stage" id="g-stage"><canvas id="g-canvas"></canvas>' +
            '<div class="graph-legend" id="g-legend"></div><div class="graph-hint">拖拽节点 · 滚轮缩放 · 点击查看</div></div>' +
          '<aside class="graph-inspector" id="g-inspector"><div class="empty" style="padding:40px 14px">' +
            '<div class="empty-ico">' + icon('graph') + '</div><b style="font-size:13px">点击一个节点</b><p>查看文献信息与它的关系。</p></div></aside>' +
        '</div>';

      const stage = el.querySelector('#g-stage');
      const canvas = el.querySelector('#g-canvas');
      const ctx = canvas.getContext('2d');
      const inspector = el.querySelector('#g-inspector');
      const legend = el.querySelector('#g-legend');
      let view = { k: 1, x: 0, y: 0 };
      let nodes = [], links = [];
      let dragging = null, moved = false, selected = null;
      let themeFilter = 'all', edgeFilter = 'all', showLabels = true;
      let raf = 0, dpr = window.devicePixelRatio || 1;

      const themeColor = (id) => {
        const t = themes.find(x => x.id === id) || { color: '#7c8794' };
        return t.color;
      };

      legend.innerHTML = themes.filter(t => t.id !== 'other').slice(0, 6).map(t =>
        '<div class="legend-row"><span class="theme-dot" style="background:' + t.color + '"></span>' + esc(t.name) + '</div>').join('') +
        edgeTypes.slice(0, 3).map(t => '<div class="legend-row"><span class="legend-line" style="background:' + t.color + '"></span>' + esc(t.name) + '</div>').join('');

      function build() {
        const ps = papers.filter(p => themeFilter === 'all' || p.theme === themeFilter);
        const ids = new Set(ps.map(p => p.id));
        nodes = ps.map((p, i) => ({
          id: p.id, paper: p, r: 7,
          x: Math.cos(i / Math.max(1, ps.length) * Math.PI * 2) * 180 + (Math.random() - .5) * 40,
          y: Math.sin(i / Math.max(1, ps.length) * Math.PI * 2) * 150 + (Math.random() - .5) * 40,
          vx: 0, vy: 0
        }));
        const nmap = {};
        nodes.forEach(n => nmap[n.id] = n);
        links = edges.filter(e => ids.has(e.source) && ids.has(e.target) && (edgeFilter === 'all' || e.type === edgeFilter))
          .map(e => ({ ...e, a: nmap[e.source], b: nmap[e.target] })).filter(l => l.a && l.b);
        nodes.forEach(n => {
          n.r = 7 + Math.min(6, links.filter(l => l.a === n || l.b === n).length * 1.2);
        });
        view = { k: 1, x: 0, y: 0 };
        selected = null;
        resize();
      }

      function resize() {
        const rect = stage.getBoundingClientRect();
        canvas.width = Math.max(1, rect.width * dpr);
        canvas.height = Math.max(1, rect.height * dpr);
        canvas.style.width = rect.width + 'px';
        canvas.style.height = rect.height + 'px';
        draw();
      }

      function tick() {
        const n = nodes.length;
        const cx = 0, cy = 0;
        for (let i = 0; i < n; i++) {
          const a = nodes[i];
          a.vx += (cx - a.x) * 0.0025;
          a.vy += (cy - a.y) * 0.0025;
          for (let j = i + 1; j < n; j++) {
            const b = nodes[j];
            let dx = a.x - b.x, dy = a.y - b.y;
            let d2 = dx * dx + dy * dy;
            if (d2 < 1) { dx = Math.random() - .5; dy = Math.random() - .5; d2 = 1; }
            const d = Math.sqrt(d2);
            const min = (a.r + b.r + 34);
            let force = 1400 / d2;
            if (d < min) force += (min - d) * 0.12;
            const fx = dx / d * force, fy = dy / d * force;
            a.vx += fx; a.vy += fy; b.vx -= fx; b.vy -= fy;
          }
        }
        links.forEach(l => {
          const dx = l.b.x - l.a.x, dy = l.b.y - l.a.y;
          const d = Math.sqrt(dx * dx + dy * dy) || 1;
          const force = (d - 145) * 0.006;
          const fx = dx / d * force, fy = dy / d * force;
          l.a.vx += fx; l.a.vy += fy; l.b.vx -= fx; l.b.vy -= fy;
        });
        nodes.forEach(a => {
          if (a === dragging) return;
          a.vx *= 0.82; a.vy *= 0.82;
          a.x += a.vx; a.y += a.vy;
          a.x = Math.max(-900, Math.min(900, a.x));
          a.y = Math.max(-700, Math.min(700, a.y));
        });
        draw();
        raf = requestAnimationFrame(tick);
      }

      function toScreen(x, y) {
        const rect = stage.getBoundingClientRect();
        return { x: rect.width / 2 + (x + view.x) * view.k, y: rect.height / 2 + (y + view.y) * view.k };
      }

      function toWorld(sx, sy) {
        const rect = stage.getBoundingClientRect();
        return { x: (sx - rect.width / 2) / view.k - view.x, y: (sy - rect.height / 2) / view.k - view.y };
      }

      function draw() {
        const w = canvas.width / dpr, h = canvas.height / dpr;
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        ctx.clearRect(0, 0, w, h);
        ctx.save();
        ctx.translate(w / 2, h / 2);
        ctx.scale(view.k, view.k);
        ctx.translate(view.x, view.y);
        links.forEach(l => {
          const et = edgeTypes.find(x => x.id === l.type) || { color: '#94a3b8' };
          ctx.beginPath();
          ctx.moveTo(l.a.x, l.a.y);
          ctx.lineTo(l.b.x, l.b.y);
          ctx.strokeStyle = et.color || '#94a3b8';
          ctx.globalAlpha = 0.5;
          ctx.lineWidth = l.type === 'contradicts' ? 1.8 : 1.2;
          ctx.setLineDash(l.type === 'contradicts' || l.type === 'compares' ? [5, 4] : []);
          ctx.stroke();
          ctx.setLineDash([]);
          ctx.globalAlpha = 1;
        });
        nodes.forEach(n => {
          ctx.beginPath();
          ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2);
          ctx.fillStyle = themeColor(n.paper.theme);
          ctx.globalAlpha = selected === n ? 1 : 0.92;
          ctx.fill();
          ctx.lineWidth = selected === n ? 3 : 2;
          ctx.strokeStyle = selected === n ? '#ffffff' : 'rgba(255,255,255,.85)';
          ctx.stroke();
          ctx.globalAlpha = 1;
          if (showLabels) {
            const label = n.paper.title.length > 22 ? n.paper.title.slice(0, 21) + '…' : n.paper.title;
            ctx.font = '10px "PingFang SC","Microsoft YaHei",sans-serif';
            ctx.fillStyle = '#33413a';
            ctx.textAlign = 'center';
            ctx.fillText(label, n.x, n.y + n.r + 13);
            ctx.fillStyle = '#8b968f';
            ctx.font = '9px "PingFang SC",sans-serif';
            ctx.fillText((n.paper.year || '') + ' · ' + (n.paper.venue || ''), n.x, n.y + n.r + 25);
          }
        });
        ctx.restore();
      }

      function hit(sx, sy) {
        const w = toWorld(sx, sy);
        for (let i = nodes.length - 1; i >= 0; i--) {
          const n = nodes[i];
          if (Math.hypot(n.x - w.x, n.y - w.y) <= n.r + 5) return n;
        }
        return null;
      }

      function showInspector(n) {
        selected = n;
        draw();
        if (!n) return;
        const p = n.paper;
        const rel = links.filter(l => l.a === n || l.b === n).map(l => {
          const other = l.a === n ? l.b : l.a;
          const et = edgeTypes.find(x => x.id === l.type) || { name: l.type };
          return '<div class="related-item" data-open="' + esc(other.id) + '"><span class="pill">' + esc(et.name) + '</span>' + esc(other.paper.title) + '</div>';
        }).join('');
        inspector.innerHTML = '<div style="display:flex;justify-content:space-between;gap:8px;align-items:start">' +
          '<h3>' + esc(p.title) + '</h3><button class="icon-btn" id="g-close-ins">' + icon('close') + '</button></div>' +
          '<div class="gi-meta">' + esc(p.authors || '—') + '<br>' + esc(p.venue || '—') + ' · ' + (p.year || '—') + '</div>' +
          '<div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px">' + statusPill(p.status) +
            '<span class="pill">' + esc((themes.find(t => t.id === p.theme) || {}).name || '其他') + '</span></div>' +
          '<div class="gi-text">' + esc((p.abstract || '暂无摘要').slice(0, 260)) + '</div>' +
          '<div class="divider"></div><div class="dp-section"><h5>关键点</h5><div class="gi-text">' + esc(p.keypoints || '—') + '</div></div>' +
          '<div class="dp-section"><h5>关联（' + links.filter(l => l.a === n || l.b === n).length + '）</h5>' + (rel || '<span class="muted tiny">暂无</span>') + '</div>' +
          '<button class="btn sm block" id="g-open" style="margin-top:14px">' + icon('book') + '在文献库打开</button>';
        inspector.querySelector('#g-close-ins').addEventListener('click', () => {
          selected = null; draw();
          inspector.innerHTML = '<div class="empty" style="padding:40px 14px"><div class="empty-ico">' + icon('graph') + '</div><b style="font-size:13px">点击一个节点</b><p>查看文献信息与它的关系。</p></div>';
        });
        inspector.querySelector('#g-open').addEventListener('click', () => {
          App.pending = { type: 'library', id: p.id };
          App.navigate('library');
        });
        inspector.querySelectorAll('[data-open]').forEach(x => x.addEventListener('click', () => {
          const target = nodes.find(nd => nd.id === x.dataset.open);
          if (target) showInspector(target);
        }));
      }

      canvas.addEventListener('mousedown', (e) => {
        const rect = canvas.getBoundingClientRect();
        const n = hit(e.clientX - rect.left, e.clientY - rect.top);
        moved = false;
        if (n) { dragging = n; }
      });
      canvas.addEventListener('mousemove', (e) => {
        if (!dragging) return;
        const rect = canvas.getBoundingClientRect();
        const w = toWorld(e.clientX - rect.left, e.clientY - rect.top);
        dragging.x = w.x; dragging.y = w.y;
        dragging.vx = dragging.vy = 0;
        moved = true;
        draw();
      });
      window.addEventListener('mouseup', (e) => {
        if (dragging && !moved) showInspector(dragging);
        dragging = null;
      });
      canvas.addEventListener('click', (e) => {
        const rect = canvas.getBoundingClientRect();
        const n = hit(e.clientX - rect.left, e.clientY - rect.top);
        if (!n) { selected = null; draw(); }
      });
      canvas.addEventListener('wheel', (e) => {
        e.preventDefault();
        const old = view.k;
        view.k = Math.max(0.4, Math.min(2.4, view.k * (e.deltaY < 0 ? 1.1 : 0.9)));
        const rect = canvas.getBoundingClientRect();
        const mx = e.clientX - rect.left, my = e.clientY - rect.top;
        const wx = (mx - rect.width / 2) / old - view.x;
        const wy = (my - rect.height / 2) / old - view.y;
        view.x -= wx * (view.k - old) / view.k;
        view.y -= wy * (view.k - old) / view.k;
        draw();
      }, { passive: false });

      el.querySelector('#g-theme').addEventListener('change', (e) => { themeFilter = e.target.value; build(); start(); });
      el.querySelector('#g-edge').addEventListener('change', (e) => { edgeFilter = e.target.value; build(); start(); });
      el.querySelector('#g-labels').addEventListener('change', (e) => { showLabels = e.target.checked; draw(); });
      el.querySelector('#g-reset').addEventListener('click', () => { build(); start(); showInspector(null); });
      el.querySelector('#g-add').addEventListener('click', () => {
        if (papers.length < 2) return toast('至少需要两篇文献才能建立关系', 'err');
        modal({
          title: '添加文献关系',
          body: '<div class="field"><label>起点文献</label><select class="select" id="e-a">' +
            papers.map(p => '<option value="' + p.id + '">' + esc(p.title) + '</option>').join('') + '</select></div>' +
            '<div class="field"><label>关系类型</label><select class="select" id="e-t">' +
            edgeTypes.map(t => '<option value="' + t.id + '">' + esc(t.name) + '</option>').join('') + '</select></div>' +
            '<div class="field"><label>终点文献</label><select class="select" id="e-b">' +
            papers.map(p => '<option value="' + p.id + '">' + esc(p.title) + '</option>').join('') + '</select></div>',
          footer: '<button class="btn" data-close="1">取消</button><button class="btn primary" id="e-save">添加</button>',
          onMount: (root, close) => {
            root.querySelector('#e-save').addEventListener('click', async () => {
              const source = root.querySelector('#e-a').value, target = root.querySelector('#e-b').value;
              if (source === target) return toast('起点和终点不能相同', 'err');
              try {
                await API.post('/api/edges', { source: source, target: target, type: root.querySelector('#e-t').value });
                close(); toast('关系已添加', 'ok');
                const es = await API.get('/api/edges');
                edges = es; build(); start();
              } catch (err) { toast(err.message, 'err'); }
            });
          }
        });
      });

      function start() {
        cancelAnimationFrame(raf);
        tick();
      }

      build();
      start();
      const ro = new ResizeObserver(() => resize());
      ro.observe(stage);
      setTimeout(() => { resize(); start(); }, 80);
    }
  };
})();
