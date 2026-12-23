# -*- coding: utf-8 -*-
"""研序 · 研究生工作台 —— 单文件 HTTP 服务（标准库，PDF 识别可选 pypdf）。

启动：python server.py
默认：http://127.0.0.1:8777
"""
import base64
import datetime as dt
import json
import mimetypes
import os
import re
import sys
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import db  # noqa: E402
from engine import dialog  # noqa: E402
from engine.growth import Growth  # noqa: E402
from engine.retriever import get_kb  # noqa: E402
from modules import career, datasets, feishu, jobfeed, learning, literature, resume, textbook, workflow  # noqa: E402

KB = get_kb(os.path.join(BASE, "kb"))
GROWTH = Growth(os.path.join(BASE, "data", "psy.db"))
STATIC = os.path.join(BASE, "static")
MAX_BODY = 20 * 1024 * 1024


def today():
    return dt.date.today().isoformat()


def json_default(o):
    return str(o)


class ApiError(Exception):
    def __init__(self, message, code=400):
        super().__init__(message)
        self.code = code
        self.message = message


def body_json(handler):
    n = int(handler.headers.get("Content-Length") or 0)
    if n > MAX_BODY:
        raise ApiError("请求体过大", 413)
    raw = handler.rfile.read(n) if n else b"{}"
    try:
        return json.loads(raw.decode("utf-8"))
    except Exception:
        raise ApiError("请求体不是合法 JSON")


def field(payload, name, default=None):
    return payload.get(name, default)


def new_id(prefix):
    return db.uid(prefix)


def api_call(fn, *args, **kwargs):
    """调用模块函数，把参数/查找错误统一转换成 ApiError。"""
    try:
        return fn(*args, **kwargs)
    except ValueError as e:
        raise ApiError(str(e), 400)
    except LookupError as e:
        raise ApiError(str(e), 404)


def paper_get(pid):
    p = db.one("SELECT * FROM papers WHERE id=?", (pid,))
    if not p:
        raise ApiError("文献不存在", 404)
    return p


def build_digest(kind):
    name = db.get_setting("profile_name", "同学")
    if kind == "daily":
        weekday = dt.date.today().isoweekday()
        courses = db.rows("SELECT * FROM courses WHERE weekday=? ORDER BY start_period", (weekday,))
        tasks = db.rows("SELECT * FROM tasks WHERE done=0 ORDER BY (due IS NULL), due LIMIT 8")
        lines = ["**%s**，这是今天的安排。" % name, ""]
        if courses:
            lines.append("**今日课程**")
            for c in courses:
                lines.append("- %s · %s（%s，第 %s–%s 节）" % (
                    c["name"], c["location"] or "地点待定", c["teacher"] or "—", c["start_period"], c["end_period"]))
        else:
            lines.append("今天没有排课，适合安排一段深度工作。")
        lines.append("")
        if tasks:
            lines.append("**待办（按截止时间）**")
            for t in tasks:
                lines.append("- [%s] %s%s" % ({"high": "高", "medium": "中", "low": "低"}.get(t["priority"], "中"),
                                              t["title"], (" · " + t["due"]) if t["due"] else ""))
        else:
            lines.append("待办清单是空的，可以推进论文或读一篇文献。")
        return "今日计划 · " + dt.date.today().strftime("%m月%d日"), "\n".join(lines)
    if kind == "weekly":
        start = (dt.date.today() - dt.timedelta(days=dt.date.today().weekday())).isoformat()
        tasks = db.rows("SELECT * FROM tasks WHERE due>=?", (start,))
        done = len([t for t in tasks if t["done"]])
        papers = db.rows("SELECT status, COUNT(*) c FROM papers GROUP BY status")
        subs = db.rows("SELECT * FROM submissions ORDER BY updated_at DESC LIMIT 5")
        prof = GROWTH.profile(db.get_setting("psy_uid", "default"))
        avg = round(sum(m["score"] for m in prof["moods"]) / len(prof["moods"]), 1) if prof["moods"] else "—"
        lines = ["**本周研究简报**", "", "- 本周任务：%d 项，已完成 %d 项" % (len(tasks), done),
                 "- 文献状态：" + "，".join("%s %d" % ({"unread": "未读", "reading": "在读", "done": "精读"}.get(x["status"], x["status"]), x["c"]) for x in papers),
                 "- 最近心情均分：%s / 10" % avg, ""]
        if subs:
            lines.append("**投稿进展**")
            for s in subs:
                lines.append("- %s · %s（%s）" % (s["journal"], s["title"][:36], s["stage"]))
        lines.append("")
        lines.append("下周只定一个最重要的目标，把它写进任务清单。")
        return "每周研究简报", "\n".join(lines)
    if kind == "submissions":
        subs = db.rows("SELECT * FROM submissions ORDER BY updated_at DESC")
        lines = ["**投稿追踪**", ""]
        for s in subs:
            lines.append("- **%s**｜%s｜%s｜更新 %s" % (s["journal"], s["title"], s["stage"], s["updated_at"] or "—"))
            if s["note"]:
                lines.append("  - " + s["note"])
        return "投稿进展提醒", "\n".join(lines) if subs else "还没有投稿记录。"
    raise ApiError("未知的推送类型")


def _csv(v):
    if isinstance(v, list):
        return [str(x) for x in v if str(x).strip()]
    return [x.strip() for x in re.split(r"[,;]", str(v or "")) if x.strip()]


def _flag(v):
    return str(v).lower() in ("1", "true", "yes", "on")


def run_feed_query(p):
    limit = max(1, min(60, int(p.get("limit") or 20)))
    offset = max(0, int(p.get("offset") or 0))
    rtext = p.get("resume")
    if rtext is None:
        rtext = db.get_setting("resume_text", "")
    profile = jobfeed.build_profile(rtext) if str(rtext or "").strip() else None
    return jobfeed.query(
        q=p.get("q") or "", sources=_csv(p.get("sources") or p.get("source")),
        categories=_csv(p.get("categories") or p.get("category")),
        cities=_csv(p.get("cities") or p.get("city")),
        types=_csv(p.get("types") or p.get("type")),
        newgrad=_flag(p.get("newgrad")), salary=_flag(p.get("salary")),
        china=_flag(p.get("china")), profile=profile, limit=limit, offset=offset,
        sort=p.get("sort") or "score")


class Handler(BaseHTTPRequestHandler):
    server_version = "GradDesk/1.0"

    def log_message(self, fmt, *args):
        sys.stdout.write("[%s] %s\n" % (dt.datetime.now().strftime("%H:%M:%S"), fmt % args))

    # ---------- 基础响应 ----------
    def send_json(self, data, code=200):
        raw = json.dumps(data, ensure_ascii=False, default=json_default).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(raw)

    def send_text(self, text, code=200, ctype="text/plain; charset=utf-8"):
        raw = text.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,PUT,DELETE,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        self.dispatch("GET")

    def do_POST(self):
        self.dispatch("POST")

    def do_PUT(self):
        self.dispatch("PUT")

    def do_DELETE(self):
        self.dispatch("DELETE")

    def dispatch(self, method):
        path = urllib.parse.urlparse(self.path).path
        try:
            if not path.startswith("/api/"):
                return self.static(path)
            payload = body_json(self) if method in ("POST", "PUT") else {}
            data = self.route(method, path, payload)
            self.send_json(data)
        except ApiError as e:
            self.send_json({"error": e.message}, e.code)
        except feishu.FeishuError as e:
            self.send_json({"error": str(e)}, 400)
        except Exception as e:
            traceback.print_exc()
            self.send_json({"error": "服务器内部错误：%s" % e}, 500)

    def static(self, path):
        if path in ("/", ""):
            path = "/index.html"
        rel = urllib.parse.unquote(path.lstrip("/"))
        target = os.path.abspath(os.path.join(STATIC, rel))
        if not target.startswith(os.path.abspath(STATIC)) or not os.path.isfile(target):
            return self.send_text("Not found", 404)
        ctype = mimetypes.guess_type(target)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype += "; charset=utf-8"
        with open(target, "rb") as f:
            raw = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(raw)

    # ---------- 路由 ----------
    def route(self, method, path, p):
        # 元信息
        if method == "GET" and path == "/api/bootstrap":
            return self.bootstrap()
        if method == "GET" and path == "/api/dashboard":
            return self.dashboard()

        # 文献
        if path == "/api/papers" and method == "GET":
            return db.rows("SELECT * FROM papers ORDER BY year DESC, created_at DESC")
        if path == "/api/papers" and method == "POST":
            return self.paper_create(p)
        if path == "/api/papers/import" and method == "POST":
            return self.paper_import(p)
        if path == "/api/papers/analyze" and method == "POST":
            return self.paper_analyze(p)
        m = re.match(r"^/api/papers/([\w-]+)$", path)
        if m and method == "PUT":
            return self.paper_update(m.group(1), p)
        if m and method == "DELETE":
            return self.paper_delete(m.group(1))
        m = re.match(r"^/api/papers/([\w-]+)/notes$", path)
        if m and method == "GET":
            return db.rows("SELECT * FROM notes WHERE paper_id=? ORDER BY created_at DESC", (m.group(1),))

        # 关系
        if path == "/api/edges":
            if method == "GET":
                return db.rows("SELECT * FROM edges")
            if method == "POST":
                eid = new_id("e")
                db.run("INSERT INTO edges (id,source,target,type,created_at) VALUES (?,?,?,?,?)",
                       (eid, p.get("source"), p.get("target"), p.get("type", "cites"), db.now()))
                return {"id": eid}
        m = re.match(r"^/api/edges/([\w-]+)$", path)
        if m and method == "DELETE":
            db.run("DELETE FROM edges WHERE id=?", (m.group(1),))
            return {"ok": True}

        # 批注
        if path == "/api/notes" and method == "POST":
            nid = new_id("n")
            db.run("INSERT INTO notes (id,paper_id,quote,body,kind,created_at) VALUES (?,?,?,?,?,?)",
                   (nid, p.get("paper_id"), p.get("quote", ""), p.get("body", ""),
                    p.get("kind", "idea"), db.now()))
            return {"id": nid}
        m = re.match(r"^/api/notes/([\w-]+)$", path)
        if m and method == "DELETE":
            db.run("DELETE FROM notes WHERE id=?", (m.group(1),))
            return {"ok": True}

        # 期刊
        if path == "/api/journals":
            if method == "GET":
                return db.rows("SELECT * FROM journals ORDER BY (cas=0), cas, impact DESC")
            if method == "POST":
                jid = db.run("""INSERT INTO journals (name,abbr,field,jcr,cas,impact,publisher,tier,note)
                                VALUES (?,?,?,?,?,?,?,?,?)""",
                             (p.get("name"), p.get("abbr", ""), p.get("field", ""), p.get("jcr", "—"),
                              int(p.get("cas") or 0), p.get("impact") or None, p.get("publisher", ""),
                              p.get("tier", ""), p.get("note", "")))
                return {"id": jid}
        m = re.match(r"^/api/journals/(\d+)$", path)
        if m and method == "DELETE":
            db.run("DELETE FROM journals WHERE id=?", (int(m.group(1)),))
            return {"ok": True}
        if path == "/api/journals/lookup" and method == "GET":
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("q", [""])[0]
            return literature.journal_lookup(q)

        # 投稿
        if path == "/api/submissions":
            if method == "GET":
                return db.rows("SELECT * FROM submissions ORDER BY updated_at DESC")
            if method == "POST":
                sid = new_id("s")
                db.run("""INSERT INTO submissions (id,journal,title,stage,submitted_at,updated_at,note)
                          VALUES (?,?,?,?,?,?,?)""",
                       (sid, p.get("journal"), p.get("title"), p.get("stage", "准备中"),
                        p.get("submitted_at", ""), today(), p.get("note", "")))
                return {"id": sid}
        m = re.match(r"^/api/submissions/([\w-]+)$", path)
        if m and method == "PUT":
            return self.update_row("submissions", m.group(1), p)
        if m and method == "DELETE":
            db.run("DELETE FROM submissions WHERE id=?", (m.group(1),))
            return {"ok": True}

        # 任务
        if path == "/api/tasks":
            if method == "GET":
                return db.rows("SELECT * FROM tasks ORDER BY done, (due IS NULL), due, priority")
            if method == "POST":
                tid = new_id("t")
                db.run("""INSERT INTO tasks (id,title,type,due,priority,done,note,created_at)
                          VALUES (?,?,?,?,?,?,?,?)""",
                       (tid, p.get("title"), p.get("type", "research"), p.get("due", ""),
                        p.get("priority", "medium"), 1 if p.get("done") else 0, p.get("note", ""), db.now()))
                return {"id": tid}
        m = re.match(r"^/api/tasks/([\w-]+)$", path)
        if m and method == "PUT":
            return self.update_row("tasks", m.group(1), p)
        if m and method == "DELETE":
            db.run("DELETE FROM tasks WHERE id=?", (m.group(1),))
            return {"ok": True}
        m = re.match(r"^/api/tasks/([\w-]+)/feishu$", path)
        if m and method == "POST":
            t = db.one("SELECT * FROM tasks WHERE id=?", (m.group(1),))
            if not t:
                raise ApiError("任务不存在", 404)
            res = feishu.create_task(t["title"], t["due"], t["note"])
            db.run("UPDATE tasks SET feishu_task_id=? WHERE id=?", (res.get("task_id", ""), t["id"]))
            return res
        if path == "/api/tasks/push" and method == "POST":
            title, content = build_digest(p.get("kind", "daily"))
            return {"results": feishu.push(title, content)}

        # 课程 & 绩点
        if path == "/api/courses":
            if method == "GET":
                return db.rows("SELECT * FROM courses ORDER BY weekday, start_period")
            if method == "POST":
                cid = new_id("c")
                db.run("""INSERT INTO courses (id,name,teacher,weekday,start_period,end_period,weeks,location,kind)
                          VALUES (?,?,?,?,?,?,?,?,?)""",
                       (cid, p.get("name"), p.get("teacher", ""), int(p.get("weekday") or 1),
                        int(p.get("start_period") or 1), int(p.get("end_period") or 1),
                        p.get("weeks", "1-16"), p.get("location", ""), p.get("kind", "专业课")))
                return {"id": cid}
        m = re.match(r"^/api/courses/([\w-]+)$", path)
        if m and method == "PUT":
            return self.update_row("courses", m.group(1), p)
        if m and method == "DELETE":
            db.run("DELETE FROM courses WHERE id=?", (m.group(1),))
            return {"ok": True}

        if path == "/api/grades":
            if method == "GET":
                return db.rows("SELECT * FROM grades ORDER BY term DESC, name")
            if method == "POST":
                gid = new_id("g")
                db.run("INSERT INTO grades (id,name,credit,score,included,term) VALUES (?,?,?,?,?,?)",
                       (gid, p.get("name"), float(p.get("credit") or 0), float(p.get("score") or 0),
                        1 if p.get("included", True) else 0, p.get("term", "")))
                return {"id": gid}
        m = re.match(r"^/api/grades/([\w-]+)$", path)
        if m and method == "PUT":
            return self.update_row("grades", m.group(1), p)
        if m and method == "DELETE":
            db.run("DELETE FROM grades WHERE id=?", (m.group(1),))
            return {"ok": True}
        if path == "/api/grades/summary" and method == "GET":
            gs = db.rows("SELECT * FROM grades WHERE included=1")
            credits = sum(g["credit"] for g in gs)
            weighted = sum(g["credit"] * g["score"] for g in gs)
            gpa_pts = sum(g["credit"] * score_to_gpa(g["score"]) for g in gs)
            return {"credits": round(credits, 1),
                    "avg": round(weighted / credits, 2) if credits else 0,
                    "gpa": round(gpa_pts / credits, 2) if credits else 0,
                    "count": len(gs)}

        # 公开岗位数据源
        if path == "/api/jobs/feed/status" and method == "GET":
            return jobfeed.status()
        if path == "/api/jobs/feed/sync" and method == "POST":
            return {"started": jobfeed.start_sync(), "status": jobfeed.status()}
        if path == "/api/jobs/feed/detail" and method == "GET":
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            jid = (q.get("id") or [""])[0]
            job = next((x for x in jobfeed.load() if x.get("id") == jid), None)
            if not job:
                raise ApiError("岗位不存在", 404)
            return job
        if path == "/api/jobs/feed":
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            params = {k: v[0] for k, v in q.items()}
            return run_feed_query(params)
        if path == "/api/jobs/feed/query" and method == "POST":
            return run_feed_query(p)
        if path == "/api/jobs/feed/import" and method == "POST":
            job = next((x for x in jobfeed.load() if x.get("id") == p.get("id")), None)
            if not job:
                raise ApiError("岗位不存在", 404)
            url = job.get("originUrl") or job.get("url") or ""
            title = job.get("title") or job.get("displayTitle")
            old = db.one("SELECT id FROM jobs WHERE company=? AND title=? AND (jd LIKE ? OR note LIKE ?)",
                         (job.get("company"), title, "%" + url + "%", "%" + url + "%")) if url else None
            if old:
                return {"ok": True, "id": old["id"], "duplicated": True}
            jd = (job.get("description") or "") + "\n\n来源：%s\n原始链接：%s" % (job.get("sourceName"), url)
            rtext = db.get_setting("resume_text", "")
            profile = jobfeed.build_profile(rtext) if rtext.strip() else None
            score = jobfeed.score_job(job, profile)["score"] if profile else 0
            jid = new_id("j")
            note = "公开岗位 · %s%s" % (job.get("sourceName") or "", (" · 截止 " + job["deadline"]) if job.get("deadline") else "")
            db.run("""INSERT INTO jobs (id,company,title,jd,status,match,note,created_at)
                      VALUES (?,?,?,?,?,?,?,?)""",
                   (jid, job.get("company"), title, jd,
                    p.get("status") or "感兴趣", score, note, db.now()))
            return {"ok": True, "id": jid, "score": score, "duplicated": False}

        if path == "/api/jobs":
            if method == "GET":
                return db.rows("SELECT * FROM jobs ORDER BY created_at DESC")
            if method == "POST":
                jid = new_id("j")
                db.run("""INSERT INTO jobs (id,company,title,jd,status,match,note,created_at)
                          VALUES (?,?,?,?,?,?,?,?)""",
                       (jid, p.get("company"), p.get("title"), p.get("jd", ""), p.get("status", "感兴趣"),
                        0, p.get("note", ""), db.now()))
                return {"id": jid}
        m = re.match(r"^/api/jobs/([\w-]+)$", path)
        if m and method == "PUT":
            return self.update_row("jobs", m.group(1), p)
        if m and method == "DELETE":
            db.run("DELETE FROM jobs WHERE id=?", (m.group(1),))
            return {"ok": True}

        if path == "/api/career/resume" and method == "POST":
            try:
                if p.get("text") is not None:
                    return resume.analyze(p.get("filename") or "pasted.txt", text=p.get("text"))
                raw = base64.b64decode(p.get("data") or "", validate=True)
                return resume.analyze(p.get("filename") or "resume", raw=raw)
            except resume.ResumeError as e:
                raise ApiError(str(e), 400)
            except Exception as e:
                if isinstance(e, ApiError):
                    raise
                raise ApiError("简历解析失败：%s" % e, 400)
        if path == "/api/career/match" and method == "POST":
            rtext = p.get("resume") or db.get_setting("resume_text", "")
            job = db.one("SELECT * FROM jobs WHERE id=?", (p.get("job_id"),)) if p.get("job_id") else None
            jd = p.get("jd") or (job["jd"] if job else "")
            res = career.match_resume(rtext, jd)
            if job:
                db.run("UPDATE jobs SET match=? WHERE id=?", (res["score"], job["id"]))
                res["job"] = {"id": job["id"], "company": job["company"], "title": job["title"]}
            return res
        if path == "/api/career/questions" and method == "GET":
            return career.QUESTIONS
        if path == "/api/career/star" and method == "POST":
            res = career.star_score(p.get("question", ""), p.get("answer", ""))
            iid = new_id("i")
            db.run("""INSERT INTO interviews (id,question,category,answer,score,detail,created_at)
                      VALUES (?,?,?,?,?,?,?)""",
                   (iid, p.get("question", ""), p.get("category", "行为"), p.get("answer", ""),
                    res["score"], json.dumps(res, ensure_ascii=False), db.now()))
            res["id"] = iid
            return res
        if path == "/api/career/history" and method == "GET":
            return db.rows("SELECT id,question,category,answer,score,created_at FROM interviews ORDER BY created_at DESC LIMIT 30")

        # 论文工坊
        if path == "/api/studio/collide" and method == "POST":
            ids = p.get("ids") or []
            ps = [db.one("SELECT * FROM papers WHERE id=?", (i,)) for i in ids]
            return literature.collide([x for x in ps if x])
        if path == "/api/studio/outline" and method == "POST":
            ids = p.get("ids") or []
            ps = [db.one("SELECT * FROM papers WHERE id=?", (i,)) for i in ids]
            return {"markdown": literature.outline([x for x in ps if x])}

        # AI 学习 / 开发者社区
        if path == "/api/learning/overview" and method == "GET":
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            force = (q.get("force") or ["0"])[0] in ("1", "true", "yes")
            return learning.overview(force)
        if path == "/api/learning/progress":
            if method == "GET":
                return learning.progress()
            if method == "POST":
                return api_call(learning.set_progress, p.get("key"),
                                p.get("done") if "done" in p else None,
                                p.get("note") if "note" in p else None)

        # 科研工作流
        if path == "/api/workflow/templates" and method == "GET":
            return workflow.templates()
        if path == "/api/workflow/route" and method == "POST":
            return workflow.route(p.get("question") or "")
        if path == "/api/workflow/stats" and method == "GET":
            return workflow.stats()
        if path == "/api/workflow/projects":
            if method == "GET":
                return workflow.list_projects()
            if method == "POST":
                return api_call(workflow.create_project, p.get("title"), p.get("template") or "topic",
                                p.get("question") or "")
        m = re.match(r"^/api/workflow/projects/([\w-]+)$", path)
        if m and method == "GET":
            return api_call(workflow.get_project, m.group(1))
        if m and method == "PUT":
            return api_call(workflow.update_project, m.group(1), p)
        if m and method == "DELETE":
            return workflow.delete_project(m.group(1))
        m = re.match(r"^/api/workflow/projects/([\w-]+)/stage$", path)
        if m and method == "POST":
            return api_call(workflow.toggle_stage, m.group(1), p.get("stage_id"),
                            bool(p.get("done")), p.get("note") or "", p.get("artifact") or "")

        # 教材知识库（RAG）
        if path == "/api/kb/books":
            if method == "GET":
                return textbook.list_books()
            if method == "POST":
                if p.get("text"):
                    return api_call(textbook.import_book, p.get("title"), p.get("filename") or "pasted.txt",
                                    None, p.get("text"), p.get("author") or "")
                raw = base64.b64decode(p.get("data") or "", validate=True)
                return api_call(textbook.import_book, p.get("title"), p.get("filename") or "book",
                                raw, None, p.get("author") or "")
        m = re.match(r"^/api/kb/books/([\w-]+)$", path)
        if m and method == "DELETE":
            return textbook.delete_book(m.group(1))
        if m and method == "PUT":
            return api_call(textbook.update_book, m.group(1), p)
        m = re.match(r"^/api/kb/books/([\w-]+)/cite$", path)
        if m and method == "GET":
            q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).items()}
            return api_call(textbook.book_cite, m.group(1), q.get("page") or None)
        if path == "/api/kb/search" and method == "GET":
            q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).items()}
            return textbook.search(q.get("q", ""), q.get("book") or None, q.get("limit") or 8)
        if path == "/api/kb/answer" and method == "GET":
            q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).items()}
            return api_call(textbook.answer, q.get("q", ""), q.get("book") or None, q.get("limit") or 5)
        if path == "/api/kb/compare" and method == "GET":
            q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).items()}
            return api_call(textbook.compare, q.get("q", ""), q.get("book") or None)
        m = re.match(r"^/api/kb/chunk/([\w-]+)$", path)
        if m and method == "GET":
            return api_call(textbook.get_chunk, m.group(1))
        if path == "/api/kb/graph" and method == "GET":
            q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).items()}
            return textbook.graph(q.get("book") or None, q.get("limit") or 36)
        if path == "/api/kb/concept" and method == "GET":
            q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).items()}
            return api_call(textbook.concept, q.get("name", ""), q.get("book") or None)
        if path == "/api/kb/stats" and method == "GET":
            return textbook.stats()

        # 公开数据源与数据集
        if path == "/api/datasets/overview" and method == "GET":
            return datasets.overview()
        if path == "/api/datasets" and method == "GET":
            q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).items()}
            return datasets.search(q.get("q", ""), q.get("category") or "all",
                                   q.get("access") or "all", q.get("limit") or 12)
        m = re.match(r"^/api/datasets/([\w-]+)$", path)
        if m and method == "GET":
            return api_call(datasets.detail, m.group(1))

        # 心理
        if path == "/api/psy/boot" and method == "GET":
            return self.psy_boot()
        if path == "/api/psy/chat" and method == "POST":
            return self.psy_chat(p)
        if path == "/api/psy/checkin" and method == "POST":
            uid = p.get("uid") or db.get_setting("psy_uid", "default")
            g = GROWTH.checkin(uid, max(1, min(10, int(p.get("score") or 5))), p.get("note", ""))
            return {"growth": g, "profile": GROWTH.profile(uid)}
        if path == "/api/psy/game" and method == "POST":
            uid = p.get("uid") or db.get_setting("psy_uid", "default")
            g = GROWTH.game(uid, p.get("name", "解压小游戏"))
            return {"growth": g, "profile": GROWTH.profile(uid)}
        if path == "/api/psy/exercise" and method == "POST":
            uid = p.get("uid") or db.get_setting("psy_uid", "default")
            ex = next((x for x in KB.exercises if x["id"] == p.get("ex_id")), None)
            if not ex:
                raise ApiError("练习不存在", 404)
            g = GROWTH.exercise(uid, ex["id"], ex["name"], ex.get("xp", 10))
            return {"growth": g, "profile": GROWTH.profile(uid)}
        if path == "/api/psy/profile" and method == "GET":
            uid = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("uid", ["default"])[0]
            return GROWTH.profile(uid)

        # 飞书
        if path == "/api/feishu/config":
            if method == "GET":
                return feishu.config()
            if method == "POST":
                feishu.save_config(p)
                return {"ok": True, "config": feishu.config()}
        if path == "/api/feishu/test" and method == "POST":
            return {"results": feishu.test(), "status": feishu.status()}
        if path == "/api/feishu/push" and method == "POST":
            if p.get("content"):
                title, content = p.get("title", "研序提醒"), p["content"]
            else:
                title, content = build_digest(p.get("kind", "daily"))
            return {"results": feishu.push(title, content)}
        if path == "/api/feishu/doc" and method == "POST":
            title = p.get("title") or ("研序 · " + today())
            content = p.get("content", "")
            if p.get("kind") == "outline" and p.get("ids"):
                ps = [db.one("SELECT * FROM papers WHERE id=?", (i,)) for i in p["ids"]]
                content = literature.outline([x for x in ps if x])
                title = p.get("title") or "综述拆解提纲"
            return feishu.create_doc(title, content)
        if path == "/api/feishu/task" and method == "POST":
            if p.get("task_id"):
                t = db.one("SELECT * FROM tasks WHERE id=?", (p["task_id"],))
                if not t:
                    raise ApiError("任务不存在", 404)
                res = feishu.create_task(t["title"], t["due"], t["note"])
                db.run("UPDATE tasks SET feishu_task_id=? WHERE id=?", (res.get("task_id", ""), t["id"]))
                return res
            return feishu.create_task(p.get("summary", "研序任务"), p.get("due", ""), p.get("description", ""))
        if path == "/api/feishu/event" and method == "POST":
            return feishu.create_event(p.get("summary", "研序日程"), p.get("start", today()),
                                       p.get("end", today()), p.get("description", ""))
        if path == "/api/feishu/logs" and method == "GET":
            return db.rows("SELECT * FROM feishu_log ORDER BY id DESC LIMIT 40")

        # 设置与备份
        if path == "/api/settings":
            if method == "GET":
                return self.settings()
            if method == "POST":
                for k, v in p.items():
                    if k.startswith("feishu_"):
                        continue
                    db.set_setting(k, v)
                return {"ok": True}
        if path == "/api/export" and method == "GET":
            return self.export_all()
        if path == "/api/import" and method == "POST":
            return self.import_all(p)
        if path == "/api/reset" and method == "POST":
            return self.reset_demo()

        raise ApiError("接口不存在：%s %s" % (method, path), 404)

    # ---------- 业务实现 ----------
    def bootstrap(self):
        return {
            "profile": {
                "name": db.get_setting("profile_name", "研究生"),
                "school": db.get_setting("profile_school", ""),
                "major": db.get_setting("profile_major", ""),
            },
            "counts": {
                "papers": db.one("SELECT COUNT(*) c FROM papers")["c"],
                "reading": db.one("SELECT COUNT(*) c FROM papers WHERE status='reading'")["c"],
                "tasks": db.one("SELECT COUNT(*) c FROM tasks WHERE done=0")["c"],
                "jobs": db.one("SELECT COUNT(*) c FROM jobs")["c"],
            },
            "themes": literature.THEMES,
            "edge_types": literature.EDGE_TYPES,
            "feishu": feishu.status(),
            "today": today(),
        }

    def dashboard(self):
        weekday = dt.date.today().isoweekday()
        courses_today = db.rows("SELECT * FROM courses WHERE weekday=? ORDER BY start_period", (weekday,))
        upcoming = db.rows("SELECT * FROM tasks WHERE done=0 ORDER BY (due IS NULL), due LIMIT 8")
        start = (dt.date.today() - dt.timedelta(days=dt.date.today().weekday())).isoformat()
        week = db.rows("SELECT * FROM tasks WHERE due>=? AND due<=?", (start, (dt.date.today() + dt.timedelta(days=6)).isoformat()))
        done = len([x for x in week if x["done"]])
        papers = {x["status"]: x["c"] for x in db.rows("SELECT status,COUNT(*) c FROM papers GROUP BY status")}
        subs = db.rows("SELECT * FROM submissions ORDER BY updated_at DESC LIMIT 4")
        uid = db.get_setting("psy_uid", "default")
        prof = GROWTH.profile(uid)
        mood_avg = round(sum(m["score"] for m in prof["moods"][:7]) / len(prof["moods"][:7]), 1) if prof["moods"] else None
        next_due = next((t for t in upcoming if t["due"]), None)
        return {
            "date": today(),
            "weekday": weekday,
            "courses_today": courses_today,
            "upcoming": upcoming,
            "week": {"total": len(week), "done": done},
            "papers": papers,
            "submissions": subs,
            "psy": {"level": prof["level"], "streak": prof["streak"], "moods": prof["moods"][:14],
                    "checked_today": prof["checked_today"], "stats": prof["stats"]},
            "mood_avg": mood_avg,
            "next_due": next_due,
            "feishu": feishu.status(),
        }

    def paper_create(self, p):
        if not (p.get("title") or "").strip():
            raise ApiError("标题不能为空")
        pid = new_id("p")
        text = " ".join([p.get("title", ""), p.get("abstract", "")])
        db.run("""INSERT INTO papers (id,title,authors,year,venue,doi,theme,status,abstract,keypoints,notes,created_at)
                  VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
               (pid, p.get("title").strip(), p.get("authors", ""), int(p.get("year") or 0),
                p.get("venue", ""), p.get("doi", ""), p.get("theme") or literature.detect_theme(text),
                p.get("status", "unread"), p.get("abstract", ""), p.get("keypoints", ""),
                p.get("notes", ""), db.now()))
        return paper_get(pid)

    def paper_update(self, pid, p):
        paper_get(pid)
        allowed = ["title", "authors", "year", "venue", "doi", "theme", "status", "abstract", "keypoints", "notes"]
        sets, args = [], []
        for k in allowed:
            if k in p:
                sets.append("%s=?" % k)
                args.append(p[k])
        if sets:
            args.append(pid)
            db.run("UPDATE papers SET " + ", ".join(sets) + " WHERE id=?", args)
        return paper_get(pid)

    def paper_delete(self, pid):
        db.run("DELETE FROM papers WHERE id=?", (pid,))
        db.run("DELETE FROM edges WHERE source=? OR target=?", (pid, pid))
        db.run("DELETE FROM notes WHERE paper_id=?", (pid,))
        return {"ok": True}

    def paper_import(self, p):
        fmt = (p.get("format") or "bibtex").lower()
        text = p.get("text", "")
        if fmt == "ris":
            items = literature.parse_ris(text)
        elif fmt == "doi":
            items = literature.parse_doi_list(text)
        else:
            items = literature.parse_bibtex(text)
        created = []
        for it in items:
            it["theme"] = literature.detect_theme(it.get("title", "") + " " + it.get("abstract", ""))
            if not it.get("keypoints"):
                it["keypoints"] = literature.keypoints(it)
            created.append(self.paper_create(it))
        return {"created": len(created), "papers": created}

    def paper_analyze(self, p):
        ids = p.get("ids") or []
        if ids:
            ps = [db.one("SELECT * FROM papers WHERE id=?", (i,)) for i in ids]
        else:
            ps = db.rows("SELECT * FROM papers")
        out = []
        for paper in ps:
            if not paper:
                continue
            res = literature.analyze(paper)
            db.run("UPDATE papers SET theme=?, keypoints=? WHERE id=?",
                   (res["theme"], res["keypoints"] or paper["keypoints"], paper["id"]))
            out.append({"id": paper["id"], **res})
        return {"updated": len(out), "items": out}

    def update_row(self, table, rid, p):
        allow = {
            "tasks": ["title", "type", "due", "priority", "done", "note"],
            "courses": ["name", "teacher", "weekday", "start_period", "end_period", "weeks", "location", "kind"],
            "grades": ["name", "credit", "score", "included", "term"],
            "jobs": ["company", "title", "jd", "status", "match", "note"],
            "submissions": ["journal", "title", "stage", "submitted_at", "note"],
        }.get(table)
        if not allow:
            raise ApiError("不支持的数据表")
        sets, args = [], []
        for k in allow:
            if k in p:
                v = p[k]
                if k == "done":
                    v = 1 if v else 0
                if k == "included":
                    v = 1 if v else 0
                sets.append("%s=?" % k)
                args.append(v)
        if table == "submissions":
            sets.append("updated_at=?")
            args.append(today())
        if sets:
            args.append(rid)
            db.run("UPDATE %s SET %s WHERE id=?" % (table, ", ".join(sets)), args)
        return db.one("SELECT * FROM %s WHERE id=?" % table, (rid,))

    def psy_boot(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        uid = q.get("uid", [""])[0] or db.get_setting("psy_uid", "")
        if not uid:
            uid = "u_" + db.uid("")[1:]
            db.set_setting("psy_uid", uid)
        prof = GROWTH.profile(uid)
        exercises = [{**{k: x.get(k) for k in ("id", "name", "level_required", "tags", "duration", "steps", "why", "xp")},
                      "locked": prof["level"]["index"] < x["level_required"]} for x in KB.exercises]
        return {"uid": uid, "profile": prof, "exercises": exercises,
                "entries": len(KB.entries), "domains": len(KB.domains)}

    def psy_chat(self, p):
        text = (p.get("text") or "").strip()
        if not text:
            raise ApiError("消息不能为空")
        uid = p.get("uid") or db.get_setting("psy_uid", "")
        if not uid:
            uid = "u_" + db.uid("")[1:]
            db.set_setting("psy_uid", uid)
        before = GROWTH.ensure(uid)
        out = dialog.reply(text, KB, before)
        g = GROWTH.turn(uid, text, out["risk"]["level"])
        ex = []
        if out["risk"]["level"] in ("none", "watch"):
            for x in KB.exercises:
                if x["level_required"] <= g["level"]["index"] and x.get("xp"):
                    ex = [x]
                    break
        return {**out, "growth": g, "exercises": [{"id": x["id"], "name": x["name"],
                                                   "duration": x["duration"], "xp": x["xp"]} for x in ex],
                "uid": uid}

    def settings(self):
        keys = ["profile_name", "profile_school", "profile_major", "resume_text", "psy_uid",
                "pomodoro_minutes", "theme"]
        return {k: db.get_setting(k, "") for k in keys}

    def export_all(self):
        tables = ["papers", "edges", "notes", "journals", "submissions", "tasks", "courses", "grades", "jobs", "interviews"]
        data = {t: db.rows("SELECT * FROM %s" % t) for t in tables}
        data["settings"] = {k: db.get_setting(k, "") for k in
                            ("profile_name", "profile_school", "profile_major", "resume_text")}
        data["exported_at"] = db.now()
        return data

    def import_all(self, p):
        data = p.get("data") or p
        tables = ["papers", "edges", "notes", "journals", "submissions", "tasks", "courses", "grades", "jobs", "interviews"]
        with db.conn() as c:
            for t in tables:
                items = data.get(t)
                if not isinstance(items, list):
                    continue
                c.execute("DELETE FROM %s" % t)
                for row in items:
                    if not isinstance(row, dict) or not row:
                        continue
                    cols = [k for k in row.keys()]
                    c.execute("INSERT OR REPLACE INTO %s (%s) VALUES (%s)" %
                              (t, ",".join(cols), ",".join("?" * len(cols))),
                              [row[k] for k in cols])
            c.commit()
        for k, v in (data.get("settings") or {}).items():
            db.set_setting(k, v)
        return {"ok": True}

    def reset_demo(self):
        with db.conn() as c:
            for t in ["papers", "edges", "notes", "journals", "submissions", "tasks", "courses",
                      "grades", "jobs", "interviews", "feishu_log"]:
                c.execute("DELETE FROM %s" % t)
            c.commit()
            db.seed(c)
        return {"ok": True}


def score_to_gpa(score):
    if score >= 90:
        return 4.0
    if score >= 85:
        return 3.7
    if score >= 82:
        return 3.3
    if score >= 78:
        return 3.0
    if score >= 75:
        return 2.7
    if score >= 72:
        return 2.3
    if score >= 68:
        return 2.0
    if score >= 64:
        return 1.5
    if score >= 60:
        return 1.0
    return 0.0


def main():
    db.init()
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8777"))
    srv = ThreadingHTTPServer((host, port), Handler)
    print("=" * 56)
    print("  研序 · 研究生工作台")
    print("  http://%s:%s" % (host, port))
    print("  按 Ctrl+C 停止")
    print("=" * 56)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")


if __name__ == "__main__":
    main()
