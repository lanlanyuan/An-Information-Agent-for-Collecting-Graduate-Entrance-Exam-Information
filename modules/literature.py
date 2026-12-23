# -*- coding: utf-8 -*-
"""文献分析：主题识别、要点抽取、观点碰撞与综述提纲。规则驱动，零第三方依赖。"""
import json
import math
import re
import urllib.parse
import urllib.request

from . import net

THEMES = [
    {"id": "llm", "name": "大语言模型", "color": "#c2703d",
     "words": ["大模型", "语言模型", "llm", "gpt", "transformer", "bert", "预训练", "微调", "prompt", "提示"]},
    {"id": "rag", "name": "检索增强", "color": "#2f6f5e",
     "words": ["检索", "rag", "retrieval", "向量", "召回", "知识库", "问答", "qa"]},
    {"id": "kg", "name": "知识图谱", "color": "#4b5fa8",
     "words": ["知识图谱", "图谱", "knowledge graph", "实体", "关系抽取", "graph"]},
    {"id": "eval", "name": "评测与对齐", "color": "#8a5a9e",
     "words": ["评测", "评估", "对齐", "benchmark", "指标", "幻觉", "鲁棒", "公平"]},
    {"id": "cv", "name": "视觉与多模态", "color": "#b0893c",
     "words": ["图像", "视觉", "多模态", "video", "vision", "检测", "分割", "clip"]},
    {"id": "method", "name": "研究方法", "color": "#5b6b7c",
     "words": ["方法", "实验", "实证", "问卷", "访谈", "统计", "回归", "因果", "样本"]},
    {"id": "other", "name": "其他", "color": "#7c8794", "words": []},
]
THEME_MAP = {t["id"]: t for t in THEMES}

EDGE_TYPES = [
    {"id": "cites", "name": "引用", "color": "#94a3b8"},
    {"id": "extends", "name": "方法拓展", "color": "#2f6f5e"},
    {"id": "contradicts", "name": "结论反驳", "color": "#c0453c"},
    {"id": "basis", "name": "理论基础", "color": "#4b5fa8"},
    {"id": "compares", "name": "对比", "color": "#b0893c"},
]

STOP = set("""的 了 是 我 你 他 她 它 在 与 和 及 等 对 中 上 下 为 以 及其 一种 一个 我们 本文 该 这 那 有 无 不 也 就 都 而 被 把 让 给 从 到 可 可以 通过 基于 提出 研究 方法 结果 表明 发现 本文 文章 论文 作者 以及 进行 使用 采用 具有 能够 实现 问题 任务 数据 模型 系统 分析 本文提出 显著 有效 进一步 然而 但是 因此 the a an of and for with to in on by is are we this that these those using based our paper results method model data approach show propose""".split())

KNOWN_TERMS = [
    "Transformer", "attention", "BERT", "GPT", "LLM", "RAG", "GraphRAG", "knowledge graph",
    "retrieval", "embedding", "fine-tuning", "prompt", "alignment", "hallucination", "benchmark",
    "多模态", "知识图谱", "检索增强", "大语言模型", "预训练", "微调", "对齐", "幻觉", "评测",
    "注意力机制", "对比学习", "图神经网络", "因果推断", "实验设计", "问卷", "访谈",
]

CN_RE = re.compile(r"[\u4e00-\u9fff]+")
EN_RE = re.compile(r"[A-Za-z][A-Za-z0-9\-]{2,}")


def _norm(s):
    return re.sub(r"\s+", " ", s or "").strip()


def keywords(text, k=8):
    text = text or ""
    low = text.lower()
    scored = {}
    for term in KNOWN_TERMS:
        tl = term.lower()
        if tl in low:
            scored[term] = scored.get(term, 0) + 6
    for run in CN_RE.findall(text):
        if len(run) < 2:
            continue
        for i in range(len(run) - 1):
            bg = run[i:i + 2]
            if bg in STOP or len(bg) < 2:
                continue
            if bg in ("本文", "研究", "方法", "结果", "模型", "数据", "问题", "任务", "系统", "分析"):
                continue
            scored[bg] = scored.get(bg, 0) + 1
    for w in EN_RE.findall(text):
        wl = w.lower()
        if wl in STOP or len(wl) < 3:
            continue
        scored[w] = scored.get(w, 0) + 2
    ranked = sorted(scored.items(), key=lambda x: (-x[1], -len(x[0]), x[0]))
    out, seen = [], set()
    for w, _ in ranked:
        key = w.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(w)
        if len(out) >= k:
            break
    return out


def detect_theme(text):
    low = (text or "").lower()
    best, best_n = "other", 0
    for t in THEMES:
        n = sum(1 for w in t["words"] if w.lower() in low)
        if n > best_n:
            best, best_n = t["id"], n
    return best


def _sentences(text):
    parts = re.split(r"(?<=[。！？!?；;])\s*|\n+", text or "")
    return [p.strip(" ·•-") for p in parts if len(p.strip()) >= 12]


def keypoints(paper, limit=3):
    text = (paper.get("abstract") or "") + " " + (paper.get("title") or "")
    sents = _sentences(text)
    if not sents:
        return ""
    cues = ["提出", "方法", "框架", "通过", "结果", "表明", "发现", "优于", "提升", "降低",
            "证明", "构建", "设计", "实验", "贡献", "本文"]
    scored = []
    for i, s in enumerate(sents):
        score = sum(1 for c in cues if c in s) * 2 + (1 if i == 0 else 0)
        score += min(len(s) / 60.0, 1.0)
        scored.append((score, i, s))
    scored.sort(key=lambda x: -x[0])
    picked = sorted(scored[:limit], key=lambda x: x[1])
    bullets = []
    for _, _, s in picked:
        s = s.rstrip("。；;！!？?")
        bullets.append("· " + s[:120])
    return "\n".join(bullets)


def analyze(paper):
    text = " ".join([paper.get("title", ""), paper.get("abstract", ""), paper.get("authors", "")])
    return {
        "theme": detect_theme(text),
        "keypoints": keypoints(paper),
        "keywords": keywords(text, 8),
    }


# ---------------- 题录导入 ----------------
def parse_bibtex(text):
    papers, pos, src = [], 0, text or ""
    while True:
        at = src.find("@", pos)
        if at < 0:
            break
        op = src.find("{", at)
        if op < 0:
            break
        depth, i = 1, op + 1
        while i < len(src) and depth > 0:
            if src[i] == "{":
                depth += 1
            elif src[i] == "}":
                depth -= 1
            i += 1
        body = src[op + 1:i - 1]
        pos = i
        comma = body.find(",")
        content = body[comma + 1:] if comma >= 0 else ""
        fields = {}
        for m in re.finditer(r"([A-Za-z][\w-]*)\s*=\s*(?:\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}|\"([^\"]*)\"|([^,\n]+))", content):
            fields[m.group(1).lower()] = (m.group(2) or m.group(3) or m.group(4) or "").strip()
        if fields.get("title"):
            papers.append({
                "title": re.sub(r"\s+", " ", fields["title"].replace("{", "").replace("}", "")).strip(),
                "authors": re.sub(r"\s+", " ", fields.get("author", "")).strip(),
                "year": _int(fields.get("year")),
                "venue": fields.get("journal") or fields.get("booktitle") or "",
                "doi": fields.get("doi", ""),
                "abstract": fields.get("abstract", ""),
                "keypoints": "", "notes": "", "theme": "other", "status": "unread",
            })
    return papers


def parse_ris(text):
    papers, cur = [], None
    for line in (text or "").splitlines():
        m = re.match(r"^([A-Z][A-Z0-9])\s{2}-\s?(.*)$", line)
        if not m:
            continue
        tag, val = m.group(1), m.group(2).strip()
        if tag == "TY":
            cur = {"title": "", "authors": [], "year": 0, "venue": "", "doi": "", "abstract": "",
                   "keypoints": "", "notes": "", "theme": "other", "status": "unread"}
        elif cur is None:
            continue
        elif tag in ("TI", "T1"):
            cur["title"] = val
        elif tag in ("AU", "A1"):
            cur["authors"].append(val)
        elif tag in ("PY", "Y1"):
            cur["year"] = _int(val)
        elif tag in ("JO", "JF", "JA", "T2"):
            cur["venue"] = val
        elif tag == "DO":
            cur["doi"] = val
        elif tag in ("AB", "N2"):
            cur["abstract"] = (cur["abstract"] + " " + val).strip()
        elif tag == "ER":
            if cur.get("title"):
                cur["authors"] = ", ".join(cur["authors"])
                papers.append(cur)
            cur = None
    return papers


def parse_doi_list(text):
    out = []
    for line in (text or "").splitlines():
        s = line.strip()
        if s.startswith("10."):
            out.append({"title": "（待补全题录：" + s + "）", "authors": "", "year": 0,
                        "venue": "", "doi": s, "abstract": "", "keypoints": "",
                        "notes": "请补全题录信息。", "theme": "other", "status": "unread"})
    return out


def _int(v):
    m = re.search(r"\d{4}", str(v or ""))
    return int(m.group(0)) if m else 0


# ---------------- 观点碰撞 ----------------
CONTRAST = ["然而", "但是", "相反", "质疑", "不如", "未能", "反驳", "争议", "局限", "不一致",
            "however", "but", "contrary", "challenge", "limitation", "disagree"]


def collide(papers):
    if not papers:
        return {"papers": [], "themes": [], "shared": [], "conflicts": [], "gaps": [],
                "summary": "请先选择至少两篇文献。", "matrix": []}
    per = []
    for p in papers:
        kw = keywords((p.get("title", "") + " " + p.get("abstract", "") + " " + p.get("keypoints", "")), 10)
        per.append({"paper": p, "keywords": kw, "theme": p.get("theme") or detect_theme(p.get("abstract", ""))})

    counts = {}
    for item in per:
        for kw in item["keywords"]:
            key = kw.lower()
            counts.setdefault(key, {"word": kw, "papers": [], "count": 0})
            if item["paper"]["id"] not in counts[key]["papers"]:
                counts[key]["papers"].append(item["paper"]["id"])
                counts[key]["count"] += 1
    shared = sorted([v for v in counts.values() if v["count"] >= 2], key=lambda x: -x["count"])[:14]

    themes = {}
    for item in per:
        tid = item["theme"]
        themes.setdefault(tid, []).append(item["paper"])
    theme_list = []
    for tid, ps in sorted(themes.items(), key=lambda x: -len(x[1])):
        t = THEME_MAP.get(tid, THEME_MAP["other"])
        theme_list.append({"id": tid, "name": t["name"], "color": t["color"],
                           "count": len(ps), "papers": [p["id"] for p in ps]})

    conflicts = []
    for i in range(len(per)):
        for j in range(i + 1, len(per)):
            a, b = per[i], per[j]
            if a["theme"] != b["theme"]:
                continue
            ka = {x.lower() for x in a["keywords"]}
            kb = {x.lower() for x in b["keywords"]}
            common = ka & kb
            if not common:
                continue
            text_a = a["paper"].get("abstract", "") + a["paper"].get("keypoints", "")
            text_b = b["paper"].get("abstract", "") + b["paper"].get("keypoints", "")
            ca = any(w in text_a.lower() for w in CONTRAST)
            cb = any(w in text_b.lower() for w in CONTRAST)
            if ca or cb:
                conflicts.append({
                    "a": a["paper"]["id"], "a_title": a["paper"]["title"],
                    "b": b["paper"]["id"], "b_title": b["paper"]["title"],
                    "keywords": sorted(common)[:5],
                    "note": "两篇文献主题相同且共享关键词，但其中至少一篇使用了转折/质疑表述，建议核对结论是否真正冲突。",
                })

    gaps = [t for t in theme_list if t["count"] == 1]

    matrix = []
    for s in shared[:10]:
        matrix.append({"keyword": s["word"],
                       "cells": [1 if s["word"].lower() in {x.lower() for x in item["keywords"]} else 0 for item in per]})

    lead = "共分析 %d 篇文献，覆盖 %d 个主题。" % (len(papers), len(theme_list))
    if shared:
        lead += "共同关注的关键词包括：" + "、".join(s["word"] for s in shared[:6]) + "。"
    if conflicts:
        lead += "发现 %d 组可能的结论张力，建议逐条核对原文。" % len(conflicts)
    if gaps:
        lead += "有 %d 个主题目前只有单篇文献支撑，可作为综述中的研究空白。" % len(gaps)
    return {"papers": [p["id"] for p in papers], "themes": theme_list, "shared": shared,
            "conflicts": conflicts, "gaps": gaps, "matrix": matrix, "summary": lead}


def outline(papers):
    """生成综述拆解提纲（Markdown）。"""
    if not papers:
        return "# 综述提纲\n\n请先选择文献。"
    themed = {}
    for p in papers:
        tid = p.get("theme") or detect_theme(p.get("abstract", ""))
        themed.setdefault(tid, []).append(p)
    lines = ["# 综述写作拆解提纲", "",
             "> 由研序工作台根据所选 %d 篇文献自动生成，仅作为结构草稿，请结合原文核对。" % len(papers), "",
             "## 1. 研究背景与问题", "",
             "- 这个领域试图解决的核心问题是什么？",
             "- 为什么现在值得做（技术变化 / 数据变化 / 应用需求）？",
             "- 用一句话写出本文的 review question。", "",
             "## 2. 文献脉络（按主题分组）", ""]
    for tid, ps in themed.items():
        t = THEME_MAP.get(tid, THEME_MAP["other"])
        lines.append("### %s（%d 篇）" % (t["name"], len(ps)))
        for p in ps:
            lines.append("- **%s** (%s, %s)：%s" % (
                p.get("title", ""), p.get("authors", "").split(",")[0] or "—",
                p.get("year", ""), (p.get("keypoints") or p.get("abstract") or "").split("\n")[0][:80]))
        lines.append("")
    if len(papers) >= 2:
        col = collide(papers)
        lines += ["## 3. 共识、分歧与研究空白", ""]
        if col["shared"]:
            lines.append("**共识/共同关注**：" + "、".join(s["word"] for s in col["shared"][:8]))
        if col["conflicts"]:
            lines.append("")
            lines.append("**可能的分歧**：")
            for c in col["conflicts"][:4]:
                lines.append("- %s ↔ %s（共享：%s）" % (c["a_title"], c["b_title"], "、".join(c["keywords"])))
        if col["gaps"]:
            lines.append("")
            lines.append("**研究空白**：" + "、".join(g["name"] for g in col["gaps"]))
        lines.append("")
    lines += ["## 4. 方法对比", "",
              "| 文献 | 研究问题 | 方法 | 数据/样本 | 主要结论 | 局限 |",
              "| --- | --- | --- | --- | --- | --- |"]
    for p in papers[:10]:
        lines.append("| %s |  | %s |  | %s |  |" % (
            p.get("title", "")[:30], (p.get("keypoints") or "").split("\n")[0][:30], ""))
    lines += ["", "## 5. 写作检查清单", "",
              "- [ ] 每个主题下是否都有「代表工作 + 转折点 + 当前状态」",
              "- [ ] 是否明确区分了作者主张与你的判断",
              "- [ ] 是否至少指出一个可验证的研究空白",
              "- [ ] 参考文献格式是否统一（GB/T 7714 或期刊要求）",
              "- [ ] 是否避免了只罗列不比较的「文献清单式」写法", ""]
    return "\n".join(lines)


# ---------------- 期刊情报 ----------------
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"


def _http_json(url, timeout=8):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with net.open_url(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "ignore"))


def _http_text(url, timeout=8):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with net.open_url(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")


def journal_lookup(q):
    q = (q or "").strip()
    result = {"query": q, "local": [], "crossref": [], "openalex": [], "letpub": None, "errors": []}
    if not q:
        return result
    from db import rows
    like = "%" + q + "%"
    result["local"] = rows(
        "SELECT * FROM journals WHERE name LIKE ? OR abbr LIKE ? OR field LIKE ? ORDER BY cas ASC, impact DESC LIMIT 8",
        (like, like, like))
    try:
        data = _http_json("https://api.crossref.org/journals?query=%s&rows=3" % urllib.parse.quote(q))
        for it in data.get("message", {}).get("items", []):
            result["crossref"].append({
                "name": (it.get("title") or [""])[0],
                "publisher": it.get("publisher", ""),
                "issn": it.get("ISSN", []),
            })
    except Exception as e:
        result["errors"].append("Crossref 暂不可用：%s" % e)
    try:
        data = _http_json("https://api.openalex.org/sources?search=%s&per-page=3" % urllib.parse.quote(q))
        for it in data.get("results", []):
            result["openalex"].append({
                "name": it.get("display_name", ""),
                "publisher": it.get("host_organization_name", ""),
                "works": it.get("works_count", 0),
                "cites": it.get("cited_by_count", 0),
                "h_index": it.get("h_index", 0),
                "is_oa": it.get("is_oa", False),
            })
    except Exception as e:
        result["errors"].append("OpenAlex 暂不可用：%s" % e)
    try:
        html = _http_text("https://www.letpub.com.cn/index.php?page=journalapp&view=search&searchname=" + urllib.parse.quote(q))
        text = re.sub(r"<[^>]+>", " ", html)
        text = re.sub(r"\s+", " ", text)
        m_if = re.search(r"实时影响因子\s*截止[^：:]*[：:]\s*([\d.]+)", text)
        m_cs = re.search(r"CiteScore[^0-9]{0,40}(\d+\.\d+)", text)
        m_sc = re.search(r"自引率\s*([\d.]+%)", text)
        if m_if or m_cs or m_sc:
            result["letpub"] = {"impact_factor": m_if.group(1) if m_if else "—",
                                "cite_score": m_cs.group(1) if m_cs else "—",
                                "self_citation": m_sc.group(1) if m_sc else "—",
                                "note": "LetPub 公开页面抓取，指标可能滞后，投稿请以官网为准。"}
    except Exception as e:
        result["errors"].append("LetPub 暂不可用：%s" % e)
    return result
