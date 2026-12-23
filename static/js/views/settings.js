/* 数据设置 */
(function () {
  const { esc, icon, toast, modal, confirm, setBusy } = UI;

  window.Views.settings = {
    title: '数据设置',
    subtitle: '个人信息、备份与本地数据',
    async render(el) {
      let s = {};
      try { s = await API.get('/api/settings'); } catch (e) {
        el.innerHTML = '<div class="alert">加载失败：' + esc(e.message) + '</div>'; return;
      }
      el.innerHTML =
        '<div class="settings-grid">' +
          '<div class="settings-card"><h3>个人信息</h3><p>用于总览问候与飞书推送，只保存在本地。</p>' +
            '<div class="field"><label>称呼</label><input class="input" id="st-name" value="' + esc(s.profile_name || '') + '"></div>' +
            '<div class="field"><label>学校 / 单位</label><input class="input" id="st-school" value="' + esc(s.profile_school || '') + '" placeholder="例如：某某大学"></div>' +
            '<div class="field"><label>专业 / 方向</label><input class="input" id="st-major" value="' + esc(s.profile_major || '') + '" placeholder="例如：计算机 / 人工智能"></div>' +
            '<button class="btn primary" id="st-save">' + icon('check') + '保存信息</button>' +
          '</div>' +
          '<div class="settings-card"><h3>数据管理</h3><p>所有数据保存在本机 SQLite（<code>data/workbench.db</code>），不会上传到任何服务器。</p>' +
            '<div class="settings-actions">' +
              '<button class="btn" id="st-export">' + icon('download') + '导出全部数据</button>' +
              '<button class="btn" id="st-import">' + icon('upload') + '导入备份</button>' +
              '<button class="btn danger" id="st-reset">' + icon('refresh') + '恢复示例数据</button>' +
            '</div>' +
            '<input type="file" id="st-file" accept=".json,application/json" hidden>' +
            '<div class="alert" style="margin-top:13px">导入会覆盖当前文献、任务、课程、成绩、岗位与投稿记录。建议先导出备份。</div>' +
          '</div>' +
          '<div class="settings-card"><h3>工作台模块</h3><p>由三个 WorkBuddy 原型整合而成，并补充了论文工坊与求职模块。</p>' +
            '<div class="kv"><span>文献工作台</span><b>文献库 · 逻辑网络 · 期刊投稿</b></div>' +
            '<div class="kv"><span>课表绩点助手</span><b>日程任务 · 课程绩点 · 上课倒计时</b></div>' +
            '<div class="kv"><span>心理陪伴 Agent</span><b>对话 · 成长 · 心情 · 解压小游戏</b></div>' +
            '<div class="kv"><span>论文与求职</span><b>观点碰撞 · 综述拆解 · 简历匹配 · STAR</b></div>' +
            '<div class="kv"><span>飞书</span><b>群机器人 · 应用消息 · 云文档 · 任务 · 日程</b></div>' +
          '</div>' +
          '<div class="settings-card"><h3>关于</h3><p>研序是一个本地优先的研究生工作台。心理支持为辅助工具，不替代专业诊断与治疗；期刊指标与在线数据仅供参考。</p>' +
            '<div class="kv"><span>版本</span><b>1.0.0</b></div>' +
            '<div class="kv"><span>后端</span><b>Python 标准库 HTTP + SQLite</b></div>' +
            '<div class="kv"><span>前端</span><b>原生 HTML / CSS / JavaScript</b></div>' +
            '<div class="kv"><span>数据位置</span><b>data/workbench.db</b></div>' +
            '<div class="alert" style="margin-top:12px">心理危机时请拨 <b>12356</b>；紧急危险拨 <b>110 / 120</b>。学校心理中心通常可预约免费咨询。</div>' +
          '</div>' +
        '</div>';

      el.querySelector('#st-save').addEventListener('click', async (e) => {
        const btn = e.currentTarget;
        setBusy(btn, true, '保存中…');
        try {
          await API.post('/api/settings', {
            profile_name: el.querySelector('#st-name').value.trim() || '研究生',
            profile_school: el.querySelector('#st-school').value.trim(),
            profile_major: el.querySelector('#st-major').value.trim()
          });
          await App.refreshBoot();
          toast('个人信息已保存', 'ok');
          window.Views.settings.render(el);
        } catch (err) { toast(err.message, 'err'); }
        setBusy(btn, false);
      });

      el.querySelector('#st-export').addEventListener('click', async () => {
        try {
          const data = await API.get('/api/export');
          const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
          const a = document.createElement('a');
          a.href = URL.createObjectURL(blob);
          a.download = '研序备份_' + new Date().toISOString().slice(0, 10) + '.json';
          a.click();
          setTimeout(() => URL.revokeObjectURL(a.href), 2000);
          toast('备份已导出', 'ok');
        } catch (e) { toast(e.message, 'err'); }
      });

      el.querySelector('#st-import').addEventListener('click', () => el.querySelector('#st-file').click());
      el.querySelector('#st-file').addEventListener('change', async (e) => {
        const file = e.target.files[0];
        if (!file) return;
        try {
          const text = await file.text();
          const data = JSON.parse(text);
          await API.post('/api/import', { data: data });
          toast('备份已导入，正在刷新…', 'ok');
          setTimeout(() => location.reload(), 700);
        } catch (err) { toast('导入失败：' + err.message, 'err'); }
      });

      el.querySelector('#st-reset').addEventListener('click', () => confirm('恢复示例数据', '当前的文献、任务、课程、成绩与岗位会被清空并替换为示例数据，确定继续吗？', async () => {
        await API.post('/api/reset', {});
        toast('已恢复示例数据', 'ok');
        setTimeout(() => location.reload(), 600);
      }));
    }
  };
})();
