# -*- coding: utf-8 -*-
"""飞书接入：群机器人 Webhook、自建应用消息、云文档、任务与日程。

只使用标准库。所有调用失败都会返回可读的中文错误，方便在界面里直接排查。
"""
import base64
import datetime as dt
import hashlib
import hmac
import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request
import uuid

import db

CONFIG_KEYS = [
    "feishu_mode", "feishu_domain", "feishu_app_id", "feishu_app_secret",
    "feishu_webhook", "feishu_webhook_secret", "feishu_chat_id",
    "feishu_calendar_id", "feishu_folder_token", "feishu_user_open_id",
]

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class FeishuError(Exception):
    pass


def config(include_secret=False):
    cfg = {}
    for k in CONFIG_KEYS:
        cfg[k] = db.get_setting(k, "")
    cfg["feishu_domain"] = cfg["feishu_domain"] or "https://open.feishu.cn"
    if not include_secret:
        for k in ("feishu_app_secret", "feishu_webhook_secret"):
            if cfg.get(k):
                cfg[k] = "••••••••"
    return cfg


def save_config(payload):
    for k in CONFIG_KEYS:
        if k in payload:
            v = payload.get(k)
            if v == "••••••••":
                continue
            db.set_setting(k, v or "")


def log(action, ok, detail):
    db.run("INSERT INTO feishu_log (action,ok,detail,created_at) VALUES (?,?,?,?)",
           (action, 1 if ok else 0, str(detail)[:500], db.now()))


def _curl_post(url, body, headers, timeout):
    """部分 Windows 环境的 Python TLS 会被飞书网关重置，使用系统 curl 回退。"""
    curl = shutil.which("curl.exe") or shutil.which("curl")
    if not curl:
        raise FeishuError("未找到 curl，无法回退")
    cmd = [curl, "-sS", "--max-time", str(timeout), "-X", "POST", url,
           "-H", "Content-Type: application/json; charset=utf-8",
           "-H", "User-Agent: GradDesk/1.0", "-H", "Expect:",
           "-w", "\n%{http_code}", "--data-binary", "@-"]
    for k, v in (headers or {}).items():
        cmd += ["-H", "%s: %s" % (k, v)]
    try:
        p = subprocess.run(cmd, input=body, capture_output=True, timeout=timeout + 3)
    except Exception as e:
        raise FeishuError("curl 调用失败：%s" % e)
    out = p.stdout.decode("utf-8", "ignore")
    if p.returncode != 0:
        err = p.stderr.decode("utf-8", "ignore")[:200]
        raise FeishuError("curl 返回码 %s：%s" % (p.returncode, err))
    parts = out.rsplit("\n", 1)
    raw = parts[0]
    status = int(parts[1]) if len(parts) == 2 and parts[1].strip().isdigit() else 0
    if status >= 400:
        raise FeishuError("HTTP %s：%s" % (status, raw[:300]))
    try:
        return json.loads(raw)
    except Exception:
        raise FeishuError("飞书返回非 JSON：%s" % raw[:300])


def _post(url, payload, headers=None, timeout=12):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    h = {"Content-Type": "application/json; charset=utf-8"}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, data=body, headers=h, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", "ignore"))
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "ignore")
        raise FeishuError("HTTP %s：%s" % (e.code, raw[:300]))
    except Exception as e:
        try:
            return _curl_post(url, body, headers, timeout)
        except Exception as ce:
            raise FeishuError("网络请求失败：%s；curl 回退失败：%s" % (e, ce))


def _check(data, action):
    code = data.get("code", data.get("StatusCode", 0))
    if code not in (0, None):
        msg = data.get("msg") or data.get("StatusMessage") or data
        raise FeishuError("%s失败（%s）：%s" % (action, code, msg))
    return data


def tenant_token():
    app_id = db.get_setting("feishu_app_id", "")
    secret = db.get_setting("feishu_app_secret", "")
    if not app_id or not secret:
        raise FeishuError("未配置 App ID / App Secret")
    domain = db.get_setting("feishu_domain", "") or "https://open.feishu.cn"
    data = _post(domain.rstrip("/") + "/open-apis/auth/v3/tenant_access_token/internal",
                 {"app_id": app_id, "app_secret": secret})
    _check(data, "获取 tenant_access_token")
    token = data.get("tenant_access_token")
    if not token:
        raise FeishuError("未返回 tenant_access_token")
    return token


def _auth_headers():
    return {"Authorization": "Bearer " + tenant_token()}


# ---------------- 本机 lark-cli 通道 ----------------
def cli_path():
    return shutil.which("lark-cli") or shutil.which("lark-cli.cmd") or shutil.which("lark-cli.exe")


def _cli_json(args, timeout=90, require_ok=True):
    cli = cli_path()
    if not cli:
        raise FeishuError("未找到 lark-cli，请先完成 lark-cli 配置")
    env = dict(os.environ)
    env["LARKSUITE_CLI_NO_UPDATE_NOTIFIER"] = "1"
    env["LARKSUITE_CLI_NO_SKILLS_NOTIFIER"] = "1"
    try:
        p = subprocess.run([cli] + args, capture_output=True, timeout=timeout,
                           cwd=PROJECT_ROOT, env=env)
    except Exception as e:
        raise FeishuError("调用 lark-cli 失败：%s" % e)
    out = p.stdout.decode("utf-8", "ignore")
    err = p.stderr.decode("utf-8", "ignore")
    start = out.find("{")
    if start < 0:
        raise FeishuError("lark-cli 未返回 JSON：%s" % (err or out)[:300])
    try:
        data = json.loads(out[start:])
    except Exception:
        raise FeishuError("lark-cli 返回无法解析：%s" % out[:300])
    if require_ok and not data.get("ok"):
        e = data.get("error") or {}
        raise FeishuError("%s：%s" % (e.get("type", "lark-cli"), e.get("message") or data))
    return data


def _cli_tmp(content):
    name = ".feishu_tmp_" + uuid.uuid4().hex[:10] + ".md"
    with open(os.path.join(PROJECT_ROOT, name), "w", encoding="utf-8") as f:
        f.write(content or "")
    return name


def cli_push(title, content):
    target = []
    if db.get_setting("feishu_chat_id", ""):
        target = ["--chat-id", db.get_setting("feishu_chat_id", "")]
    elif db.get_setting("feishu_user_open_id", ""):
        target = ["--user-id", db.get_setting("feishu_user_open_id", "")]
    else:
        raise FeishuError("CLI 模式需要 chat_id 或 user_open_id")
    name = _cli_tmp(content)
    try:
        _cli_json(["im", "+messages-send", "--as", "bot"] + target +
                  ["--markdown", "@./" + name])
    finally:
        try:
            os.remove(os.path.join(PROJECT_ROOT, name))
        except Exception:
            pass
    return True


def cli_create_doc(title, content):
    name = _cli_tmp(content)
    try:
        data = _cli_json(["docs", "+create", "--as", "user", "--doc-format", "markdown",
                          "--title", title, "--content", "@./" + name])
    finally:
        try:
            os.remove(os.path.join(PROJECT_ROOT, name))
        except Exception:
            pass
    doc = (data.get("data") or {}).get("document") or {}
    return {"document_id": doc.get("document_id", ""), "url": doc.get("url", "")}


def cli_create_task(summary, due="", description=""):
    args = ["task", "+create", "--as", "user", "--summary", summary]
    if due:
        args += ["--due", str(due)[:10]]
    if description:
        args += ["--description", description]
    if db.get_setting("feishu_user_open_id", ""):
        args += ["--assignee", db.get_setting("feishu_user_open_id", "")]
    data = _cli_json(args)
    d = data.get("data") or {}
    return {"task_id": d.get("guid", ""), "url": d.get("url", "")}


def cli_status():
    if not cli_path():
        return {"available": False, "user": False, "message": "未找到 lark-cli"}
    try:
        data = _cli_json(["auth", "status"], timeout=30, require_ok=False)
    except Exception as e:
        return {"available": True, "user": False, "message": str(e)[:160]}
    ident = data.get("identities") or {}
    user = ident.get("user") or {}
    return {"available": True, "user": user.get("status") == "ready",
            "name": user.get("userName", ""), "open_id": user.get("openId", ""),
            "message": "用户身份已授权" if user.get("status") == "ready" else "需要 lark-cli auth login"}


# ---------------- 群机器人 ----------------
def webhook_send(title, content, template="blue"):
    url = db.get_setting("feishu_webhook", "")
    if not url:
        raise FeishuError("未配置群机器人 Webhook")
    payload = {
        "msg_type": "interactive",
        "card": {
            "config": {"wide_screen_mode": True},
            "header": {"template": template, "title": {"tag": "plain_text", "content": title}},
            "elements": [{"tag": "markdown", "content": content}],
        },
    }
    secret = db.get_setting("feishu_webhook_secret", "")
    if secret:
        ts = str(int(time.time()))
        string_to_sign = ts + "\n" + secret
        sign = base64.b64encode(hmac.new(string_to_sign.encode("utf-8"), b"", hashlib.sha256).digest()).decode()
        payload["timestamp"] = ts
        payload["sign"] = sign
    data = _post(url, payload)
    _check(data, "发送群消息")
    return True


# ---------------- 应用消息 ----------------
def bot_send(title, content):
    chat_id = db.get_setting("feishu_chat_id", "")
    if not chat_id:
        raise FeishuError("未配置接收消息的 chat_id")
    domain = db.get_setting("feishu_domain", "") or "https://open.feishu.cn"
    card = {
        "config": {"wide_screen_mode": True},
        "header": {"template": "blue", "title": {"tag": "plain_text", "content": title}},
        "elements": [{"tag": "markdown", "content": content}],
    }
    payload = {"receive_id": chat_id, "msg_type": "interactive",
               "content": json.dumps(card, ensure_ascii=False)}
    data = _post(domain.rstrip("/") + "/open-apis/im/v1/messages?receive_id_type=chat_id",
                 payload, _auth_headers())
    _check(data, "发送应用消息")
    return True


def push(title, content):
    """CLI 模式走 lark-cli；直连模式优先群机器人，再尝试应用消息。"""
    mode = db.get_setting("feishu_mode", "direct")
    if mode == "cli":
        try:
            cli_push(title, content)
            log("cli-push:" + title, True, "lark-cli")
            return [{"channel": "cli", "ok": True}]
        except Exception as e:
            log("cli-push:" + title, False, str(e))
            raise FeishuError(str(e))
    results = []
    try:
        webhook_send(title, content)
        results.append({"channel": "webhook", "ok": True})
    except Exception as e:
        results.append({"channel": "webhook", "ok": False, "error": str(e)})
    try:
        bot_send(title, content)
        results.append({"channel": "app", "ok": True})
    except Exception as e:
        results.append({"channel": "app", "ok": False, "error": str(e)})
    ok = any(r["ok"] for r in results)
    log("push:" + title, ok, results)
    if not ok:
        raise FeishuError("；".join("%s：%s" % (r["channel"], r.get("error")) for r in results))
    return results


# ---------------- 云文档 ----------------
def create_doc(title, content):
    if db.get_setting("feishu_mode", "direct") == "cli":
        res = cli_create_doc(title, content)
        log("cli-create_doc:" + title, True, res.get("document_id", ""))
        return res
    domain = db.get_setting("feishu_domain", "") or "https://open.feishu.cn"
    folder = db.get_setting("feishu_folder_token", "")
    data = _post(domain.rstrip("/") + "/open-apis/docx/v1/documents",
                 {"title": title, "folder_token": folder}, _auth_headers())
    _check(data, "创建云文档")
    doc_id = (data.get("data") or {}).get("document", {}).get("document_id")
    if not doc_id:
        raise FeishuError("创建文档成功但未返回 document_id")

    blocks = []
    for line in (content or "").splitlines():
        line = line.rstrip()
        if not line:
            continue
        if line.startswith("### "):
            blocks.append({"block_type": 5, "heading3": {"elements": [{"text_run": {"content": line[4:]}}]}})
        elif line.startswith("## "):
            blocks.append({"block_type": 4, "heading2": {"elements": [{"text_run": {"content": line[3:]}}]}})
        elif line.startswith("# "):
            blocks.append({"block_type": 3, "heading1": {"elements": [{"text_run": {"content": line[2:]}}]}})
        elif line.startswith("- "):
            blocks.append({"block_type": 12, "bullet": {"elements": [{"text_run": {"content": line[2:]}}]}})
        else:
            blocks.append({"block_type": 2, "text": {"elements": [{"text_run": {"content": line}}]}})
    # 文档根 block 即 document_id
    for i in range(0, len(blocks), 30):
        chunk = blocks[i:i + 30]
        data = _post(domain.rstrip("/") + "/open-apis/docx/v1/documents/%s/blocks/%s/children?document_revision_id=-1"
                     % (doc_id, doc_id), {"children": chunk, "index": i}, _auth_headers())
        _check(data, "写入文档内容")
    log("create_doc:" + title, True, doc_id)
    return {"document_id": doc_id,
            "url": "https://feishu.cn/docx/" + doc_id}


# ---------------- 任务 / 日程 ----------------
def create_task(summary, due="", description=""):
    if db.get_setting("feishu_mode", "direct") == "cli":
        res = cli_create_task(summary, due, description)
        log("cli-create_task:" + summary, True, res.get("task_id", ""))
        return res
    domain = db.get_setting("feishu_domain", "") or "https://open.feishu.cn"
    payload = {"summary": summary, "description": description or ""}
    if due:
        try:
            d = dt.datetime.strptime(due[:10], "%Y-%m-%d")
            ts = int(d.replace(hour=9).timestamp())
            payload["due"] = {"timestamp": str(ts), "is_all_day": True}
        except Exception:
            pass
    data = _post(domain.rstrip("/") + "/open-apis/task/v2/tasks", payload, _auth_headers())
    _check(data, "创建飞书任务")
    task = (data.get("data") or {}).get("task", {})
    log("create_task:" + summary, True, task.get("guid", ""))
    return {"task_id": task.get("guid", ""), "raw": task}


def create_event(summary, start, end, description=""):
    domain = db.get_setting("feishu_domain", "") or "https://open.feishu.cn"
    calendar_id = db.get_setting("feishu_calendar_id", "")
    if not calendar_id:
        raise FeishuError("未配置日历 ID（feishu_calendar_id）")

    def ts(s):
        try:
            if len(str(s)) <= 10:
                return int(dt.datetime.strptime(str(s)[:10], "%Y-%m-%d").replace(hour=9).timestamp())
            return int(dt.datetime.fromisoformat(str(s)).timestamp())
        except Exception:
            return int(time.time())

    payload = {
        "summary": summary,
        "description": description or "",
        "start_time": {"timestamp": str(ts(start)), "timezone": "Asia/Shanghai"},
        "end_time": {"timestamp": str(ts(end)), "timezone": "Asia/Shanghai"},
    }
    data = _post(domain.rstrip("/") + "/open-apis/calendar/v4/calendars/%s/events" % calendar_id,
                 payload, _auth_headers())
    _check(data, "创建日程")
    ev = (data.get("data") or {}).get("event", {})
    log("create_event:" + summary, True, ev.get("event_id", ""))
    return {"event_id": ev.get("event_id", "")}


# ---------------- 自检 ----------------
def status():
    cfg = config()
    mode = cfg.get("feishu_mode") or "direct"
    cs = cli_status() if mode == "cli" else {"available": bool(cli_path()), "user": False}
    checks = {
        "cli": bool(cs.get("available")),
        "cli_user": bool(cs.get("user")),
        "webhook": bool(cfg.get("feishu_webhook")),
        "app": bool(cfg.get("feishu_app_id") and db.get_setting("feishu_app_secret", "")),
        "chat": bool(cfg.get("feishu_chat_id")),
        "calendar": bool(cfg.get("feishu_calendar_id")),
        "folder": bool(cfg.get("feishu_folder_token")),
    }
    if mode == "cli":
        configured = bool(cs.get("user") and (cfg.get("feishu_chat_id") or cfg.get("feishu_user_open_id")))
    else:
        configured = bool(checks["webhook"] or checks["app"])
    return {"configured": configured, "checks": checks, "mode": mode,
            "cli": cs, "domain": cfg["feishu_domain"]}


def test():
    mode = db.get_setting("feishu_mode", "direct")
    out = []
    if mode == "cli":
        cs = cli_status()
        out.append({"name": "lark-cli 用户身份", "ok": bool(cs.get("user")),
                    "detail": cs.get("message", "") + (("（" + cs.get("name", "") + "）") if cs.get("name") else "")})
        out.append({"name": "消息通道", "ok": bool(db.get_setting("feishu_chat_id", "") or db.get_setting("feishu_user_open_id", "")),
                    "detail": "已配置 chat_id / user_open_id" if (db.get_setting("feishu_chat_id", "") or db.get_setting("feishu_user_open_id", "")) else "缺少 chat_id 或 user_open_id"})
        log("test:cli", any(x["ok"] for x in out), out)
        return out
    try:
        token = tenant_token()
        out.append({"name": "应用凭证", "ok": True, "detail": "tenant_access_token 获取成功（%s…）" % token[:8]})
    except Exception as e:
        out.append({"name": "应用凭证", "ok": False, "detail": str(e)})
    try:
        webhook_send("研序 · 连接测试", "这是一条来自**研序工作台**的测试消息。\n\n如果你看到它，说明群机器人已经打通。")
        out.append({"name": "群机器人", "ok": True, "detail": "测试卡片已发送"})
    except Exception as e:
        out.append({"name": "群机器人", "ok": False, "detail": str(e)})
    log("test", any(x["ok"] for x in out), out)
    return out
