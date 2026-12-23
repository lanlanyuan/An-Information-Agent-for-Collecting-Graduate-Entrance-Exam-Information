# -*- coding: utf-8 -*-
"""教材知识库：导入 PDF / DOCX / TXT / MD → 分块 → BM25 检索 → 概念图谱。

设计取舍：
- 只用标准库 + 可选 pypdf（与简历解析共用同一依赖）；
- 不调用外部大模型，检索结果原样返回教材原文片段与页码，避免“生成式幻觉”；
- 每条结果都带书名与页码，可直接回到纸质书或 PDF 核对。
"""
import io
import json
import math
import os
import re
import sqlite3
import uuid
import zipfile
from collections import Counter, defaultdict

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "data", "lab.db")

MAX_CHARS = 1200000
MAX_PAGES = 600
CHUNK = 780
OVERLAP = 120

NOTICE = (
    "检索结果为教材原文片段，已标注书名与页码；页码取自 PDF 页序，与纸质版可能相差 1–2 页。"
    "系统不做改写与推断，请回到原文核对上下文后再引用。"
)

ANSWER_NOTICE = (
    "答案卡是从命中段落里按句抽取的原文，逐句标注书名与页码；没有改写、没有推断，"
    "也不保证覆盖问题的全部方面。请回到原文核对该句上下文后再引用。"
)

COMPARE_NOTICE = (
    "对比表只并列各教材中相关度最高的原文块，用于比较不同教材的讲法差异；"
    "各教材页码体系不同，引用时请分别回到对应书页核对。"
)

# 查询扩展词典：人工整理的概念↔同义表达，只用于提高中文召回，界面上会原样展示本次扩展词
SYNONYMS = {
    "过拟合": ["overfitting", "泛化能力", "正则化"],
    "欠拟合": ["underfitting", "模型复杂度"],
    "正则化": ["regularization", "权重衰减", "weight decay", "过拟合"],
    "泛化": ["generalization", "测试集", "过拟合"],
    "交叉验证": ["cross-validation", "k 折", "验证集"],
    "梯度下降": ["gradient descent", "学习率", "learning rate", "优化器"],
    "反向传播": ["backpropagation", "链式法则", "梯度"],
    "损失函数": ["loss function", "目标函数", "objective"],
    "卷积": ["convolution", "卷积神经网络", "CNN"],
    "池化": ["pooling", "下采样"],
    "循环神经网络": ["RNN", "LSTM", "序列建模"],
    "长短期记忆": ["LSTM", "门控", "gating"],
    "注意力机制": ["attention", "自注意力", "self-attention"],
    "自注意力": ["self-attention", "attention", "多头注意力"],
    "多头注意力": ["multi-head attention", "attention"],
    "Transformer": ["自注意力", "编码器", "解码器", "attention"],
    "预训练": ["pre-training", "pretrain", "自监督"],
    "微调": ["fine-tuning", "finetune", "下游任务"],
    "大语言模型": ["large language model", "LLM", "语言模型"],
    "提示": ["prompt", "提示词", "in-context"],
    "思维链": ["chain-of-thought", "CoT", "推理步骤"],
    "幻觉": ["hallucination", "事实性", "factuality"],
    "对齐": ["alignment", "RLHF", "人类反馈"],
    "检索增强": ["RAG", "retrieval-augmented", "检索增强生成"],
    "知识图谱": ["knowledge graph", "实体", "关系", "三元组"],
    "向量检索": ["embedding", "向量数据库", "语义检索", "相似度"],
    "分词": ["tokenizer", "切词", "subword"],
    "评估指标": ["benchmark", "评测", "准确率", "F1"],
    "假设检验": ["hypothesis test", "显著性", "p 值"],
    "显著性": ["significant", "p 值", "假设检验"],
    "置信区间": ["confidence interval", "区间估计"],
    "抽样": ["sampling", "样本", "随机抽样"],
    "样本量": ["sample size", "功效", "power"],
    "信度": ["reliability", "一致性", "Cronbach"],
    "效度": ["validity", "构念效度", "内容效度"],
    "回归分析": ["regression", "线性回归", "自变量"],
    "主成分分析": ["PCA", "降维", "principal component"],
    "聚类": ["clustering", "k-means", "无监督"],
}

EXTRA_W = 0.45  # 扩展词权重（低于原查询词，避免跑题）

SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
  id TEXT PRIMARY KEY, title TEXT NOT NULL, author TEXT DEFAULT '',
  filename TEXT DEFAULT '', unit TEXT DEFAULT '页', pages INTEGER DEFAULT 0,
  chunks INTEGER DEFAULT 0, chars INTEGER DEFAULT 0, truncated INTEGER DEFAULT 0,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS chunks (
  id TEXT PRIMARY KEY, book_id TEXT, page INTEGER, seq INTEGER,
  text TEXT, terms TEXT
);
CREATE INDEX IF NOT EXISTS idx_chunks_book ON chunks(book_id);
"""

# 老库补列：出版信息用于 GB/T 7714 引用，页码偏移用于对齐纸质版页序
EXTRA_COLS = (
    ("publisher", "TEXT DEFAULT ''"),
    ("place", "TEXT DEFAULT ''"),
    ("year", "TEXT DEFAULT ''"),
    ("page_offset", "INTEGER DEFAULT 0"),
)

CN_RE = re.compile(r"[\u4e00-\u9fff]+")
EN_RE = re.compile(r"[A-Za-z][A-Za-z0-9\-\+\.]{1,}")

STOP = set("""的 了 是 我 你 他 她 它 在 与 和 及 等 对 中 上 下 为 以 及 其 一种 一个 我们 本文 该 这 那 有 无 不 也 就 都 而 被 把 让 给 从 到 可 可以 通过 基于 提出 研究 方法 结果 表明 发现 文章 论文 作者 以及 进行 使用 采用 具有 能够 实现 问题 任务 数据 模型 系统 分析 如图 如表 所示 例如 因此 所以 但是 然而 如果 那么 这个 那个 其中 上述 如下 以下 以上 本章 本节 本 节 图 表 式 则 即 或 并 且 因为 所以 时候 一般 通常 主要 重要 不同 相同 相关 进行""".split())

# 用于概念图谱的学科词表（可扩展，避免用统计噪声凑节点）
TERMS = [
    "Transformer", "attention", "BERT", "GPT", "LLM", "RAG", "GraphRAG", "embedding", "fine-tuning",
    "prompt", "alignment", "hallucination", "benchmark", "tokenizer", "softmax", "反向传播", "梯度下降",
    "过拟合", "正则化", "交叉验证", "损失函数", "卷积", "池化", "循环神经网络", "长短期记忆", "注意力机制",
    "知识图谱", "检索增强", "大语言模型", "预训练", "微调", "对齐", "幻觉", "评测", "对比学习",
    "图神经网络", "因果推断", "实验设计", "问卷", "访谈", "抽样", "假设检验", "方差分析", "回归分析",
    "显著性", "置信区间", "效应量", "相关分析", "聚类", "分类", "降维", "主成分分析", "支持向量机",
    "决策树", "随机森林", "集成学习", "神经网络", "多模态", "迁移学习", "强化学习", "奖励模型",
    "向量数据库", "倒排索引", "BM25", "语义检索", "文本分类", "命名实体识别", "关系抽取", "分词",
    "语料库", "标注", "信度", "效度", "变量", "操作化", "样本量", "随机化", "对照组", "伦理审查",
    "文献综述", "元分析", "偏倚风险", "可复现性", "开放科学", "数据治理", "隐私保护", "差分隐私",
    "知识蒸馏", "模型压缩", "量化", "推理优化", "分布式训练", "混合精度", "批归一化", "残差连接",
    "位置编码", "自监督", "零样本", "少样本", "思维链", "工具调用", "智能体", "多智能体",
]

HEAD_RE = re.compile(r"^\s*(?:#{1,4}\s*)?(第[一二三四五六七八九十百零\d]+[章节讲部篇]|[一二三四五六七八九十]+[、\.]|\d+(?:\.\d+){0,2}\s+\S)")


def _conn():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    c = sqlite3.connect(DB, timeout=10)
    c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)
    for col, ddl in EXTRA_COLS:
        try:
            c.execute("ALTER TABLE books ADD COLUMN %s %s" % (col, ddl))
        except sqlite3.OperationalError:
            pass
    return c


def _now():
    import datetime as dt
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M")


def _decode(raw):
    for enc in ("utf-8-sig", "utf-16", "gb18030"):
        try:
            return raw.decode(enc)
        except Exception:
            pass
    return raw.decode("utf-8", "ignore")


def _clean(text):
    t = (text or "").replace("\u00a0", " ").replace("\u3000", " ")
    t = re.sub(r"[\u200b-\u200d\ufeff]", "", t)
    t = re.sub(r"(?<=[\u4e00-\u9fa5])[ \t]+(?=[\u4e00-\u9fa5])", "", t)
    t = re.sub(r"[ \t]{2,}", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def _pdf_pages(raw):
    try:
        from pypdf import PdfReader
    except Exception:
        raise ValueError("当前环境缺少 pypdf，无法解析 PDF；可先转成 TXT 再导入")
    try:
        reader = PdfReader(io.BytesIO(raw))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception:
                pass
        out = []
        for i, page in enumerate(reader.pages[:MAX_PAGES]):
            try:
                out.append(_clean(page.extract_text() or ""))
            except Exception:
                out.append("")
        return out
    except Exception as e:
        raise ValueError("PDF 解析失败：%s" % e)


def _docx_text(raw):
    try:
        z = zipfile.ZipFile(io.BytesIO(raw))
        xml = z.read("word/document.xml").decode("utf-8", "ignore")
    except Exception as e:
        raise ValueError("DOCX 解析失败：%s" % e)
    xml = re.sub(r"<w:tab[^>]*/>", "\t", xml)
    xml = re.sub(r"<w:br[^>]*/>", "\n", xml)
    lines = []
    for p in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S):
        texts = re.findall(r"<w:t[^>]*>(.*?)</w:t>", p, re.S)
        import html as _html
        line = _html.unescape("".join(texts)).strip()
        if line:
            lines.append(line)
    return "\n".join(lines)


def _split(text):
    """按段落合并成 ~780 字块，块间保留 120 字重叠。"""
    paras = [p.strip() for p in re.split(r"\n\s*\n|\n", text) if p.strip()]
    blocks, buf = [], ""
    for p in paras:
        if len(buf) + len(p) + 1 <= CHUNK:
            buf = (buf + "\n" + p).strip() if buf else p
        else:
            if buf:
                blocks.append(buf)
            if len(p) > CHUNK:
                for i in range(0, len(p), CHUNK - OVERLAP):
                    blocks.append(p[i:i + CHUNK])
                buf = ""
            else:
                buf = p
    if buf:
        blocks.append(buf)
    out = []
    for i, b in enumerate(blocks):
        b = b.strip()
        if len(b) < 25:
            continue
        if i and len(b) + OVERLAP < CHUNK:
            prev = blocks[i - 1].strip()[-OVERLAP:]
            b = (prev + "\n" + b).strip() if prev and not b.startswith(prev) else b
        out.append(b)
    return out


def _tokens(text):
    t = (text or "").lower()
    out = []
    for run in CN_RE.findall(t):
        if len(run) == 1:
            out.append(run)
            continue
        out.extend(run[i:i + 2] for i in range(len(run) - 1))
        out.extend(run[i:i + 3] for i in range(len(run) - 2))
    for w in EN_RE.findall(t):
        if len(w) >= 2:
            out.append(w.lower())
    return [x for x in out if x not in STOP]


def import_book(title, filename, raw=None, text=None, author=""):
    name = (title or os.path.splitext(filename or "")[0] or "").strip()
    if not name:
        raise ValueError("请填写教材名称")
    ext = os.path.splitext(filename or "")[1].lower()
    pages, unit, pages_count = [], "页", 0
    if text is not None and str(text).strip():
        pages = [_clean(str(text))]
        unit = "段"
    elif raw:
        if len(raw) > 12 * 1024 * 1024:
            raise ValueError("文件超过 12MB，请拆分后再导入（base64 传输会额外占用约 1/3 体积）")
        if ext == ".pdf":
            pages = _pdf_pages(raw)
            pages_count = len(pages)
        elif ext == ".docx":
            pages = [_clean(_docx_text(raw))]
            unit = "段"
        elif ext in (".txt", ".md", ".markdown", ".csv"):
            pages = [_clean(_decode(raw))]
            unit = "段"
        elif ext == ".doc":
            raise ValueError("旧版 .doc 暂不支持，请另存为 .docx 或 PDF")
        else:
            raise ValueError("暂不支持 %s 格式，请上传 PDF / DOCX / TXT / MD" % (ext or "该"))
    else:
        raise ValueError("没有收到文件内容")

    truncated = 0
    total = sum(len(p) for p in pages)
    if total > MAX_CHARS:
        truncated = total - MAX_CHARS
        keep, used = [], 0
        for p in pages:
            if used >= MAX_CHARS:
                break
            keep.append(p[:MAX_CHARS - used])
            used += len(keep[-1])
        pages = keep

    if not any(len(p) > 30 for p in pages):
        raise ValueError("没有提取到可用文本；扫描版 PDF 需要先做 OCR")

    book_id = "bk" + uuid.uuid4().hex[:8]
    rows, seq, chars = [], 0, 0
    for pno, ptext in enumerate(pages, start=1):
        if len(ptext) < 10:
            continue
        for block in _split(ptext):
            seq += 1
            chars += len(block)
            page_label = pno if unit == "页" else seq
            rows.append(("c" + uuid.uuid4().hex[:10], book_id, page_label, seq, block,
                         " ".join(_tokens(block))))

    with _conn() as c:
        c.execute("""INSERT INTO books (id,title,author,filename,unit,pages,chunks,chars,truncated,created_at)
                     VALUES (?,?,?,?,?,?,?,?,?,?)""",
                  (book_id, name, author or "", filename or "", unit, pages_count or len(pages),
                   len(rows), chars, truncated, _now()))
        c.executemany("INSERT INTO chunks (id,book_id,page,seq,text,terms) VALUES (?,?,?,?,?,?)", rows)
    return get_book(book_id)


def get_book(book_id):
    with _conn() as c:
        r = c.execute("SELECT * FROM books WHERE id=?", (book_id,)).fetchone()
    if not r:
        raise LookupError("教材不存在")
    return dict(r)


def list_books():
    with _conn() as c:
        rows = [dict(x) for x in c.execute("SELECT * FROM books ORDER BY created_at DESC")]
    return {"books": rows, "notice": NOTICE}


def delete_book(book_id):
    with _conn() as c:
        c.execute("DELETE FROM chunks WHERE book_id=?", (book_id,))
        c.execute("DELETE FROM books WHERE id=?", (book_id,))
    _DF.clear()
    return {"ok": True}


_DF = {}  # {book_key: (version, df, n)}
_VER = {"v": 0}


def _df_map(book_id):
    key = book_id or "*"
    cached = _DF.get(key)
    if cached and cached[0] == _VER["v"]:
        return cached[1], cached[2]
    with _conn() as c:
        if book_id:
            rows = c.execute("SELECT terms FROM chunks WHERE book_id=?", (book_id,))
        else:
            rows = c.execute("SELECT terms FROM chunks")
        df, n = defaultdict(int), 0
        for r in rows:
            n += 1
            for t in set((r["terms"] or "").split()):
                df[t] += 1
    _DF[key] = (_VER["v"], df, n)
    return df, n


def _expand(q, base_terms):
    """按同义词表补充扩展词；返回 (扩展 token 列表, 供界面展示的扩展说明)。"""
    low = (q or "").lower()
    base_low = set(t.lower() for t in base_terms)
    keys = []
    for k in SYNONYMS:
        if k.lower() in low or k.lower() in base_low:
            keys.append(k)
    extra, used = [], []
    for k in keys:
        words = [w for w in SYNONYMS[k] if w.lower() not in low]
        toks = []
        for w in words:
            for t in _tokens(w):
                if t not in base_terms and t not in toks:
                    toks.append(t)
        toks = toks[:6]
        if not toks:
            continue
        for t in toks:
            if t not in extra:
                extra.append(t)
        used.append({"key": k, "terms": words[:4]})
    return extra[:14], used


def search(q, book_id=None, limit=8):
    q = (q or "").strip()
    if not q:
        return {"query": "", "results": [], "notice": NOTICE}
    base_terms = list(dict.fromkeys(_tokens(q)))[:24]
    if not base_terms:
        base_terms = [q.lower()]
    extra, expanded = _expand(q, base_terms)
    qterms = base_terms + extra
    weights = dict((t, 1.0) for t in base_terms)
    for t in extra:
        weights.setdefault(t, EXTRA_W)
    df, n = _df_map(book_id)
    with _conn() as c:
        if book_id:
            avg = c.execute("SELECT AVG(LENGTH(text)) FROM chunks WHERE book_id=?", (book_id,)).fetchone()[0]
            rows = c.execute("SELECT c.*, b.title, b.unit, b.page_offset FROM chunks c JOIN books b ON b.id=c.book_id WHERE c.book_id=?",
                             (book_id,)).fetchall()
        else:
            avg = c.execute("SELECT AVG(LENGTH(text)) FROM chunks").fetchone()[0]
            rows = c.execute("SELECT c.*, b.title, b.unit, b.page_offset FROM chunks c JOIN books b ON b.id=c.book_id").fetchall()
    # 中文按 2/3-gram 切词，词数约为字数的 2 倍；用于 BM25 的长度归一化
    avgdl = max(40.0, float(avg or 0) * 2.0)
    k1, b = 1.5, 0.75
    scored = []
    qset = set(qterms)
    for r in rows:
        toks = (r["terms"] or "").split()
        if not toks:
            continue
        dl = len(toks)
        score, hits = 0.0, []
        for t in qset:
            tf = toks.count(t)
            if not tf:
                continue
            idf = math.log(1 + (n - df.get(t, 0) + 0.5) / (df.get(t, 0) + 0.5))
            score += weights.get(t, EXTRA_W) * idf * (tf * (k1 + 1)) / (tf + k1 * (1 - b + b * dl / avgdl))
            hits.append(t)
        if score > 0:
            scored.append((score, r, hits))
    scored.sort(key=lambda x: -x[0])
    results = []
    for score, r, hits in scored[:max(1, min(30, int(limit or 8)))]:
        snippet, marks = _snippet(r["text"], hits)
        off = int(r["page_offset"] or 0)
        page = int(r["page"] or 0) + off
        results.append({
            "chunk_id": r["id"], "book_id": r["book_id"], "book": r["title"],
            "page": page, "pdf_page": int(r["page"] or 0), "offset": off,
            "unit": r["unit"], "score": round(score, 2),
            "snippet": snippet, "matched": marks,
            "cite": "《%s》第 %d %s" % (r["title"], page, r["unit"]),
        })
    return {"query": q, "terms": qterms, "base_terms": base_terms, "expanded": expanded,
            "results": results, "total": len(scored), "notice": NOTICE}


def _snippet(text, terms, width=260):
    low = text.lower()
    pos = -1
    for t in terms:
        p = low.find(t)
        if p >= 0 and (pos < 0 or p < pos):
            pos = p
    if pos < 0:
        cut = text[:width]
    else:
        start = max(0, pos - width // 3)
        cut = text[start:start + width]
        if start > 0:
            cut = "…" + cut
        if start + width < len(text):
            cut = cut + "…"
    marks = []
    for t in terms:
        if t in low:
            marks.append(t)
            cut = re.sub("(" + re.escape(t) + ")", r"<mark>\1</mark>", cut, flags=re.I)
    return cut, marks[:8]


def _concepts_in(text):
    low = text.lower()
    found = []
    for term in TERMS:
        if term.lower() in low:
            found.append(term)
    for w in re.findall(r"\b[A-Z][A-Za-z0-9\-]{2,}\b", text):
        if w.lower() not in [t.lower() for t in TERMS] and len(w) > 3:
            found.append(w)
    for line in text.split("\n"):
        line = line.strip()
        if 4 <= len(line) <= 28 and HEAD_RE.match(line):
            found.append(re.sub(r"^[#\s]+", "", line))
    return list(dict.fromkeys(found))


def graph(book_id=None, limit=36):
    with _conn() as c:
        if book_id:
            rows = c.execute("SELECT text, book_id FROM chunks WHERE book_id=?", (book_id,)).fetchall()
        else:
            rows = c.execute("SELECT text, book_id FROM chunks").fetchall()
    node_count, node_books = Counter(), defaultdict(set)
    pair = Counter()
    for r in rows:
        seen = _concepts_in(r["text"])[:14]
        for t in seen:
            node_count[t] += 1
            node_books[t].add(r["book_id"])
        for i in range(len(seen)):
            for j in range(i + 1, len(seen)):
                pair[tuple(sorted((seen[i], seen[j])))] += 1
    top = [t for t, _ in node_count.most_common(max(8, min(60, int(limit or 36))))]
    topset = set(top)
    nodes = [{"id": t, "label": t, "count": node_count[t], "books": len(node_books[t])} for t in top]
    edges = [{"source": a, "target": b, "weight": w} for (a, b), w in pair.most_common(120)
             if a in topset and b in topset]
    return {"nodes": nodes, "edges": edges[:90], "notice": NOTICE,
            "note": "节点大小 = 出现该概念的教材块数；连线 = 同一块内共现次数。"}


def concept(name, book_id=None):
    name = (name or "").strip()
    if not name:
        raise ValueError("缺少概念名")
    q = search(name, book_id=book_id, limit=6)
    g = graph(book_id, limit=40)
    related = [e["target"] if e["source"] == name else e["source"]
               for e in g["edges"] if name in (e["source"], e["target"])]
    return {"name": name, "hits": q["results"], "related": list(dict.fromkeys(related))[:8],
            "notice": NOTICE}


def stats():
    with _conn() as c:
        b = c.execute("SELECT COUNT(*) FROM books").fetchone()[0]
        ch = c.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
    return {"books": b, "chunks": ch, "notice": NOTICE}


# ---------- 抽取式答案卡 / 跨教材对比 / 原文回跳 / 引用导出 ----------

SENT_RE = re.compile(r"[^。！？!?；;\n]+[。！？!?；;]?")


def _sentences(text):
    out = []
    for s in SENT_RE.findall(text or ""):
        s = re.sub(r"\s+", " ", s).strip()
        if len(s) >= 12:
            out.append(s)
    return out


def answer(q, book_id=None, max_sents=5):
    """抽取式答案卡：只在命中段落里挑原句，逐句带书名与页码，不做生成式改写。"""
    q = (q or "").strip()
    if not q:
        raise ValueError("请输入问题")
    res = search(q, book_id=book_id, limit=8)
    n_max = max(1, min(8, int(max_sents or 5)))
    if not res["results"]:
        return {"query": q, "sentences": [], "expanded": res["expanded"], "bases": [],
                "hit_total": 0, "notice": ANSWER_NOTICE}
    terms = [t for t in res["terms"] if len(t) >= 2][:22]
    ids = [h["chunk_id"] for h in res["results"][:6]]
    with _conn() as c:
        rows = {r["id"]: r["text"] for r in c.execute(
            "SELECT id, text FROM chunks WHERE id IN (%s)" % ",".join("?" * len(ids)), ids)}
    cand = []
    for h in res["results"][:6]:
        text = rows.get(h["chunk_id"])
        if not text:
            continue
        for s in _sentences(text):
            low = s.lower()
            distinct = [t for t in terms if t in low]
            if not distinct:
                continue
            cand.append({
                "text": s,
                "score": len(distinct) * 2 + sum(low.count(t) for t in distinct),
                "book": h["book"], "book_id": h["book_id"], "page": h["page"],
                "pdf_page": h["pdf_page"], "chunk_id": h["chunk_id"],
                "cite": h["cite"], "origin": "《%s》第 %d %s" % (h["book"], h["pdf_page"], h["unit"]),
            })
    cand.sort(key=lambda x: -x["score"])
    out, seen = [], set()
    for s in cand:
        key = re.sub(r"\s+", "", s["text"])[:40]
        if key in seen:
            continue
        seen.add(key)
        out.append(s)
        if len(out) >= n_max:
            break
    return {"query": q, "sentences": out, "expanded": res["expanded"],
            "bases": [{"book": h["book"], "cite": h["cite"], "score": h["score"],
                       "chunk_id": h["chunk_id"]} for h in res["results"][:6]],
            "hit_total": res["total"], "notice": ANSWER_NOTICE}


def compare(q, book_id=None):
    """跨教材对比：每本教材取相关度最高的一段并列，用于比较讲法差异。"""
    q = (q or "").strip()
    if not q:
        raise ValueError("请输入问题")
    res = search(q, book_id=book_id, limit=30)
    by = {}
    for h in res["results"]:
        bucket = by.setdefault(h["book_id"], {"book": h["book"], "hits": []})
        bucket["hits"].append(h)
    books = []
    for bid, v in by.items():
        best = v["hits"][0]
        books.append({"book_id": bid, "book": v["book"], "best": best,
                      "matches": len(v["hits"]), "cite": best["cite"]})
    books.sort(key=lambda x: -x["best"]["score"])
    return {"query": q, "books": books, "expanded": res["expanded"],
            "only_one": len(books) <= 1, "notice": COMPARE_NOTICE}


def get_chunk(chunk_id):
    """按块 id 取回完整原文与前后邻块，用于“回到原文”。"""
    with _conn() as c:
        r = c.execute("""SELECT c.*, b.title, b.unit, b.page_offset
                         FROM chunks c JOIN books b ON b.id=c.book_id WHERE c.id=?""", (chunk_id,)).fetchone()
        if not r:
            raise LookupError("片段不存在")
        prev = c.execute("SELECT id,page,seq,text FROM chunks WHERE book_id=? AND seq<? ORDER BY seq DESC LIMIT 1",
                         (r["book_id"], r["seq"])).fetchone()
        nxt = c.execute("SELECT id,page,seq,text FROM chunks WHERE book_id=? AND seq>? ORDER BY seq ASC LIMIT 1",
                        (r["book_id"], r["seq"])).fetchone()
    off = int(r["page_offset"] or 0)

    def fmt(x):
        if not x:
            return None
        return {"id": x["id"], "page": int(x["page"] or 0) + off, "seq": x["seq"], "text": x["text"]}

    return {"chunk": {"id": r["id"], "book_id": r["book_id"], "book": r["title"],
                      "page": int(r["page"] or 0) + off, "pdf_page": int(r["page"] or 0),
                      "offset": off, "seq": r["seq"], "unit": r["unit"], "text": r["text"],
                      "cite": "《%s》第 %d %s" % (r["title"], int(r["page"] or 0) + off, r["unit"])},
            "prev": fmt(prev), "next": fmt(nxt), "notice": NOTICE}


META_KEYS = ("title", "author", "publisher", "place", "year", "page_offset")


def update_book(book_id, patch):
    """更新书名/作者/出版信息与页码偏移；偏移用于把 PDF 页序对齐到纸质书页码。"""
    get_book(book_id)
    sets, args = [], []
    for k in META_KEYS:
        if k not in (patch or {}):
            continue
        v = patch[k]
        if k == "page_offset":
            try:
                v = int(v or 0)
            except Exception:
                raise ValueError("页码偏移需要是整数")
            v = max(-50, min(200, v))
        else:
            v = str(v or "").strip()[:120]
            if k == "title" and not v:
                raise ValueError("书名不能为空")
        sets.append(k + "=?")
        args.append(v)
    if not sets:
        raise ValueError("没有可更新的字段")
    args.append(book_id)
    with _conn() as c:
        c.execute("UPDATE books SET " + ",".join(sets) + " WHERE id=?", args)
    _DF.pop(book_id, None)
    _VER["v"] += 1
    return get_book(book_id)


def book_cite(book_id, page=None):
    """按 GB/T 7714-2015 生成专著引用；缺失字段用方括号占位，不猜测。"""
    b = get_book(book_id)
    authors = [a.strip() for a in re.split(r"[,，;；、]", b.get("author") or "") if a.strip()]
    if not authors:
        who = "佚名"
    elif len(authors) > 3:
        who = ", ".join(authors[:3]) + ", 等"
    else:
        who = ", ".join(authors)
    missing = []
    place = (b.get("place") or "").strip()
    pub = (b.get("publisher") or "").strip()
    year = (b.get("year") or "").strip()
    if not place:
        place = "[出版地不详]"
        missing.append("出版地")
    if not pub:
        pub = "[出版者不详]"
        missing.append("出版者")
    if not year:
        year = "[出版年不详]"
        missing.append("出版年")
    if not authors:
        missing.append("作者")
    text = "%s. %s[M]. %s: %s, %s" % (who, b["title"], place, pub, year)
    if page not in (None, ""):
        try:
            p = int(page) + int(b.get("page_offset") or 0)
        except Exception:
            p = page
        text += ": %s" % p
    return {"text": text + ".", "style": "GB/T 7714-2015",
            "missing": missing,
            "note": "缺少的出版信息用方括号占位；请补全后再用于正式提交。" if missing
                    else "字段来自本机教材库，请与版权页核对后再使用。"}
