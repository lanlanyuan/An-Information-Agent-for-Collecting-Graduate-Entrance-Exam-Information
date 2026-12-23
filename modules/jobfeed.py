# -*- coding: utf-8 -*-
"""公开岗位数据源：拉取、缓存、检索与简历匹配。

数据源均为公开、无需密钥、可回源的接口：
- 2027 届校招岗位库（HU-eun/campus-recruitment）
- Greenhouse 企业官方职位板
- Jobicy / RemoteOK / Himalayas 公开远程职位
"""
import base64
import concurrent.futures
import hashlib
import html
import json
import os
import re
import subprocess
import threading
import time
import urllib.request

from modules import career, resume as resume_mod

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FEED_PATH = os.path.join(BASE, "data", "job_feed.json")
UA = "GradDeskJobs/1.0 (+public graduate job search; local user)"

BOARDS = ["stripe", "databricks", "anthropic", "cloudflare", "figma", "scaleai",
          "airtable", "discord", "reddit", "gitlab", "cockroachlabs", "duolingo",
          "pinterest", "shein"]
JOBICY = [
    "https://jobicy.com/api/v2/remote-jobs?count=50&industry=engineering",
    "https://jobicy.com/api/v2/remote-jobs?count=50&industry=data-science",
    "https://jobicy.com/api/v2/remote-jobs?count=50&industry=design-multimedia",
    "https://jobicy.com/api/v2/remote-jobs?count=50&industry=marketing",
    "https://jobicy.com/api/v2/remote-jobs?count=50",
]
CAMPUS_RAW = "https://raw.githubusercontent.com/HU-eun/campus-recruitment/main/data/jobs.json"
CAMPUS_API = "https://api.github.com/repos/HU-eun/campus-recruitment/contents/data/jobs.json"
CAMPUS_BLOB = "https://api.github.com/repos/HU-eun/campus-recruitment/git/blobs/"

CITIES = ["北京", "上海", "深圳", "杭州", "广州", "成都", "南京", "武汉", "西安",
          "苏州", "合肥", "长沙", "天津", "重庆", "厦门", "青岛", "济南", "郑州",
          "大连", "宁波", "无锡", "福州", "东莞", "佛山", "珠海", "香港", "全国"]

CATEGORY_WORDS = [
    ("算法/AI", ["算法", "机器学习", "深度学习", "人工智能", "大模型", "llm", "nlp", "计算机视觉", "ai "]),
    ("数据", ["数据分析", "数据科学", "数据开发", "数据仓库", "bi", "数据挖掘", "统计"]),
    ("软件研发", ["后端", "前端", "全栈", "java", "python", "golang", "c++", "软件开发", "开发工程师", "测试", "运维", "客户端"]),
    ("产品/项目", ["产品经理", "产品运营", "项目管理", "项目经理", "product manager"]),
    ("设计/创意", ["设计师", "交互设计", "视觉设计", "ui", "ux", "动画", "美术"]),
    ("市场/运营", ["市场", "运营", "增长", "品牌", "新媒体", "市场营销", "marketing"]),
    ("销售/客服", ["销售", "客户成功", "商务", "客服", "sales"]),
    ("财务/金融", ["财务", "会计", "审计", "金融", "投资", "风控", "量化"]),
    ("硬件/制造", ["硬件", "嵌入式", "电子工程", "机械", "制造", "芯片", "半导体"]),
    ("人力/行政", ["人力资源", "招聘", "hr", "行政", "人事"]),
    ("科研/教育", ["科研", "研究员", "教师", "教育", "博士后", "实验室"]),
    ("土木/建筑", ["土木", "建筑", "结构工程", "造价", "施工"]),
    ("医药/生物", ["医药", "生物", "临床", "药学", "医学"]),
    ("管培生", ["管培", "管理培训生", "management trainee"]),
]
DEGREE_RANK = {"大专": 1, "本科": 2, "硕士": 3, "博士": 4}

_lock = threading.Lock()
_syncing = False
_jobs = None
_meta = {}
_facets = None


# ---------------- 缓存 ----------------
def load():
    global _jobs, _meta
    if _jobs is None:
        try:
            with open(FEED_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            _jobs = data.get("jobs") or []
            _meta = {"fetchedAt": data.get("fetchedAt", ""), "report": data.get("report") or []}
        except Exception:
            _jobs = []
            _meta = {"fetchedAt": "", "report": []}
    return _jobs


def _save(jobs, report):
    global _jobs, _meta, _facets
    payload = {"jobs": jobs, "report": report, "fetchedAt": time.strftime("%Y-%m-%dT%H:%M:%S")}
    tmp = FEED_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, FEED_PATH)
    _jobs = jobs
    _meta = {"fetchedAt": payload["fetchedAt"], "report": report}
    _facets = None


def status():
    load()
    return {"total": len(_jobs), "fetchedAt": _meta.get("fetchedAt", ""),
            "syncing": _syncing, "report": _meta.get("report", []),
            "sources": facets()["bySource"]}


def facets():
    global _facets
    load()
    if _facets is not None:
        return _facets
    src, cat, city, typ = {}, {}, {}, {}
    for j in _jobs:
        sid = j.get("sourceId") or "other"
        node = src.setdefault(sid, {"count": 0, "label": j.get("sourceName") or sid})
        node["count"] += 1
        c = j.get("category") or "其他"
        cat[c] = cat.get(c, 0) + 1
        t = "校招" if j.get("type") == "campus" else "社招/实习"
        typ[t] = typ.get(t, 0) + 1
        for c in (j.get("cities") or []):
            city[c] = city.get(c, 0) + 1
    top = lambda d, n=30: [{"name": k, "count": v} for k, v in sorted(d.items(), key=lambda x: -x[1])[:n]]
    sources = [{"name": k, "label": v["label"], "count": v["count"]}
               for k, v in sorted(src.items(), key=lambda x: -x[1]["count"])[:10]]
    _facets = {"bySource": sources, "byCategory": top(cat, 30),
               "byCity": top(city, 30), "byType": top(typ, 5)}
    return _facets


# ---------------- 工具 ----------------
def _uniq(xs):
    out = []
    for x in xs:
        if x and x not in out:
            out.append(x)
    return out


def _trunc(s, n):
    s = str(s or "").strip()
    return s if len(s) <= n else s[:n - 1] + "…"


def _as_list(v):
    if isinstance(v, list):
        return [str(x).strip() for x in v if str(x).strip()]
    return [str(v).strip()] if str(v or "").strip() else []


def _html_text(s):
    s = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>", " ", s or "", flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def _hash(s):
    return hashlib.sha1(s.encode("utf-8", "ignore")).hexdigest()[:16]


def _skills(text):
    low = (text or "").lower()
    found = []
    for name, aliases in career.SKILLS.items():
        if any(a.lower() in low for a in aliases):
            found.append(name)
    return found


def _category(text):
    low = (text or "").lower()
    for name, words in CATEGORY_WORDS:
        if any(w.lower() in low for w in words):
            return name
    return "其他"


def _cities(text):
    t = text or ""
    return [c for c in CITIES if c in t]


def _degree(text):
    for d in ("博士", "硕士", "本科", "大专"):
        if d in (text or ""):
            return d
    return ""


def _is_new_grad(text):
    return bool(re.search(r"应届|校招|校园招聘|毕业生|实习|管培|new grad|graduate|intern", text or "", re.I))


def _is_senior(text):
    return bool(re.search(r"高级|资深|senior|staff|principal|lead|manager|总监|专家", text or "", re.I))


def _display_title(title):
    t = str(title or "").strip()
    if len(t) <= 28:
        return t
    parts = [p.strip() for p in re.split(r"[、，,；;｜|]", t) if p.strip()]
    head = parts[0] if parts and len(parts[0]) <= 24 else t[:22]
    return (head + " 等 %d 个方向" % len(parts)) if len(parts) > 1 else head + "…"


def _salary(min_v, max_v, cur="", period=""):
    try:
        mn = int(float(min_v or 0))
        mx = int(float(max_v or 0))
    except Exception:
        mn = mx = 0
    if mn > 1000000:
        mn //= 1000
    if mx > 1000000:
        mx //= 1000
    if not mn and not mx:
        return ""
    symbol = {"USD": "$", "CNY": "¥", "EUR": "€", "GBP": "£", "INR": "₹"}.get(cur, (cur + " ") if cur else "")
    fmt = lambda v: ("%dk" % round(v / 1000)) if v >= 1000 else str(v)
    rng = ("%s–%s" % (fmt(mn), fmt(mx))) if mn and mx else fmt(mx or mn)
    return symbol + rng + ((" / " + period) if period else "")


def _published_ts(s):
    s = str(s or "").strip().replace("/", "-")
    if not s:
        return 0
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        try:
            import datetime as dt
            return dt.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3))).timestamp()
        except Exception:
            return 0
    return 0


def _make_job(p):
    text = "%s %s %s %s" % (p.get("title") or "", " ".join(p.get("tags") or []),
                            p.get("location") or "", _trunc(p.get("description") or "", 400))
    title = _trunc(p.get("title") or "未命名岗位", 120)
    cities = _uniq((p.get("cities") or []) + _cities((p.get("location") or "") + " " + title))
    desc = _trunc(p.get("description") or "", 700)
    return {
        "id": p.get("id") or _hash("%s|%s" % (p.get("sourceId"), p.get("externalId") or p.get("url"))),
        "type": p.get("type") or "job",
        "title": title,
        "displayTitle": _display_title(title),
        "company": _trunc(p.get("company") or "未标注公司", 80),
        "location": _trunc(p.get("location") or "地点未标注", 100),
        "city": p.get("city") or (cities[0] if cities else ""),
        "cities": cities[:8],
        "salaryText": p.get("salaryText") or _salary(p.get("salaryMin"), p.get("salaryMax"),
                                                      p.get("salaryCurrency"), p.get("salaryPeriod")),
        "deadline": str(p.get("deadline") or "")[:40],
        "level": p.get("level") or ("中高级" if _is_senior(title) else ("应届/初级友好" if _is_new_grad(text) else "不限")),
        "category": p.get("category") or _category(text),
        "tags": _uniq([str(x) for x in (p.get("tags") or [])])[:12],
        "skills": _uniq(p.get("skills") or _skills(text))[:18],
        "description": desc,
        "url": p.get("url") or "",
        "originUrl": p.get("originUrl") or p.get("url") or "",
        "sourceId": p.get("sourceId") or "other",
        "sourceName": p.get("sourceName") or "公开岗位",
        "sourceUrl": p.get("sourceUrl") or "",
        "credit": p.get("credit") or "",
        "publishedAt": str(p.get("publishedAt") or "")[:32],
        "fetchedAt": p.get("fetchedAt") or time.strftime("%Y-%m-%dT%H:%M:%S"),
        "isRemote": bool(p.get("isRemote") or re.search(r"remote|anywhere|worldwide|distributed", p.get("location") or "", re.I)),
        "isNewGrad": bool(p.get("isNewGrad") if p.get("isNewGrad") is not None else _is_new_grad(text)),
        "isChina": bool(p.get("isChina") if p.get("isChina") is not None else re.search(r"中国|全国|北京|上海|深圳|广州|杭州|成都|武汉|西安|南京|苏州", (p.get("location") or "") + title)),
    }


# ---------------- 抓取 ----------------
def _get(url, timeout=20):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept": "application/json",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8", "Accept-Encoding": "identity"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", "ignore"))
    except Exception as e:
        try:
            p = subprocess.run(["curl", "-sSL", "--compressed", "--max-time", str(timeout), url],
                               capture_output=True, timeout=timeout + 5)
            if p.returncode == 0 and p.stdout:
                return json.loads(p.stdout.decode("utf-8", "ignore"))
        except Exception:
            pass
        raise e


def _campus(max_items=12000):
    data = None
    try:
        data = _get(CAMPUS_RAW, 60)
    except Exception:
        pass
    if not isinstance(data, list):
        meta = _get(CAMPUS_API, 30)
        content = meta.get("content")
        if not content:
            blob = _get(CAMPUS_BLOB + meta.get("sha", ""), 90)
            content = blob.get("content")
        if not content:
            raise RuntimeError("GitHub 未返回校招数据")
        data = json.loads(base64.b64decode(content).decode("utf-8"))
    if not isinstance(data, list):
        raise RuntimeError("校招数据格式不是数组")
    jobs = []
    for i, x in enumerate(data):
        if len(jobs) >= max_items:
            break
        company = str(x.get("公司名称") or "").strip()
        if not company or re.search(r"筛选前必看|填写说明|必读|示例", company):
            continue
        roles = re.sub(r"\s+", " ", str(x.get("招聘岗位") or "")).strip()
        places = _uniq(_as_list(x.get("工作地点")) + _as_list(x.get("工作地点文本")))
        industry = "/".join(_as_list(x.get("行业大类")))
        nature = "/".join(_as_list(x.get("企业性质")))
        audience = "/".join(_as_list(x.get("招聘对象")))
        batch = "/".join(_as_list(x.get("批次")))
        written = "/".join(_as_list(x.get("是否需要笔试")))
        notice = str(x.get("官方公告") or "").strip()
        apply = str(x.get("投递方式") or "").strip()
        url = apply if re.match(r"^https?:", apply, re.I) else (notice if re.match(r"^https?:", notice, re.I) else "")
        origin = notice if re.match(r"^https?:", notice, re.I) else url
        deadline = str(x.get("截止时间") or "").strip()
        note = str(x.get("备注/提示") or "").strip()
        desc = "\n".join([p for p in [
            ("招聘岗位：" + roles) if roles else "",
            "工作地：%s｜招聘对象：%s｜批次：%s" % ("、".join(places) or "未标注", audience or "应届毕业生", batch or "未标注"),
            "企业性质：%s｜行业：%s｜笔试：%s" % (nature or "未标注", industry or "未标注", written or "未标注"),
            ("投递截止：" + deadline) if deadline else "",
            ("备注：" + note) if note and note != company else "",
            "" if url else "该条未提供在线投递链接，请到来源仓库或企业官网核对。",
        ] if p])
        title = _trunc(roles, 52) if roles else "%s %s招聘" % (company, audience or batch or "校园")
        cities = ["全国" if re.search(r"全国多地|全国", p) else p for p in places]
        text = "%s %s %s" % (roles, industry, note)
        jobs.append(_make_job({
            "sourceId": "campus2027", "sourceName": "2027 届校招岗位库（每日更新）",
            "sourceUrl": "https://github.com/HU-eun/campus-recruitment",
            "credit": "https://github.com/HU-eun/campus-recruitment",
            "type": "campus", "externalId": "%s|%d" % (company, i), "title": title,
            "company": company, "location": " / ".join(places) or (cities[0] if cities else "未标注"),
            "city": cities[0] if cities else "", "cities": cities,
            "category": _category(text), "description": desc,
            "tags": [nature, industry, batch, audience, written, "2027校招", "国内岗位"],
            "level": "实习" if re.search("实习", batch + roles) else "应届/校招",
            "deadline": deadline, "url": url, "originUrl": origin,
            "publishedAt": str(x.get("更新时间") or "").replace(".", "/"),
            "isNewGrad": True, "isChina": True,
            "isRemote": bool(re.search(r"海外|remote|远程", "".join(places), re.I)),
            "skills": _skills(text),
        }))
    return jobs


def _greenhouse(per_board=60):
    jobs = []
    for board in BOARDS:
        try:
            data = _get("https://boards-api.greenhouse.io/v1/boards/%s/jobs" % board, 20)
        except Exception:
            continue
        rows = data.get("jobs") if isinstance(data, dict) else []
        rows = sorted(rows or [], key=lambda j: str(j.get("first_published") or j.get("updated_at") or ""), reverse=True)
        for j in rows[:per_board]:
            jobs.append(_make_job({
                "sourceId": "greenhouse", "sourceName": "Greenhouse · 企业官方职位板",
                "sourceUrl": "https://boards-api.greenhouse.io/",
                "credit": "https://boards-api.greenhouse.io/",
                "externalId": "%s:%s" % (board, j.get("id")), "title": j.get("title"),
                "company": j.get("company_name") or board,
                "location": ((j.get("location") or {}).get("name") or ""),
                "url": j.get("absolute_url"),
                "tags": ["Greenhouse", "企业官网", board],
                "level": "实习/应届" if re.search(r"intern|new grad|graduate|entry|junior|university", j.get("title") or "", re.I) else "",
                "publishedAt": j.get("first_published") or j.get("updated_at"),
            }))
    return jobs


def _jobicy():
    jobs = []
    for url in JOBICY:
        try:
            data = _get(url, 20)
        except Exception:
            continue
        for j in (data.get("jobs") or []):
            jobs.append(_make_job({
                "sourceId": "jobicy", "sourceName": "Jobicy · 远程职位 API",
                "sourceUrl": "https://jobicy.com/", "credit": "https://jobicy.com/",
                "externalId": j.get("id"), "title": j.get("jobTitle"), "company": j.get("companyName"),
                "location": j.get("jobGeo") or "Remote", "url": j.get("url"),
                "description": _html_text(j.get("jobDescription") or j.get("jobExcerpt") or "")[:1600],
                "tags": _as_list(j.get("jobIndustry")) + _as_list(j.get("jobType")),
                "level": j.get("jobLevel") or "",
                "salaryMin": j.get("salaryMin") or j.get("annualSalaryMin"),
                "salaryMax": j.get("salaryMax") or j.get("annualSalaryMax"),
                "salaryCurrency": j.get("salaryCurrency") or "USD",
                "salaryPeriod": "年" if re.search(r"year|annual", str(j.get("salaryPeriod") or ""), re.I) else (j.get("salaryPeriod") or ""),
                "publishedAt": j.get("pubDate"), "isRemote": True,
            }))
    return jobs


def _remoteok():
    data = _get("https://remoteok.com/api", 25)
    rows = [x for x in (data or []) if isinstance(x, dict) and x.get("position")]
    return [_make_job({
        "sourceId": "remoteok", "sourceName": "RemoteOK · 公开职位 feed",
        "sourceUrl": "https://remoteok.com/", "credit": "https://remoteok.com/",
        "externalId": x.get("id"), "title": x.get("position"), "company": x.get("company"),
        "location": x.get("location") or "Remote", "url": x.get("url") or x.get("apply_url"),
        "description": _html_text(x.get("description") or "")[:1600],
        "tags": _as_list(x.get("tags")), "salaryMin": x.get("salary_min"),
        "salaryMax": x.get("salary_max"), "salaryCurrency": "USD", "salaryPeriod": "年",
        "publishedAt": x.get("date") or x.get("epoch"), "isRemote": True,
    }) for x in rows[:100]]


def _himalayas(pages=4):
    jobs, cursor = [], None
    for _ in range(pages):
        url = "https://himalayas.app/jobs/api?limit=20" + (("&cursor=" + cursor) if cursor else "")
        try:
            data = _get(url, 20)
        except Exception:
            break
        for j in (data.get("jobs") or []):
            jobs.append(_make_job({
                "sourceId": "himalayas", "sourceName": "Himalayas · 公开职位 API",
                "sourceUrl": "https://himalayas.app/jobs", "credit": "https://himalayas.app/jobs",
                "externalId": j.get("guid") or j.get("applicationLink"), "title": j.get("title"),
                "company": j.get("companyName"),
                "location": " / ".join(j.get("locationRestrictions") or []) or "Remote",
                "url": j.get("applicationLink"),
                "description": _html_text(j.get("description") or j.get("excerpt") or "")[:1600],
                "tags": _as_list(j.get("categories")) + _as_list(j.get("seniority")),
                "level": (j.get("seniority") or [""])[0] if isinstance(j.get("seniority"), list) else "",
                "salaryMin": j.get("minSalary"), "salaryMax": j.get("maxSalary"),
                "salaryCurrency": j.get("currency") or "",
                "salaryPeriod": "年" if j.get("salaryPeriod") == "annual" else (j.get("salaryPeriod") or ""),
                "publishedAt": j.get("pubDate"),
                "isRemote": not bool(j.get("locationRestrictions")),
            }))
        cursor = data.get("nextCursor")
        if not cursor:
            break
    return jobs


def start_sync():
    global _syncing
    with _lock:
        if _syncing:
            return False
        _syncing = True
    threading.Thread(target=_sync_worker, daemon=True).start()
    return True


def _sync_worker():
    global _syncing
    try:
        old = list(load())
        results, report = {}, []
        tasks = [("campus2027", "2027 届校招岗位库", _campus),
                 ("greenhouse", "Greenhouse 企业职位板", _greenhouse),
                 ("jobicy", "Jobicy 远程职位", _jobicy),
                 ("remoteok", "RemoteOK 公开职位", _remoteok),
                 ("himalayas", "Himalayas 公开职位", _himalayas)]

        def run_one(task):
            sid, name, fn = task
            t0 = time.time()
            try:
                jobs = fn()
                return sid, jobs, {"id": sid, "name": name, "ok": True, "count": len(jobs),
                                   "elapsed": round(time.time() - t0, 1)}
            except Exception as e:
                return sid, [], {"id": sid, "name": name, "ok": False, "count": 0,
                                 "error": str(e)[:160], "elapsed": round(time.time() - t0, 1)}

        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
            for sid, jobs, rep in ex.map(run_one, tasks):
                results[sid] = jobs
                report.append(rep)
        merged = []
        for sid in ("campus2027", "greenhouse", "jobicy", "remoteok", "himalayas"):
            if results.get(sid):
                merged.extend(results[sid])
            else:
                merged.extend([j for j in old if j.get("sourceId") == sid])
        if not any(results.get(sid) for sid in results):
            return
        seen, jobs = set(), []
        for j in merged:
            key = (j.get("company"), j.get("title"), j.get("publishedAt")) if j.get("type") == "campus" else (j.get("url") or (j.get("title"), j.get("company")))
            k = str(key).lower()
            if k in seen:
                continue
            seen.add(k)
            jobs.append(j)
        _save(jobs, report)
    finally:
        _syncing = False


# ---------------- 画像与匹配 ----------------
def _keywords(text):
    stop = set("the and for with you our are will have this that from your job work team years experience 公司 工作 岗位 负责 参与 以及 相关 能力 熟练 掌握 具备 我们 职位 要求 描述 本科 学历 项目 经历".split())
    t = (text or "").lower()
    words = re.findall(r"[a-z][a-z0-9+#.]{2,}", t) + re.findall(r"[\u4e00-\u9fa5]{2,6}", t)
    freq = {}
    for w in words:
        if w in stop:
            continue
        freq[w] = freq.get(w, 0) + 1
    return [w for w, _ in sorted(freq.items(), key=lambda x: -x[1])[:24]]


def build_profile(text):
    p = resume_mod.parse_profile(text or "")
    role = (p.get("target") or "") + " " + (text or "")[:1200]
    p["categories"] = _uniq([_category(role)] + [_category((text or "")[:2000])])
    p["cities"] = [p["city"]] if p.get("city") else _cities(text or "")[:3]
    p["keywords"] = _keywords(text)
    p["expectedRoles"] = [p["target"]] if p.get("target") else []
    p["yearsExp"] = int(re.search(r"(\d{1,2})\s*年.*?经验", text or "").group(1)) if re.search(r"(\d{1,2})\s*年.*?经验", text or "") else 0
    return p


def score_job(job, profile):
    score, reasons, gaps, matched = 0, [], [], []
    has_profile = bool(profile and (profile.get("skills") or profile.get("categories") or profile.get("cities")
                                    or profile.get("degree") or profile.get("target")))
    if has_profile:
        ps = {str(x).lower() for x in profile.get("skills") or []}
        js = job.get("skills") or []
        ov = [x for x in js if str(x).lower() in ps]
        if ov:
            add = min(40, 12 + len(ov) * 8)
            score += add
            matched.extend(ov)
            reasons.append("技能命中（+%d）：%s" % (add, "、".join(ov[:4])))
        miss = [x for x in js if str(x).lower() not in ps][:4]
        gaps.extend(miss)

        cats = profile.get("categories") or []
        if any(c and c != "其他" and (c == job.get("category") or c in (job.get("category") or "")) for c in cats):
            score += 20
            reasons.append("职类对口（+20）：" + (job.get("category") or ""))

        pc = profile.get("cities") or []
        jc = job.get("cities") or []
        hit = next((c for c in pc if c in jc), "")
        if hit:
            score += 12
            reasons.append("意向城市（+12）：" + hit)
        elif job.get("isRemote"):
            score += 7
            reasons.append("远程可投（+7）")
        elif job.get("city") == "全国" or "全国" in (job.get("location") or ""):
            score += 8
            reasons.append("全国可投（+8）")

        if job.get("type") == "campus":
            score += 14
            reasons.append("国内校招入口（+14）")
        elif job.get("isNewGrad"):
            score += 10
            reasons.append("应届/实习友好（+10）")
        if job.get("level") == "中高级" and (profile.get("yearsExp") or 0) < 3:
            score -= 14
            reasons.append("疑似中高级职位（−14）")

        needed = _degree(job.get("description") or "")
        if profile.get("degree") and needed:
            if DEGREE_RANK.get(profile["degree"], 0) >= DEGREE_RANK.get(needed, 0):
                score += 6
                reasons.append("学历达标（+6）：要求" + needed)
            else:
                score -= 8
                reasons.append("学历可能不达标（−8）：要求" + needed)

        jt = (job.get("title") or "") + " " + (job.get("description") or "") + " " + " ".join(job.get("tags") or [])
        hits = sum(1 for k in (profile.get("keywords") or []) if len(k) >= 3 and k in jt.lower())
        if hits:
            add = min(10, hits * 2)
            score += add
            reasons.append("简历关键词命中 %d 个（+%d）" % (hits, add))
        if profile.get("target"):
            frag = profile["target"][:4]
            if frag and frag in (job.get("title") or "") + (job.get("category") or ""):
                score += 8
                reasons.append("符合期望岗位方向（+8）")
    else:
        score = 30
        reasons.append("未上传简历，按应届友好度与发布时间排序")

    ts = _published_ts(job.get("publishedAt"))
    if ts:
        days = (time.time() - ts) / 86400
        if 0 <= days <= 30:
            score += 6
            reasons.append("近 30 天发布（+6）")
        elif days <= 120:
            score += 3
    if job.get("salaryText"):
        score += 2
    return {"score": max(0, min(99, round(score))), "reasons": reasons[:5],
            "gaps": _uniq(gaps)[:4], "matched": _uniq(matched)[:8]}


def _term_matcher(term):
    t = term.lower().strip()
    if re.fullmatch(r"[a-z0-9+#.]{1,4}", t):
        return lambda x: re.search(r"(?<![a-z0-9+#])" + re.escape(t) + r"(?![a-z0-9+#])", x, re.I) is not None
    return lambda x: t in x


SYNONYMS = {"ai": ["人工智能", "算法"], "ml": ["机器学习"], "llm": ["大模型"], "nlp": ["自然语言处理"],
            "cv": ["计算机视觉"], "data": ["数据"], "product": ["产品"], "design": ["设计"],
            "运营": ["运营"], "产品": ["产品"], "算法": ["算法", "机器学习", "ai"]}


def query(q="", sources=None, categories=None, cities=None, types=None, newgrad=False,
          salary=False, china=False, profile=None, limit=20, offset=0, sort="score"):
    jobs = load()
    raw = str(q or "").strip().lower()
    terms = [raw] if raw else []
    for s in SYNONYMS.get(raw, []):
        if s not in terms:
            terms.append(s)
    matchers = [(t == raw, _term_matcher(t)) for t in terms if t]
    has_profile = bool(profile and (profile.get("skills") or profile.get("target") or profile.get("degree")))
    rel_map = {}
    out = []
    for j in jobs:
        if sources and j.get("sourceId") not in sources:
            continue
        if categories and j.get("category") not in categories:
            continue
        if types and j.get("type") not in types:
            continue
        if cities and not any(c in (j.get("cities") or []) for c in cities) and not j.get("isRemote"):
            continue
        if newgrad and not (j.get("isNewGrad") or j.get("type") == "campus"):
            continue
        if salary and not j.get("salaryText"):
            continue
        if china and not (j.get("isChina") or j.get("type") == "campus"):
            continue
        if matchers:
            title = (j.get("title") or "").lower()
            company = (j.get("company") or "").lower()
            meta = (" ".join(j.get("tags") or []) + " " + " ".join(j.get("skills") or []) + " " + (j.get("category") or "") + " " + (j.get("location") or "")).lower()
            desc = (j.get("description") or "").lower()
            rel, hit = 0, False
            for primary, m in matchers:
                n = 0
                if m(title):
                    n += 12
                if m(meta):
                    n += 8
                if m(company):
                    n += 6
                if m(desc):
                    n += 2
                if n:
                    hit = True
                    rel += n * (1 if primary else 0.4)
            if not hit:
                continue
            rel_map[j["id"]] = rel
        out.append(j)

    scored = []
    for j in out:
        extra = score_job(j, profile)
        scored.append((extra["score"], rel_map.get(j["id"], 0), _published_ts(j.get("publishedAt")), j, extra))
    if sort == "date":
        scored.sort(key=lambda x: -x[2])
    elif sort == "salary":
        scored.sort(key=lambda x: -(int(x[3].get("salaryMax") or 0) if str(x[3].get("salaryMax") or "0").isdigit() else 0))
    elif raw and not has_profile:
        scored.sort(key=lambda x: (-x[1], -x[0], -x[2]))
    else:
        scored.sort(key=lambda x: (-x[0], -x[1], -x[2]))
    total = len(scored)
    items = []
    for score, rel, _, j, extra in scored[offset:offset + limit]:
        item = dict(j)
        item.update(extra)
        if raw:
            item["relevance"] = round(rel, 1)
        items.append(item)
    return {"total": total, "items": items, "offset": offset,
            "facets": facets(), "status": status()}
