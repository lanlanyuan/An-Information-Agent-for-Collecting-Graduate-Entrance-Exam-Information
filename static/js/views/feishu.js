/* 飞书中心 */
(function () {
  const { esc, icon, toast, modal, setBusy, empty } = UI;

  window.Views.feishu = {
    title: '飞书中心',
    subtitle: '把计划、周报与文档同步到飞书',
    async render(el) {
      el.innerHTML = '<div class="loading"><span class="spin"></span>读取飞书配置…</div>';
      let cfg = {}, logs = [];
      try {
        const [c, l] = await Promise.all([API.get('/api/feishu/config'), API.get('/api/feishu/logs')]);
        cfg = c; logs = l;
      } catch (e) {
        el.innerHTML = '<div class="alert">加载失败：' + esc(e.message) + '</div>'; return;
      }
      const status = (App.boot && App.boot.feishu) || { configured: false, checks: {} };
      const checks = status.checks || {};

      el.innerHTML =
        '<div class="connect-grid">' +
          '<div class="card"><div class="card-head"><h3>连接状态</h3><span class="hint">' + (status.configured ? '已配置' : '未配置') + '</span></div><div class="card-body">' +
            '<div class="status-list">' +
              [['lark-cli 可用', 'cli'], ['lark-cli 用户身份', 'cli_user'], ['群机器人', 'webhook'], ['应用凭证', 'app'], ['消息接收 chat_id', 'chat'], ['日历', 'calendar'], ['云文档目录', 'folder']].map(x =>
                '<div class="status-row"><span class="dot ' + (checks[x[1]] ? 'on' : 'off') + '"></span>' + x[0] +
                '<b style="color:' + (checks[x[1]] ? 'var(--brand-2)' : 'var(--muted)') + '">' + (checks[x[1]] ? '已配置' : '未配置') + '</b></div>').join('') +
            '</div>' +
            (status.cli && status.cli.name ? '<div class="tiny muted" style="margin-top:8px">CLI 用户：' + esc(status.cli.name) + '</div>' : '') +
            '<button class="btn primary block" id="fs-test" style="margin-top:13px">' + icon('bolt') + '测试连接</button>' +
            '<div id="fs-test-out" style="margin-top:10px"></div>' +
          '</div></div>' +
          '<div class="card"><div class="card-head"><h3>推送中心</h3><span class="hint">一键发到飞书</span></div><div class="card-body">' +
            '<div class="push-grid">' +
              '<button class="push-card" data-push="daily"><b>' + icon('calendar') + '今日计划</b><span>课程、待办与截止提醒</span><i class="pill">发送</i></button>' +
              '<button class="push-card" data-push="weekly"><b>' + icon('doc') + '每周简报</b><span>任务完成、文献与心情概览</span><i class="pill">发送</i></button>' +
              '<button class="push-card" data-push="submissions"><b>' + icon('compass') + '投稿进展</b><span>当前投稿阶段与备注</span><i class="pill">发送</i></button>' +
              '<button class="push-card" data-push="custom"><b>' + icon('pen') + '自定义消息</b><span>写一段内容推给自己或群里</span><i class="pill">编辑</i></button>' +
            '</div>' +
            '<button class="btn block" id="fs-doc" style="margin-top:10px">' + icon('doc') + '创建飞书云文档</button>' +
          '</div></div>' +
        '</div>' +
        '<div class="card" style="margin-bottom:16px"><div class="card-head"><h3>接入配置</h3><span class="hint">CLI 模式 / 群机器人 / 企业自建应用</span></div><div class="card-body">' +
          '<div class="alert info">推荐「本机 lark-cli」模式：一次授权即可代表你发送消息、创建文档与任务，无需在网页里保存 App Secret。直连模式适合部署到其他机器。</div>' +
          '<div class="field-row"><div class="field"><label>接入方式</label><select class="select" id="fc-mode"><option value="cli"' + ((cfg.feishu_mode || 'cli') === 'cli' ? ' selected' : '') + '>本机 lark-cli（推荐）</option><option value="direct"' + (cfg.feishu_mode === 'direct' ? ' selected' : '') + '>直连应用 / 群机器人</option></select></div>' +
          '<div class="field"><label>飞书用户 open_id（CLI 模式）</label><input class="input" id="fc-user" value="' + esc(cfg.feishu_user_open_id || '') + '" placeholder="ou_xxxxxxxx"><span class="hint">用于把消息和任务发给你本人</span></div></div>' +
          '<div class="field"><label>飞书开放平台域名</label><input class="input" id="fc-domain" value="' + esc(cfg.feishu_domain || 'https://open.feishu.cn') + '" placeholder="https://open.feishu.cn"></div>' +
          '<div class="field-row"><div class="field"><label>群机器人 Webhook</label><input class="input" id="fc-webhook" value="' + esc(cfg.feishu_webhook || '') + '" placeholder="https://open.feishu.cn/open-apis/bot/v2/hook/..."></div>' +
          '<div class="field"><label>Webhook 签名密钥（可选）</label><input class="input" id="fc-wsecret" type="password" value="' + esc(cfg.feishu_webhook_secret || '') + '"></div></div>' +
          '<div class="field-row"><div class="field"><label>App ID</label><input class="input" id="fc-appid" value="' + esc(cfg.feishu_app_id || '') + '" placeholder="cli_xxxxxxxx"></div>' +
          '<div class="field"><label>App Secret</label><input class="input" id="fc-secret" type="password" value="' + esc(cfg.feishu_app_secret || '') + '" placeholder="应用密钥"></div></div>' +
          '<div class="field-row"><div class="field"><label>接收消息的 chat_id</label><input class="input" id="fc-chat" value="' + esc(cfg.feishu_chat_id || '') + '" placeholder="oc_xxxxxxxx"><span class="hint">群设置 → 群机器人 → 获取 chat_id，或通过 API 查询</span></div>' +
          '<div class="field"><label>日历 ID（可选，用于日程同步）</label><input class="input" id="fc-cal" value="' + esc(cfg.feishu_calendar_id || '') + '" placeholder="cal_xxxxxxxx"></div></div>' +
          '<div class="field"><label>云文档目录 folder_token（可选）</label><input class="input" id="fc-folder" value="' + esc(cfg.feishu_folder_token || '') + '" placeholder="fldcnxxxxxxxx"></div>' +
          '<button class="btn primary" id="fc-save">' + icon('check') + '保存配置</button>' +
          '<div class="divider"></div>' +
          '<div class="tiny muted" style="line-height:1.9">' +
            '<b>CLI 模式：</b>在终端完成 <code>lark-cli config init --new</code> 与 <code>lark-cli auth login</code> 后，填入你的 open_id 即可；后端会调用本机 lark-cli 发送消息、创建文档与任务。<br>' +
            '<b>怎么拿 Webhook：</b>飞书群 → 设置 → 群机器人 → 添加「自定义机器人」→ 复制 Webhook 地址；如开启签名校验，把密钥一起填入。<br>' +
            '<b>怎么拿 App 凭证：</b>飞书开放平台 → 创建企业自建应用 → 凭证与基础信息；开通云文档、任务、日历、消息权限后发布版本。<br>' +
            '<b>创建文档失败？</b>检查应用是否有 <code>docx:document</code> 权限，以及 folder_token 是否已授权给应用。' +
          '</div>' +
        '</div></div>' +
        '<div class="card"><div class="card-head"><h3>调用记录</h3><span class="hint">最近 40 条</span></div><div class="card-body"><div class="table-wrap"><table class="table"><thead><tr><th>时间</th><th>动作</th><th>结果</th><th>详情</th></tr></thead><tbody>' +
          (logs.length ? logs.map(l => '<tr><td class="tiny muted">' + esc((l.created_at || '').replace('T', ' ').slice(5, 16)) + '</td><td>' + esc(l.action) + '</td>' +
            '<td class="' + (l.ok ? 'log-ok' : 'log-fail') + '">' + (l.ok ? '成功' : '失败') + '</td>' +
            '<td class="tiny muted" style="max-width:420px;word-break:break-all">' + esc((l.detail || '').slice(0, 180)) + '</td></tr>').join('')
            : '<tr><td colspan="4">' + empty('send', '还没有调用记录', '测试连接或推送一条消息后会出现在这里。') + '</td></tr>') +
        '</tbody></table></div></div></div>';

      el.querySelector('#fc-save').addEventListener('click', async (e) => {
        const btn = e.currentTarget;
        setBusy(btn, true, '保存中…');
        try {
          const payload = {
            feishu_mode: el.querySelector('#fc-mode').value,
            feishu_user_open_id: el.querySelector('#fc-user').value.trim(),
            feishu_domain: el.querySelector('#fc-domain').value.trim(),
            feishu_webhook: el.querySelector('#fc-webhook').value.trim(),
            feishu_webhook_secret: el.querySelector('#fc-wsecret').value,
            feishu_app_id: el.querySelector('#fc-appid').value.trim(),
            feishu_app_secret: el.querySelector('#fc-secret').value,
            feishu_chat_id: el.querySelector('#fc-chat').value.trim(),
            feishu_calendar_id: el.querySelector('#fc-cal').value.trim(),
            feishu_folder_token: el.querySelector('#fc-folder').value.trim()
          };
          await API.post('/api/feishu/config', payload);
          toast('配置已保存', 'ok');
          await App.refreshBoot();
          window.Views.feishu.render(el);
        } catch (err) { toast(err.message, 'err'); }
        setBusy(btn, false);
      });

      el.querySelector('#fs-test').addEventListener('click', async (e) => {
        const btn = e.currentTarget;
        setBusy(btn, true, '测试中…');
        const out = el.querySelector('#fs-test-out');
        try {
          const r = await API.post('/api/feishu/test', {});
          out.innerHTML = r.results.map(x =>
            '<div class="status-row"><span class="dot ' + (x.ok ? 'on' : 'off') + '"></span>' + esc(x.name) +
            '<b style="color:' + (x.ok ? 'var(--brand-2)' : 'var(--danger)') + '">' + (x.ok ? '通过' : '失败') + '</b></div>' +
            '<div class="tiny muted" style="margin:-3px 0 6px 15px">' + esc(x.detail || '') + '</div>').join('');
          toast('测试完成', 'ok');
        } catch (err) {
          out.innerHTML = '<div class="alert">' + esc(err.message) + '</div>';
        }
        setBusy(btn, false);
      });

      el.querySelectorAll('[data-push]').forEach(b => b.addEventListener('click', async (e) => {
        const kind = b.dataset.push;
        if (kind === 'custom') {
          modal({
            title: '自定义飞书消息',
            body: '<div class="field"><label>标题</label><input class="input" id="cm-title" value="研序提醒"></div>' +
              '<div class="field"><label>内容（支持 **加粗**）</label><textarea class="textarea" id="cm-content" rows="6"></textarea></div>',
            footer: '<button class="btn" data-close="1">取消</button><button class="btn primary" id="cm-send">发送</button>',
            onMount: (root, close) => {
              root.querySelector('#cm-send').addEventListener('click', async (ev) => {
                const btn = ev.currentTarget;
                setBusy(btn, true, '发送中…');
                try {
                  await API.post('/api/feishu/push', { title: root.querySelector('#cm-title').value, content: root.querySelector('#cm-content').value });
                  close(); toast('消息已发送', 'ok');
                } catch (err) { toast(err.message, 'err'); setBusy(btn, false); }
              });
            }
          });
          return;
        }
        const btn = e.currentTarget;
        setBusy(btn, true, '发送中…');
        try {
          await API.post('/api/feishu/push', { kind: kind });
          toast('已推送到飞书', 'ok');
        } catch (err) { toast(err.message, 'err'); }
        setBusy(btn, false);
      }));

      el.querySelector('#fs-doc').addEventListener('click', () => {
        modal({
          title: '创建飞书云文档',
          body: '<div class="field"><label>文档标题</label><input class="input" id="doc-title" value="研序 · ' + new Date().toISOString().slice(0, 10) + '"></div>' +
            '<div class="field"><label>内容（Markdown，支持 # 标题、- 列表）</label><textarea class="textarea" id="doc-content" rows="10" placeholder="## 今日计划&#10;- ..."></textarea></div>',
          footer: '<button class="btn" data-close="1">取消</button><button class="btn primary" id="doc-send">创建</button>',
          onMount: (root, close) => {
            root.querySelector('#doc-send').addEventListener('click', async (ev) => {
              const btn = ev.currentTarget;
              setBusy(btn, true, '创建中…');
              try {
                const r = await API.post('/api/feishu/doc', { title: root.querySelector('#doc-title').value, content: root.querySelector('#doc-content').value });
                close(); toast('文档已创建：' + (r.document_id || ''), 'ok');
              } catch (err) { toast(err.message, 'err'); setBusy(btn, false); }
            });
          }
        });
      });
    }
  };
})();
