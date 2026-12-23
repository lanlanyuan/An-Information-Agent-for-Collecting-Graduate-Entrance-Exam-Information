/* 心理支持 */
(function () {
  const { esc, icon, md, toast, modal, empty, sparkBars, setBusy } = UI;
  const WELCOME = '我是**阿岩**，这个工作台里的心理陪伴模式。\n\n你可以跟我聊组会焦虑、论文卡点、导学关系、同辈比较、毕业与求职压力，也可以聊感情和家里的事。\n\n先说清楚：我是辅助，不是医生。如果出现危机信号，请拨心理援助热线 **12356**，或联系学校心理中心。\n\n最近有什么压在心里的事？';

  window.Views.mind = {
    title: '心理支持',
    subtitle: '科研压力、关系困扰与情绪照顾',
    async render(el) {
      el.innerHTML = '<div class="loading"><span class="spin"></span>准备一个可以说话的地方…</div>';
      let boot;
      try { boot = await API.get('/api/psy/boot'); } catch (e) {
        el.innerHTML = '<div class="alert">加载失败：' + esc(e.message) + '</div>'; return;
      }
      const uid = boot.uid;
      let profile = boot.profile;
      const exercises = boot.exercises || [];
      let chips = ['最近组会压力很大', '论文写不动', '同门都比我强', '想找人说说话'];

      el.innerHTML =
        '<div class="mind-layout">' +
          '<div class="chat-panel"><div class="chat-head"><div class="chat-avatar">岩</div><div><b>阿岩 · 心理陪伴</b><span>规则驱动 · 本地对话 · 不替代专业帮助</span></div>' +
            '<span class="spacer"></span><span class="pill green">Lv.' + profile.level.index + '</span></div>' +
            '<div class="chat-log" id="chat-log"></div>' +
            '<div id="crisis-slot"></div>' +
            '<div class="chat-chips" id="chat-chips"></div>' +
            '<div class="chat-input"><textarea id="chat-text" placeholder="写下你现在最想说的一句话…（Enter 发送，Shift+Enter 换行）"></textarea>' +
            '<button class="btn primary" id="chat-send">' + icon('send') + '</button></div>' +
          '</div>' +
          '<div class="growth-panel">' +
            '<div class="card"><div class="card-head"><h3>成长档案</h3><span class="hint" id="streak">连续 ' + profile.streak + ' 天</span></div><div class="card-body">' +
              '<div class="level-bar"><b id="level-name">Lv.' + profile.level.index + ' · ' + esc(profile.level.name) + '</b><span id="xp-text">' + profile.xp + ' XP</span></div>' +
              '<div class="progress"><i id="level-progress" style="width:' + Math.round(profile.level.progress * 100) + '%"></i></div>' +
              '<div class="tiny muted" style="margin-top:5px" id="level-next">' + (profile.level.need ? '距离下一级还差 ' + profile.level.need + ' XP' : '已满级') + '</div>' +
              '<div class="divider"></div><div class="badge-grid" id="badge-grid"></div>' +
            '</div></div>' +
            '<div class="card"><div class="card-head"><h3>心情签到</h3><span class="hint" id="mood-today">' + (profile.checked_today ? '今天已签到' : '今天还没签到') + '</span></div><div class="card-body">' +
              '<div class="mood-scale" id="mood-scale">' + [2, 4, 6, 8, 10].map(v => '<button data-score="' + v + '">' + v + '</button>').join('') + '</div>' +
              '<div class="field" style="margin-top:6px"><input class="input" id="mood-note" placeholder="一句话描述今天（可选）"></div>' +
              '<div class="mood-spark" id="mood-spark"></div><div class="tiny muted" style="margin-top:4px">最近 14 次心情记录</div>' +
            '</div></div>' +
            '<div class="card"><div class="card-head"><h3>行动练习</h3><span class="hint">越用越强</span></div><div class="card-body" id="exercise-list"></div></div>' +
            '<div class="card"><div class="card-head"><h3>先缓三分钟</h3></div><div class="card-body"><div class="games-row">' +
              '<button class="game-card" id="game-bubble"><b>🫧 捏泡泡</b><span>把注意力放到手上</span></button>' +
              '<button class="game-card" id="game-breath"><b>🌬️ 4-7-8 呼吸</b><span>把心跳降下来</span></button>' +
            '</div><div class="tiny muted" style="margin-top:9px">紧急情况：心理援助热线 12356 · 家暴/骚扰 12338 · 报警 110</div></div></div>' +
          '</div>' +
        '</div>';

      const log = el.querySelector('#chat-log');
      function addMsg(role, text) {
        const div = document.createElement('div');
        div.className = 'msg ' + role;
        div.innerHTML = '<div class="bubble">' + md(text) + '</div><div class="msg-meta">' + (role === 'user' ? '我' : '阿岩') + ' · ' + new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }) + '</div>';
        log.appendChild(div);
        log.scrollTop = log.scrollHeight;
      }
      function paintChips() {
        el.querySelector('#chat-chips').innerHTML = chips.map(c => '<button>' + esc(c) + '</button>').join('');
        el.querySelectorAll('#chat-chips button').forEach(b => b.addEventListener('click', () => {
          el.querySelector('#chat-text').value = b.textContent;
          send();
        }));
      }
      function paintProfile(p) {
        profile = p;
        el.querySelector('#streak').textContent = '连续 ' + p.streak + ' 天';
        el.querySelector('#level-name').textContent = 'Lv.' + p.level.index + ' · ' + p.level.name;
        el.querySelector('#xp-text').textContent = p.xp + ' XP';
        el.querySelector('#level-progress').style.width = Math.round(p.level.progress * 100) + '%';
        el.querySelector('#level-next').textContent = p.level.need ? '距离下一级还差 ' + p.level.need + ' XP' : '已满级';
        el.querySelector('#mood-today').textContent = p.checked_today ? '今天已签到' : '今天还没签到';
        el.querySelector('#badge-grid').innerHTML = p.badges.map(b =>
          '<div class="badge-item ' + (b.earned ? 'earned' : '') + '" title="' + esc(b.desc) + '"><i>' + b.icon + '</i>' + esc(b.name) + '</div>').join('');
        el.querySelector('#mood-spark').innerHTML = sparkBars(p.moods.slice().reverse().map(m => m.score));
      }
      function paintExercises() {
        el.querySelector('#exercise-list').innerHTML = exercises.map(x =>
          '<div class="exercise-item ' + (x.locked ? 'locked' : '') + '" data-ex="' + esc(x.id) + '">' +
            '<span style="font-size:16px">' + (x.locked ? '🔒' : '✦') + '</span>' +
            '<div style="flex:1"><b>' + esc(x.name) + '</b><span>' + esc((x.tags || []).join(' · ')) + ' · ' + esc(x.duration) + ' · +' + x.xp + ' XP</span></div>' +
            '<span class="muted">' + icon('arrow') + '</span></div>').join('');
        el.querySelectorAll('[data-ex]').forEach(row => row.addEventListener('click', () => {
          const x = exercises.find(e => e.id === row.dataset.ex);
          if (x.locked) return toast('等级不足，继续对话可解锁', 'err');
          openExercise(x);
        }));
      }
      function openExercise(x) {
        modal({
          title: x.name,
          body: '<div class="alert info">' + esc(x.why) + '</div><div style="display:flex;flex-direction:column;gap:9px">' +
            x.steps.map((s, i) => '<div style="display:flex;gap:9px;font-size:12.5px"><b style="color:var(--copper)">' + (i + 1) + '</b><span>' + esc(s) + '</span></div>').join('') + '</div>',
          footer: '<button class="btn" data-close="1">稍后再做</button><button class="btn primary" id="ex-done">我完成了（+' + x.xp + ' XP）</button>',
          onMount: (root, close) => {
            root.querySelector('#ex-done').addEventListener('click', async () => {
              try {
                await API.post('/api/psy/exercise', { uid: uid, ex_id: x.id });
                close(); toast('练习完成，+' + x.xp + ' XP', 'ok');
                const b = await API.get('/api/psy/boot?uid=' + encodeURIComponent(uid));
                paintProfile(b.profile); exercises.length = 0; b.exercises.forEach(y => exercises.push(y)); paintExercises();
              } catch (e) { toast(e.message, 'err'); }
            });
          }
        });
      }

      function crisis(out) {
        const slot = el.querySelector('#crisis-slot');
        if (!out || !out.risk || !['elevated', 'critical'].includes(out.risk.level)) { slot.innerHTML = ''; return; }
        const lines = (out.risk.hotlines || []).map(h => h.name + ' ' + h.number).join(' · ');
        slot.innerHTML = '<div class="crisis-banner"><b>先把安全放在第一位。</b><br>' + esc(lines || '心理援助热线 12356 · 希望24热线 400-161-9995') + '<br>如果你正在危险中，请立刻联系身边可信的人，或拨打 110 / 120。</div>';
      }

      async function send() {
        const input = el.querySelector('#chat-text');
        const text = input.value.trim();
        if (!text) return;
        input.value = '';
        addMsg('user', text);
        const btn = el.querySelector('#chat-send');
        btn.disabled = true;
        try {
          const r = await API.post('/api/psy/chat', { uid: uid, text: text });
          setTimeout(() => {
            addMsg('bot', r.text);
            chips = r.chips && r.chips.length ? r.chips : ['想再深入一点', '这周我就试一次', '其实还有一件更难开口的事'];
            paintChips();
            crisis(r);
            const b = API.get('/api/psy/boot?uid=' + encodeURIComponent(uid)).then(b => { paintProfile(b.profile); }).catch(() => {});
          }, 320);
        } catch (e) { toast(e.message, 'err'); }
        btn.disabled = false;
      }

      el.querySelector('#chat-send').addEventListener('click', send);
      el.querySelector('#chat-text').addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); }
      });
      el.querySelectorAll('#mood-scale button').forEach(b => b.addEventListener('click', async () => {
        try {
          await API.post('/api/psy/checkin', { uid: uid, score: Number(b.dataset.score), note: el.querySelector('#mood-note').value.trim() });
          toast('心情已记录，+6 XP', 'ok');
          el.querySelector('#mood-note').value = '';
          const p = await API.get('/api/psy/profile?uid=' + encodeURIComponent(uid));
          paintProfile(p);
        } catch (e) { toast(e.message, 'err'); }
      }));

      el.querySelector('#game-bubble').addEventListener('click', () => {
        modal({
          title: '捏泡泡', narrow: true,
          body: '<div class="tiny muted" style="margin-bottom:8px">点破 10 个泡泡，把注意力从脑子里挪到手上。</div><div class="bubble-area" id="bubbles"></div><div class="tiny muted" id="bubble-count" style="margin-top:8px">0 / 10</div>',
          footer: '<button class="btn" data-close="1">结束</button>',
          onMount: (root) => {
            const area = root.querySelector('#bubbles');
            let n = 0;
            for (let i = 0; i < 18; i++) {
              const b = document.createElement('button');
              b.className = 'bubble';
              b.style.animationDelay = (i * 20) + 'ms';
              b.addEventListener('click', async () => {
                if (b.classList.contains('popped')) return;
                b.classList.add('popped');
                n++;
                root.querySelector('#bubble-count').textContent = Math.min(n, 10) + ' / 10';
                if (n === 10) {
                  try { await API.post('/api/psy/game', { uid: uid, name: '捏泡泡' }); toast('缓一缓，+5 XP', 'ok'); } catch (e) { /* ignore */ }
                }
              });
              area.appendChild(b);
            }
          }
        });
      });

      el.querySelector('#game-breath').addEventListener('click', () => {
        modal({
          title: '4-7-8 呼吸', narrow: true,
          body: '<div class="breath-wrap"><div class="breath-circle" id="breath-circle">准备</div></div>' +
            '<div class="tiny muted" style="margin-top:10px;text-align:center" id="breath-tip">跟着圆圈的节奏：吸气 4 拍 → 屏息 7 拍 → 呼气 8 拍。</div>',
          footer: '<button class="btn" data-close="1">关闭</button><button class="btn primary" id="breath-start">开始</button>',
          onMount: (root) => {
            const circle = root.querySelector('#breath-circle');
            const tip = root.querySelector('#breath-tip');
            let timer = null, phase = 0, cycles = 0;
            const seq = [
              { text: '吸气', cls: 'inhale', sec: 4 },
              { text: '屏息', cls: '', sec: 7 },
              { text: '呼气', cls: 'exhale', sec: 8 }
            ];
            function step() {
              const s = seq[phase % 3];
              circle.className = 'breath-circle ' + s.cls;
              circle.textContent = s.text;
              tip.textContent = s.text + '… ' + s.sec + ' 拍（完成 ' + cycles + ' 轮）';
              const t = setTimeout(() => {
                phase++;
                if (phase % 3 === 0) cycles++;
                if (cycles >= 2) {
                  clearInterval(timer);
                  tip.textContent = '完成两轮呼吸。现在感觉一下：肩膀有没有松一点？';
                  circle.className = 'breath-circle';
                  circle.textContent = '完成';
                  API.post('/api/psy/game', { uid: uid, name: '4-7-8 呼吸' }).then(() => toast('呼吸练习完成，+5 XP', 'ok')).catch(() => {});
                } else step();
              }, s.sec * 1000);
            }
            root.querySelector('#breath-start').addEventListener('click', (e) => {
              e.currentTarget.disabled = true;
              e.currentTarget.textContent = '进行中…';
              step();
            });
          }
        });
      });

      addMsg('bot', WELCOME);
      paintChips();
      paintProfile(profile);
      paintExercises();
    }
  };
})();
