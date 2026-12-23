# -*- coding: utf-8 -*-
"""通用科研工作流：任务路由 → 阶段模板 → 检查清单 → 产出与状态。

参考了多智能体实验平台“任务路由 + 专业 Agent + 知识回流”的组织方式，
但这里做成面向任何专业的科研流程模板，所有模板条目都附可核验的公开来源。
"""
import datetime as dt
import json
import os
import re
import sqlite3
import uuid

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "data", "lab.db")

NOTICE = (
    "工作流模板整理自公开的科研规范与方法学资源（PRISMA、EQUATOR、Cochrane、OSF 等），"
    "条目本身不是结论，只是行动清单；不同学科、不同期刊的要求差异很大，"
    "执行前请打开来源链接核对最新版本，并请导师或同行复核。"
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS wf_projects (
  id TEXT PRIMARY KEY,
  template TEXT,
  title TEXT NOT NULL,
  question TEXT DEFAULT '',
  stage TEXT DEFAULT '',
  state TEXT DEFAULT '{}',
  created_at TEXT,
  updated_at TEXT
);
"""

def _conn():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    c = sqlite3.connect(DB, timeout=10)
    c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)
    return c


def _now():
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M")


SRC = {
    "prisma": {"title": "PRISMA 2020 声明（系统综述报告规范）", "url": "https://www.prisma-statement.org/"},
    "equator": {"title": "EQUATOR Network（各类研究设计报告规范）", "url": "https://www.equator-network.org/"},
    "cochrane": {"title": "Cochrane Handbook（系统综述方法）", "url": "https://training.cochrane.org/handbook"},
    "osf": {"title": "OSF 预注册平台", "url": "https://osf.io/prereg/"},
    "consort": {"title": "CONSORT 2025（随机试验报告规范）", "url": "https://www.consort-statement.org/"},
    "strobe": {"title": "STROBE（观察性研究报告规范）", "url": "https://www.strobe-statement.org/"},
    "arxiv": {"title": "arXiv 预印本库", "url": "https://arxiv.org/"},
    "stats": {"title": "国家统计局·国家数据（口径与指标解释）", "url": "https://data.stats.gov.cn/"},
    "fair": {"title": "FAIR 数据原则", "url": "https://www.go-fair.org/fair-principles/"},
    "nature": {"title": "Nature 作者投稿指南", "url": "https://www.nature.com/nature/for-authors"},
    "zenodo": {"title": "Zenodo（数据与代码存档、DOI）", "url": "https://zenodo.org/"},
    "grade": {"title": "GRADE 证据分级", "url": "https://www.gradeworkinggroup.org/"},
}

TEMPLATES = [
    {
        "id": "topic",
        "name": "选题与可行性",
        "goal": "把“我想做点什么”收敛成一个能在一学期内验证的研究问题。",
        "span": "1–3 周",
        "keywords": ["选题", "方向", "创新", "可行性", "开题", "空白", "gap", "idea", "题目"],
        "stages": [
            {
                "id": "t1", "name": "领域扫描", "detail": "用 3 个检索式（宽 / 中 / 窄）各扫 30 篇题录，只记标题、年份、方法、结论一句。",
                "deliverable": "领域扫描表（≥30 条题录）",
                "checks": ["是否包含近 2 年工作", "是否记录了检索式与数据库", "是否区分了综述与实证"],
                "sources": [SRC["arxiv"]],
            },
            {
                "id": "t2", "name": "缺口定位", "detail": "把“已解决 / 有争议 / 没人做”三列写出来，缺口只能来自第三列或第二列的分歧点。",
                "deliverable": "缺口分析一页纸",
                "checks": ["每条缺口都标注了对应文献", "缺口是否可用现有数据回答", "是否只是换数据集重复已有结论"],
                "sources": [SRC["cochrane"]],
            },
            {
                "id": "t3", "name": "问题与假设", "detail": "写成一句可证伪的陈述：在 X 条件下，Y 相对 Z 会如何变化。",
                "deliverable": "研究问题 + 主假设 + 备择解释",
                "checks": ["变量是否可测量", "是否有明确的反例条件", "假设与研究设计是否匹配"],
                "sources": [SRC["equator"]],
            },
            {
                "id": "t4", "name": "可行性核算", "detail": "按数据、算力、时间、伦理四条线各写一句“能做 / 不能做 / 需要谁批准”。",
                "deliverable": "可行性清单 + 风险与备选方案",
                "checks": ["数据是否已确认可获取（不是“应该有”）", "是否预留了失败后的退路", "时间估算是否含写作与返修"],
                "sources": [SRC["osf"]],
            },
        ],
    },
    {
        "id": "review",
        "name": "文献综述",
        "goal": "产出可复核的检索策略与证据矩阵，而不是一堆摘抄。",
        "span": "2–6 周",
        "keywords": ["综述", "文献", "检索", "related work", "读了什么", "归纳", "系统综述", "meta"],
        "stages": [
            {
                "id": "r1", "name": "检索策略", "detail": "写清数据库、检索式、时间范围、语种、纳排标准，并记录每次检索的日期与命中数。",
                "deliverable": "检索策略表（可复制给他人复现）",
                "checks": ["同义词与同义表达是否覆盖", "是否记录了检索日期", "是否说明为何选这些库"],
                "sources": [SRC["prisma"]],
            },
            {
                "id": "r2", "name": "筛选与去重", "detail": "先题摘筛选再全文筛选，记录排除原因与数量，画出流程图。",
                "deliverable": "PRISMA 流程图 + 排除原因统计",
                "checks": ["两人独立筛选或说明单人限制", "排除原因是否可归类", "数量是否对得上"],
                "sources": [SRC["prisma"]],
            },
            {
                "id": "r3", "name": "质量评价", "detail": "按研究类型选评价工具（RCT、观察性、定性），逐篇打分并记录判断依据。",
                "deliverable": "偏倚风险表",
                "checks": ["工具与研究设计是否匹配", "是否记录了评分理由", "是否两人复核"],
                "sources": [SRC["strobe"], SRC["consort"]],
            },
            {
                "id": "r4", "name": "证据矩阵", "detail": "每行一篇文献：样本、方法、关键结果、局限、与本研究的 relation。",
                "deliverable": "证据矩阵表 + 一段综合叙述",
                "checks": ["结论是否都指向具体文献", "是否区分了相关与因果", "是否写了自己的判断而不是罗列"],
                "sources": [SRC["grade"]],
            },
        ],
    },
    {
        "id": "design",
        "name": "研究设计",
        "goal": "在动手之前把变量、样本、流程和伦理固定下来，减少事后改动。",
        "span": "1–3 周",
        "keywords": ["实验设计", "假设", "变量", "样本量", "问卷", "访谈", "伦理", "预注册", "方法", "被试"],
        "stages": [
            {
                "id": "d1", "name": "变量与操作化", "detail": "自变量、因变量、控制变量各写定义 + 测量方式 + 单位，避免“感觉上”。",
                "deliverable": "变量定义表",
                "checks": ["每个变量都有测量工具", "是否存在混淆变量未控制", "指标口径与数据源是否一致"],
                "sources": [SRC["stats"]],
            },
            {
                "id": "d2", "name": "样本与功效", "detail": "先定效应量假设，再算所需样本量；算不出就说明是探索性研究。",
                "deliverable": "样本量计算说明（含参数来源）",
                "checks": ["效应量来源是否引用文献", "是否说明脱落率", "抽样方式是否写清"],
                "sources": [SRC["equator"]],
            },
            {
                "id": "d3", "name": "流程与工具", "detail": "把实验流程画成时序图，标注每个节点的操作者、耗时、记录表单。",
                "deliverable": "流程图 + 记录表单模板",
                "checks": ["表单字段是否覆盖所有变量", "是否可离线填写", "是否预留异常记录栏"],
                "sources": [SRC["osf"]],
            },
            {
                "id": "d4", "name": "伦理与预注册", "detail": "涉及人或动物的研究先过伦理审查；观察性研究也建议预注册分析计划。",
                "deliverable": "伦理批件 / 知情同意书 / 预注册链接",
                "checks": ["是否取得伦理批号", "知情同意是否可撤回", "预注册是否与最终分析一致"],
                "sources": [SRC["osf"], SRC["equator"]],
            },
        ],
    },
    {
        "id": "data",
        "name": "数据采集与分析",
        "goal": "得到可复现的结果：别人拿到你的数据与脚本能重跑出同样的数字。",
        "span": "3–8 周",
        "keywords": ["数据", "采集", "清洗", "统计", "回归", "显著性", "分析", "编码", "标注", "爬虫", "缺失"],
        "stages": [
            {
                "id": "a1", "name": "数据来源确认", "detail": "记录来源机构、版本、获取日期、许可与引用要求；公开数据也要存快照或校验码。",
                "deliverable": "数据来源清单 + 许可说明",
                "checks": ["是否写明许可与能否再分发", "是否保存了原始文件与校验值", "是否核对了指标口径"],
                "sources": [SRC["stats"], SRC["fair"]],
            },
            {
                "id": "a2", "name": "清洗与标注", "detail": "缺失、异常、重复的处理规则先写后做，标注任务要双人抽检并报一致性。",
                "deliverable": "清洗日志 + 标注一致性报告（如 Kappa）",
                "checks": ["每条规则都有记录", "是否报告了丢弃比例", "标注一致性是否达标"],
                "sources": [SRC["fair"]],
            },
            {
                "id": "a3", "name": "分析与稳健性", "detail": "主分析之外至少做一个稳健性检验；多重比较要校正。",
                "deliverable": "分析脚本 + 主结果表 + 稳健性表",
                "checks": ["脚本能否一键跑通", "是否报告效应量与置信区间", "是否说明了未达显著的处理"],
                "sources": [SRC["equator"]],
            },
            {
                "id": "a4", "name": "可复现归档", "detail": "代码、数据字典、环境版本一起打包，能给 DOI 就给 DOI。",
                "deliverable": "复现包（代码 + 数据字典 + 环境说明）",
                "checks": ["是否有 README 说明运行顺序", "是否固定了依赖版本", "数据可用性声明是否与事实一致"],
                "sources": [SRC["zenodo"], SRC["fair"]],
            },
        ],
    },
    {
        "id": "write",
        "name": "写作与投稿",
        "goal": "让审稿人快速看懂贡献，并让返修可控。",
        "span": "3–8 周",
        "keywords": ["写作", "投稿", "期刊", "返修", "审稿", "cover letter", "图表", "答辩", "润色"],
        "stages": [
            {
                "id": "w1", "name": "贡献陈述", "detail": "用三句话写清：问题是什么、你怎么做、比现有做法好在哪（含证据）。",
                "deliverable": "贡献陈述 + 摘要初稿",
                "checks": ["每条贡献都有对应实验", "是否避免“显著提升”这类空话", "数字是否与结果表一致"],
                "sources": [SRC["nature"]],
            },
            {
                "id": "w2", "name": "结构化写作", "detail": "按目标期刊结构写：引言漏斗、方法可复现、结果对应假设、讨论讲局限。",
                "deliverable": "全文初稿 + 图表清单",
                "checks": ["图表是否自解释（标题 + 图注）", "统计符号与单位是否统一", "参考文献是否用管理工具生成"],
                "sources": [SRC["equator"]],
            },
            {
                "id": "w3", "name": "选刊与检查", "detail": "核对 aim & scope、分区、APC、审稿周期；按清单逐项自查后再投。",
                "deliverable": "选刊对比表 + 投稿检查清单",
                "checks": ["是否读过近两年该刊同主题文章", "格式与字数是否符合要求", "作者贡献与利益冲突是否声明"],
                "sources": [SRC["nature"]],
            },
            {
                "id": "w4", "name": "返修回应", "detail": "逐条编号回应，先复述审稿意见再答，改动处标注页码与行号。",
                "deliverable": "Response letter + 修订稿（含修改痕迹）",
                "checks": ["每条意见都有回应", "是否承认无法完成的实验并说明原因", "语气是否克制"],
                "sources": [SRC["equator"]],
            },
        ],
    },
]

TPL_MAP = {t["id"]: t for t in TEMPLATES}

STOP = set("的 了 是 我 你 他 在 与 和 及 等 对 中 上 下 为 以 就 都 而 被 把 让 给 从 到 可 可以 怎么 如何 什么 一个 这个 那个 我们 你们 他们 请问 想 想要 需要 应该 能 不能 有 没有 不 也 很 更 最".split())


def _tokens(text):
    text = (text or "").lower()
    out = set()
    for run in re.findall(r"[\u4e00-\u9fff]{2,}", text):
        for i in range(len(run) - 1):
            out.add(run[i:i + 2])
        out.add(run)
    for w in re.findall(r"[a-z][a-z0-9\-]{1,}", text):
        out.add(w)
    return {t for t in out if t not in STOP}


def route(question):
    """把一句研究困惑路由到模板与具体阶段，返回命中理由与来源。"""
    q = (question or "").strip()
    if not q:
        return {"query": "", "matches": [], "notice": NOTICE}
    ql = q.lower()
    qt = _tokens(q)
    scored = []
    for tpl in TEMPLATES:
        hits = [k for k in tpl["keywords"] if k.lower() in ql]
        overlap = len(qt & _tokens(" ".join([tpl["name"], tpl["goal"]] + tpl["keywords"])))
        score = len(hits) * 3 + overlap
        if score <= 0:
            continue
        stage_hits = []
        for st in tpl["stages"]:
            local = [k for k in tpl["keywords"] if k.lower() in (st["name"] + st["detail"]).lower()]
            st_overlap = len(qt & _tokens(st["name"] + st["detail"] + " ".join(st["checks"])))
            if local or st_overlap:
                stage_hits.append({"id": st["id"], "name": st["name"], "deliverable": st["deliverable"],
                                   "why": "关键词：" + "、".join(dict.fromkeys(local or [st["name"]]))})
        scored.append({
            "template": tpl["id"], "name": tpl["name"], "goal": tpl["goal"], "span": tpl["span"],
            "score": score, "matched": list(dict.fromkeys(hits)),
            "stages": stage_hits[:4] or [{"id": s["id"], "name": s["name"], "deliverable": s["deliverable"],
                                          "why": "按模板顺序建议"} for s in tpl["stages"][:2]],
        })
    scored.sort(key=lambda x: -x["score"])
    return {"query": q, "matches": scored[:3], "notice": NOTICE,
            "note": "匹配基于关键词，不构成研究判断；请对照模板来源链接自行核实。" if scored else
                    "没有匹配到模板，可先在“文献综述”或“选题与可行性”里按顺序走一遍。"}


def templates():
    return {"templates": TEMPLATES, "notice": NOTICE}


def list_projects():
    with _conn() as c:
        rows = [dict(r) for r in c.execute("SELECT * FROM wf_projects ORDER BY updated_at DESC")]
    for r in rows:
        r["state"] = _loads(r.get("state"))
        r["progress"] = _progress(r)
    return {"projects": rows, "notice": NOTICE}


def _loads(s):
    try:
        return json.loads(s or "{}")
    except Exception:
        return {}


def _progress(proj):
    tpl = TPL_MAP.get(proj.get("template") or "")
    if not tpl:
        return {"done": 0, "total": 0, "percent": 0}
    done = proj["state"].get("done") or {}
    total = len(tpl["stages"])
    n = len([k for k, v in done.items() if isinstance(v, dict) and v.get("done")])
    return {"done": n, "total": total, "percent": round(n * 100.0 / total) if total else 0}


def create_project(title, template="topic", question=""):
    if not (title or "").strip():
        raise ValueError("项目名称不能为空")
    if template not in TPL_MAP:
        raise ValueError("未知的工作流模板")
    pid = "wf" + uuid.uuid4().hex[:8]
    now = _now()
    first = TPL_MAP[template]["stages"][0]["id"]
    with _conn() as c:
        c.execute("INSERT INTO wf_projects (id,template,title,question,stage,state,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?)",
                  (pid, template, title.strip(), question or "", first, "{}", now, now))
    return get_project(pid)


def get_project(pid):
    with _conn() as c:
        r = c.execute("SELECT * FROM wf_projects WHERE id=?", (pid,)).fetchone()
    if not r:
        raise LookupError("项目不存在")
    proj = dict(r)
    proj["state"] = _loads(proj.get("state"))
    proj["progress"] = _progress(proj)
    proj["template_detail"] = TPL_MAP.get(proj.get("template"))
    return proj


def update_project(pid, payload):
    proj = get_project(pid)
    state = proj["state"]
    if "done" in payload:
        state["done"] = payload["done"]
    if "notes" in payload:
        state["notes"] = payload["notes"]
    stage = payload.get("stage") or proj.get("stage")
    with _conn() as c:
        c.execute("UPDATE wf_projects SET title=?, question=?, stage=?, state=?, updated_at=? WHERE id=?",
                  (payload.get("title", proj["title"]), payload.get("question", proj["question"]),
                   stage, json.dumps(state, ensure_ascii=False), _now(), pid))
    return get_project(pid)


def toggle_stage(pid, stage_id, done=True, note="", artifact=""):
    proj = get_project(pid)
    state = proj["state"]
    done_map = state.get("done") or {}
    done_map[stage_id] = {"done": bool(done), "note": note, "artifact": artifact, "at": _now()}
    state["done"] = done_map
    tpl = TPL_MAP.get(proj["template"]) or {}
    ids = [s["id"] for s in tpl.get("stages", [])]
    next_stage = proj.get("stage")
    if done and stage_id in ids:
        idx = ids.index(stage_id)
        next_stage = ids[idx] if idx < len(ids) - 1 else ids[-1]
    with _conn() as c:
        c.execute("UPDATE wf_projects SET state=?, stage=?, updated_at=? WHERE id=?",
                  (json.dumps(state, ensure_ascii=False), next_stage, _now(), pid))
    return get_project(pid)


def delete_project(pid):
    with _conn() as c:
        c.execute("DELETE FROM wf_projects WHERE id=?", (pid,))
    return {"ok": True}


def stats():
    with _conn() as c:
        n = c.execute("SELECT COUNT(*) FROM wf_projects").fetchone()[0]
    return {"projects": n, "templates": len(TEMPLATES), "notice": NOTICE}
