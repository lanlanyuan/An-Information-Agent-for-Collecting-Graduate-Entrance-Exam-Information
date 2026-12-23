# -*- coding: utf-8 -*-
"""SQLite 数据层：建表、种子数据与通用读写。仅使用标准库。"""
import datetime as dt
import os
import sqlite3
import uuid

BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE, "data", "workbench.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
  key TEXT PRIMARY KEY,
  value TEXT
);
CREATE TABLE IF NOT EXISTS papers (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  authors TEXT DEFAULT '',
  year INTEGER,
  venue TEXT DEFAULT '',
  doi TEXT DEFAULT '',
  theme TEXT DEFAULT 'other',
  status TEXT DEFAULT 'unread',
  abstract TEXT DEFAULT '',
  keypoints TEXT DEFAULT '',
  notes TEXT DEFAULT '',
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS edges (
  id TEXT PRIMARY KEY,
  source TEXT,
  target TEXT,
  type TEXT DEFAULT 'cites',
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS notes (
  id TEXT PRIMARY KEY,
  paper_id TEXT,
  quote TEXT DEFAULT '',
  body TEXT DEFAULT '',
  kind TEXT DEFAULT 'idea',
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS journals (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT UNIQUE,
  abbr TEXT DEFAULT '',
  field TEXT DEFAULT '',
  jcr TEXT DEFAULT '—',
  cas INTEGER DEFAULT 0,
  impact REAL,
  publisher TEXT DEFAULT '',
  tier TEXT DEFAULT '',
  note TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS submissions (
  id TEXT PRIMARY KEY,
  journal TEXT,
  title TEXT,
  stage TEXT DEFAULT '准备中',
  submitted_at TEXT,
  updated_at TEXT,
  note TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS tasks (
  id TEXT PRIMARY KEY,
  title TEXT,
  type TEXT DEFAULT 'research',
  due TEXT,
  priority TEXT DEFAULT 'medium',
  done INTEGER DEFAULT 0,
  note TEXT DEFAULT '',
  feishu_task_id TEXT DEFAULT '',
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS courses (
  id TEXT PRIMARY KEY,
  name TEXT,
  teacher TEXT DEFAULT '',
  weekday INTEGER DEFAULT 1,
  start_period INTEGER DEFAULT 1,
  end_period INTEGER DEFAULT 2,
  weeks TEXT DEFAULT '1-16',
  location TEXT DEFAULT '',
  kind TEXT DEFAULT '专业课'
);
CREATE TABLE IF NOT EXISTS grades (
  id TEXT PRIMARY KEY,
  name TEXT,
  credit REAL DEFAULT 0,
  score REAL DEFAULT 0,
  included INTEGER DEFAULT 1,
  term TEXT DEFAULT '研一上'
);
CREATE TABLE IF NOT EXISTS jobs (
  id TEXT PRIMARY KEY,
  company TEXT,
  title TEXT,
  jd TEXT DEFAULT '',
  status TEXT DEFAULT '感兴趣',
  match REAL DEFAULT 0,
  note TEXT DEFAULT '',
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS interviews (
  id TEXT PRIMARY KEY,
  question TEXT,
  category TEXT DEFAULT '行为',
  answer TEXT,
  score REAL DEFAULT 0,
  detail TEXT DEFAULT '{}',
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS feishu_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  action TEXT,
  ok INTEGER,
  detail TEXT,
  created_at TEXT
);
"""


def now():
    return dt.datetime.now().isoformat(timespec="seconds")


def uid(prefix="id"):
    return prefix + "_" + uuid.uuid4().hex[:12]


def conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    c = sqlite3.connect(DB_PATH, timeout=10)
    c.row_factory = sqlite3.Row
    return c


def init():
    with conn() as c:
        c.executescript(SCHEMA)
        seed(c)


def rows(sql, args=()):
    with conn() as c:
        return [dict(r) for r in c.execute(sql, args).fetchall()]


def one(sql, args=()):
    with conn() as c:
        r = c.execute(sql, args).fetchone()
        return dict(r) if r else None


def run(sql, args=()):
    with conn() as c:
        cur = c.execute(sql, args)
        c.commit()
        return cur.lastrowid


def get_setting(key, default=""):
    r = one("SELECT value FROM settings WHERE key=?", (key,))
    return r["value"] if r else default


def set_setting(key, value):
    run("INSERT INTO settings (key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, str(value)))


def seed(c):
    if c.execute("SELECT COUNT(*) FROM papers").fetchone()[0]:
        return
    t = now()
    papers = [
        ("p001", "Attention Is All You Need", "Vaswani A., Shazeer N., Parmar N., et al.", 2017,
         "NeurIPS", "10.48550/arXiv.1706.03762", "llm", "done",
         "提出完全基于注意力机制的 Transformer 架构，摒弃循环与卷积结构，在机器翻译任务上取得更好质量与更高并行效率。",
         "多头自注意力替代 RNN/CNN\n位置编码保留序列顺序\n并行训练显著提升效率",
         "后续大模型的技术基座，重点关注注意力变体与长上下文扩展。"),
        ("p002", "BERT: Pre-training of Deep Bidirectional Transformers", "Devlin J., Chang M.W., Lee K., et al.", 2019,
         "NAACL", "10.18653/v1/N19-1423", "llm", "done",
         "提出双向 Transformer 预训练模型 BERT，通过掩码语言模型学习深层双向表征，在 11 项 NLP 任务上刷新记录。",
         "MLM 预训练获得双向上下文\n预训练-微调范式确立\n通用表征可迁移至多任务",
         "与 GPT 路线的对比，是写综述时的关键脉络节点。"),
        ("p003", "Language Models are Few-Shot Learners", "Brown T.B., Mann B., Ryder N., et al.", 2020,
         "NeurIPS", "10.48550/arXiv.2005.14165", "llm", "done",
         "展示 1750 亿参数 GPT-3 无需梯度更新，仅通过上下文示例即可完成少样本任务，揭示规模带来的能力变化。",
         "in-context learning 无需微调\n规模扩大带来能力跃迁\n提示工程成为新方向",
         "注意：涌现能力是否被夸大仍存在争议，与 p006 构成反驳关系。"),
        ("p004", "Retrieval-Augmented Generation for Knowledge-Intensive NLP", "Lewis P., Perez E., Piktus A., et al.", 2020,
         "NeurIPS", "10.48550/arXiv.2005.11401", "rag", "done",
         "将参数化生成模型与非参数化向量索引结合，提出 RAG 框架，缓解模型知识陈旧与幻觉问题。",
         "参数记忆 + 非参数检索双通道\n可溯源、可更新知识\n知识密集型任务的新范式",
         "可作为「检索增强」方向综述的核心锚点。"),
        ("p005", "Dense Passage Retrieval for Open-Domain Question Answering", "Karpukhin V., Oguz B., Min S., et al.", 2020,
         "EMNLP", "10.18653/v1/2020.emnlp-main.550", "rag", "reading",
         "用双编码器学习稠密向量表示进行段落检索，相比 BM25 显著提升开放域问答的检索召回率。",
         "双塔稠密检索替代稀疏匹配\n负样本采样影响很大\n检索质量决定下游上限",
         "和 p004 配合读：RAG 检索器选型的依据。"),
        ("p006", "Are Emergent Abilities of Large Language Models a Mirage?", "Schaeffer R., Miranda B., Koyejo S.", 2023,
         "NeurIPS", "10.48550/arXiv.2304.15004", "eval", "unread",
         "论证所谓「涌现能力」可能是指标选择造成的假象，改用连续指标后能力增长呈平滑趋势。",
         "不连续指标制造涌现假象\n连续指标下增长平滑\n对能力评估方法论提出质疑",
         "与 p003 构成关键「结论反驳」关系，综述必引。"),
        ("p007", "Lost in the Middle: How Language Models Use Long Contexts", "Liu N.F., Lin K., Hewitt J., et al.", 2023,
         "TACL", "10.1162/tacl_a_00571", "eval", "reading",
         "发现语言模型对长上下文中不同位置信息的利用呈 U 型曲线，中部信息容易被忽略。",
         "位置影响信息利用率\n存在「中部丢失」现象\n检索重排可缓解",
         "影响长文本输入顺序与检索结果重排的设计。"),
        ("p008", "GraphRAG: Structured Retrieval for Knowledge Graph Question Answering", "Edge D., Trinh H., Cheng N., et al.", 2024,
         "arXiv preprint", "10.48550/arXiv.2404.16130", "kg", "reading",
         "利用知识图谱构建社区摘要并进行分层检索，在全局性问题的问答上优于传统向量 RAG。",
         "社区摘要支持全局查询\n图结构与向量检索互补\n适合跨文档综合问题",
         "与本工作台的文献逻辑网络思路相近，可借鉴其分层检索。"),
        ("p009", "A Survey of Large Language Models for Knowledge Graphs", "Pan S., Luo Y., Wang L., et al.", 2024,
         "IEEE TKDE", "10.1109/TKDE.2024.3381768", "kg", "unread",
         "综述大模型与知识图谱双向赋能的研究：LLM 辅助图谱构建、图谱增强推理与二者协同。",
         "双向赋能框架\n构建、补全、问答三大场景\n幻觉与可解释性仍待解决",
         "写作时可作为最新综述锚点，注意其分类维度。"),
        ("p010", "Chain-of-Thought Prompting Elicits Reasoning in LLMs", "Wei J., Wang X., Schuurmans D., et al.", 2022,
         "NeurIPS", "10.48550/arXiv.2201.11903", "eval", "done",
         "通过少样本思维链示例激发大模型逐步推理能力，在算术、常识与符号推理任务上大幅提升表现。",
         "中间推理步骤是关键\n规模达到阈值后才出现效果\n无需微调即可提升",
         "与 p003 同属「提示激发能力」主线。"),
    ]
    for p in papers:
        c.execute("""INSERT INTO papers (id,title,authors,year,venue,doi,theme,status,abstract,keypoints,notes,created_at)
                     VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""", p + (t,))

    edges = [
        ("e01", "p001", "p002", "basis"), ("e02", "p001", "p003", "basis"),
        ("e03", "p002", "p004", "extends"), ("e04", "p005", "p004", "basis"),
        ("e05", "p004", "p008", "extends"), ("e06", "p003", "p006", "contradicts"),
        ("e07", "p010", "p006", "contradicts"), ("e08", "p007", "p008", "compares"),
        ("e09", "p008", "p009", "compares"), ("e10", "p001", "p007", "cites"),
    ]
    for e in edges:
        c.execute("INSERT INTO edges (id,source,target,type,created_at) VALUES (?,?,?,?,?)", e + (t,))

    journals = [
        ("Nature", "Nature", "综合", "Q1", 1, 50.5, "Springer Nature", ""),
        ("Science", "Science", "综合", "Q1", 1, 44.7, "AAAS", ""),
        ("Cell", "Cell", "生命科学", "Q1", 1, 45.5, "Elsevier", ""),
        ("IEEE Transactions on Pattern Analysis and Machine Intelligence", "IEEE TPAMI", "计算机", "Q1", 1, 23.6, "IEEE", ""),
        ("Journal of Machine Learning Research", "JMLR", "计算机", "Q1", 1, 4.3, "MIT Press", ""),
        ("IEEE Transactions on Knowledge and Data Engineering", "IEEE TKDE", "计算机", "Q1", 1, 8.9, "IEEE", ""),
        ("ACM Computing Surveys", "ACM CSUR", "计算机", "Q1", 1, 23.8, "ACM", ""),
        ("Artificial Intelligence", "AIJ", "计算机", "Q1", 1, 5.1, "Elsevier", ""),
        ("Knowledge-Based Systems", "KBS", "计算机", "Q1", 2, 7.2, "Elsevier", ""),
        ("Expert Systems with Applications", "ESWA", "计算机", "Q1", 2, 7.5, "Elsevier", ""),
        ("Information Processing & Management", "IPM", "计算机", "Q1", 2, 6.2, "Elsevier", ""),
        ("IEEE Transactions on Neural Networks and Learning Systems", "IEEE TNNLS", "计算机", "Q1", 1, 10.4, "IEEE", ""),
        ("Pattern Recognition", "PR", "计算机", "Q1", 2, 7.5, "Elsevier", ""),
        ("Transactions of the Association for Computational Linguistics", "TACL", "计算机", "Q1", 2, 6.3, "ACL", ""),
        ("Computational Linguistics", "CL", "计算机", "Q1", 2, 3.8, "MIT Press", ""),
        ("Data Mining and Knowledge Discovery", "DMKD", "计算机", "Q1", 2, 4.4, "Springer", ""),
        ("Applied Soft Computing", "ASC", "计算机", "Q1", 2, 7.2, "Elsevier", ""),
        ("Future Generation Computer Systems", "FGCS", "计算机", "Q1", 2, 6.2, "Elsevier", ""),
        ("Journal of Systems and Software", "JSS", "计算机", "Q1", 2, 4.1, "Elsevier", ""),
        ("Science Advances", "Sci Adv", "综合", "Q1", 1, 11.7, "AAAS", ""),
        ("PNAS", "PNAS", "综合", "Q1", 1, 9.4, "National Academy of Sciences", ""),
        ("Physical Review Letters", "PRL", "物理", "Q1", 1, 8.1, "APS", ""),
        ("Journal of the American Chemical Society", "JACS", "化学", "Q1", 1, 14.4, "ACS", ""),
        ("Angewandte Chemie", "Angew Chem", "化学", "Q1", 1, 16.1, "Wiley", ""),
        ("The Lancet", "Lancet", "医学", "Q1", 1, 98.4, "Elsevier", ""),
        ("Nature Medicine", "Nat Med", "医学", "Q1", 1, 58.7, "Springer Nature", ""),
        ("IEEE Transactions on Medical Imaging", "IEEE TMI", "医学", "Q1", 1, 10.6, "IEEE", ""),
        ("Medical Image Analysis", "MedIA", "医学", "Q1", 1, 10.7, "Elsevier", ""),
        ("The American Economic Review", "AER", "经济", "Q1", 1, 7.6, "AEA", ""),
        ("Management Science", "Man Sci", "管理", "Q1", 1, 4.5, "INFORMS", ""),
        ("Academy of Management Journal", "AMJ", "管理", "Q1", 1, 8.5, "Academy of Management", ""),
        ("Computers & Education", "C&E", "教育", "Q1", 1, 8.9, "Elsevier", ""),
        ("British Journal of Educational Technology", "BJET", "教育", "Q1", 2, 8.1, "Wiley", ""),
        ("Social Science & Medicine", "SSM", "社科", "Q1", 2, 4.9, "Elsevier", ""),
        ("arXiv preprint", "arXiv", "预印本", "—", 0, None, "arXiv", ""),
        ("Conference on Neural Information Processing Systems", "NeurIPS", "计算机", "—", 0, None, "NeurIPS Foundation", "CCF-A"),
        ("International Conference on Learning Representations", "ICLR", "计算机", "—", 0, None, "ICLR", "CCF-A"),
        ("International Conference on Machine Learning", "ICML", "计算机", "—", 0, None, "ICML", "CCF-A"),
        ("IEEE/CVF Conference on Computer Vision and Pattern Recognition", "CVPR", "计算机", "—", 0, None, "IEEE/CVF", "CCF-A"),
        ("Annual Meeting of the Association for Computational Linguistics", "ACL", "计算机", "—", 0, None, "ACL", "CCF-A"),
        ("Conference on Empirical Methods in Natural Language Processing", "EMNLP", "计算机", "—", 0, None, "ACL", "CCF-B"),
        ("AAAI Conference on Artificial Intelligence", "AAAI", "计算机", "—", 0, None, "AAAI", "CCF-A"),
        ("ACM SIGKDD Conference on Knowledge Discovery and Data Mining", "KDD", "计算机", "—", 0, None, "ACM", "CCF-A"),
        ("International ACM SIGIR Conference on Research and Development in Information Retrieval", "SIGIR", "计算机", "—", 0, None, "ACM", "CCF-A"),
        ("International World Wide Web Conference", "WWW", "计算机", "—", 0, None, "ACM", "CCF-A"),
    ]
    for j in journals:
        c.execute("""INSERT OR IGNORE INTO journals (name,abbr,field,jcr,cas,impact,publisher,tier)
                     VALUES (?,?,?,?,?,?,?,?)""", j)

    today = dt.date.today()

    def d(offset):
        return (today + dt.timedelta(days=offset)).isoformat()

    tasks = [
        ("t001", "组会汇报：本周实验进展与下周计划", "meeting", d(1), "high", 0, "准备三页：做了什么 / 卡在哪 / 下周计划"),
        ("t002", "完成综述初稿的 Related Work 部分", "writing", d(4), "high", 0, "先写烂初稿，再改逻辑"),
        ("t003", "复现 GraphRAG 的检索实验", "experiment", d(6), "medium", 0, "记录随机种子与环境版本"),
        ("t004", "整理 10 篇核心文献的关键点", "research", d(2), "medium", 0, "用文献库的智能分析补全"),
        ("t005", "给导师发周报（现状-卡点-方案）", "meeting", d(0), "high", 1, "周报模板见心理支持中的导学沟通"),
        ("t006", "修改简历并投递 3 个实习岗位", "career", d(5), "medium", 0, "在求职面试模块做匹配分析"),
    ]
    for x in tasks:
        c.execute("""INSERT INTO tasks (id,title,type,due,priority,done,note,created_at)
                     VALUES (?,?,?,?,?,?,?,?)""", x + (t,))

    courses = [
        ("c001", "高级机器学习", "陈老师", 1, 1, 2, "1-16", "理科楼 A302", "专业课"),
        ("c002", "学术英语写作", "Linda", 2, 3, 4, "1-8", "外语楼 B105", "公共课"),
        ("c003", "研究方法与伦理", "王老师", 3, 1, 2, "1-12", "文科楼 201", "公共课"),
        ("c004", "专业前沿讲座", "多位教师", 4, 5, 6, "3-14", "报告厅", "讲座"),
        ("c005", "组会 / 课题讨论", "导师", 5, 3, 4, "1-18", "实验室会议室", "组会"),
    ]
    for x in courses:
        c.execute("""INSERT INTO courses (id,name,teacher,weekday,start_period,end_period,weeks,location,kind)
                     VALUES (?,?,?,?,?,?,?,?,?)""", x)

    grades = [
        ("g001", "高级机器学习", 3, 92, 1, "研一上"),
        ("g002", "学术英语写作", 2, 88, 1, "研一上"),
        ("g003", "研究方法与伦理", 2, 90, 1, "研一上"),
        ("g004", "数据挖掘", 3, 85, 1, "研一上"),
        ("g005", "专业前沿讲座", 1, 95, 0, "研一上"),
        ("g006", "算法设计", 3, 89, 1, "研一下"),
    ]
    for x in grades:
        c.execute("INSERT INTO grades (id,name,credit,score,included,term) VALUES (?,?,?,?,?,?)", x)

    jobs = [
        ("j001", "字节跳动", "AI 算法实习生（LLM 方向）",
         "负责大语言模型在搜索与推荐场景的应用；要求熟悉 Python/PyTorch，了解 Transformer、RAG、微调与评测；有论文或竞赛经历优先；每周到岗 4 天，实习 6 个月。",
         "已投递", 0, "重点补 RAG 评测与工程落地"),
        ("j002", "华为", "机器学习研究工程师",
         "从事预训练模型、知识图谱与推理优化研究；要求扎实的机器学习基础，熟悉 PyTorch，具备独立开展实验与论文写作能力；有顶会论文优先。",
         "感兴趣", 0, "准备一页研究总结"),
        ("j003", "某高校实验室", "科研助理 / 博士预备",
         "参与国家自然科学基金项目，负责文献综述、实验设计与论文撰写；要求有较强的英文读写能力，熟悉数据分析与实验方法。",
         "面试中", 0, "整理研究计划与代表作"),
    ]
    for x in jobs:
        c.execute("""INSERT INTO jobs (id,company,title,jd,status,match,note,created_at)
                     VALUES (?,?,?,?,?,?,?,?)""", x + (t,))

    subs = [
        ("s001", "IEEE TKDE", "Graph-Augmented Retrieval for Long-Context QA", "外审", d(-21), d(-7),
         "一审预计 3 个月，关注审稿系统状态"),
        ("s002", "ACM Computing Surveys", "A Survey of LLM-Augmented Knowledge Graphs", "准备中", "", d(-2),
         "综述提纲已完成 60%，需补 2024 年以后工作"),
    ]
    for x in subs:
        c.execute("""INSERT INTO submissions (id,journal,title,stage,submitted_at,updated_at,note)
                     VALUES (?,?,?,?,?,?,?)""", x)

    c.execute("INSERT OR IGNORE INTO settings (key,value) VALUES ('profile_name','研究生')")
    c.execute("INSERT OR IGNORE INTO settings (key,value) VALUES ('profile_school','')")
    c.execute("INSERT OR IGNORE INTO settings (key,value) VALUES ('profile_major','计算机 / 人工智能')")
    c.execute("INSERT OR IGNORE INTO settings (key,value) VALUES ('resume_text','')")
