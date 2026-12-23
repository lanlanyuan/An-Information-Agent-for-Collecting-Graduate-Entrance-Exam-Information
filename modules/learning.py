# -*- coding: utf-8 -*-
"""AI 学习与开发者社区：学习路线、社区入口、GitHub 公开指标排行、TRAE 专区。

数据原则（对应“结论必须溯源”）：
- 排行只用 GitHub 公开 API 的 stars / forks 字段，可复核，并返回抓取时间；
- 抓不到实时数据时标注“缓存/未获取”，绝不用估计值填充；
- 社区入口只给官网链接，不编造活跃度、排名；
- 产品信息引用 TRAE 官方文档，链接随条目一起返回。
"""
import concurrent.futures
import datetime as dt
import json
import os
import sqlite3
import urllib.request

from . import net

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(BASE, "data", "github_cache.json")
CACHE_TTL = 6 * 3600

NOTICE = (
    "排名只使用 GitHub 公开 API 的 stars / forks 字段，可逐条点击原始仓库复核，并标注抓取时间；"
    "抓取失败时显示缓存并注明时间，不用估计值填充。课程、社区与产品信息均给出原始链接，"
    "细节以原页面为准——请再次自行核实。"
)

TRAE = {
    "name": "TRAE",
    "slogan": "The Real AI Engineer · 一体化 AI 开发平台",
    "intro": (
        "TRAE 是字节跳动推出的一体化 AI 开发平台，覆盖需求拆解、方案设计、编码、测试与交付。"
        "TraeCode 与 TraeWork 已合并进 TRAE：一个入口、三种客户端、同一账号同步任务。"
    ),
    "forms": [
        {"name": "桌面端 · Agent 窗口", "detail": "AI 原生工作台，可跨项目、跨环境并行编排多个 Agent 任务，除编码外也覆盖文档、数据与报告等产出。"},
        {"name": "桌面端 · IDE 窗口", "detail": "以代码编辑器为中心，支持 VS Code 插件、调试与版本控制；含 IDE 模式（精细控制）与 SOLO 模式（AI 主导规划，驱动编码、测试、预览与改动说明）。"},
        {"name": "网页端 work.trae.cn", "detail": "免安装，云端环境，适合快速或临时任务。"},
        {"name": "移动端", "detail": "任务派发中心，可向云端或自己的电脑发任务并跟踪进度；本机离线时回落到云端。"},
        {"name": "TRAE CLI 2.0", "detail": "本地终端里的编码 Agent，支持插件、Skills、MCP 与 ACP。"},
    ],
    "capabilities": [
        "插件市场：按任务安装能力包，部分插件自带 MCP Server 与 Skill，安装后授权即可被 Agent 调用。",
        "MCP 与 Skills：可接入外部工具与可复用能力模块，Skill 以 SKILL.md 定义、按需加载。",
        "模型：内置模型 + 自定义模型（API Key），支持 Auto / Max 模式与思考强度调节，具体清单以官网为准。",
        "隐私模式：开启后对话、代码与产出不用于分析或训练。",
    ],
    "for_students": [
        "课程作业与实验代码：先让 Agent 生成可运行初版，再逐轮改到能讲清每一行。",
        "文献与小论文排版：把 LaTeX 模板、参考文献规范写进项目规则，减少格式返工。",
        "数据分析脚本：让它写清洗与绘图脚本，但务必自己核对字段含义与统计口径。",
        "组会演示与开题材料：用 Agent 窗口整理提纲、生成图表草稿，再由你补上判断。",
    ],
    "links": [
        {"label": "官网 trae.cn", "url": "https://www.trae.cn/"},
        {"label": "官方文档", "url": "https://docs.trae.cn/"},
        {"label": "网页端", "url": "https://work.trae.cn/"},
        {"label": "下载中心", "url": "https://www.trae.cn/download"},
        {"label": "价格与积分", "url": "https://www.trae.cn/pricing"},
        {"label": "TRAE CLI 文档", "url": "https://docs.trae.cn/cli"},
        {"label": "插件市场文档", "url": "https://docs.trae.cn/ide_marketplace"},
        {"label": "MCP 文档", "url": "https://docs.trae.cn/ide_model-context-protocol"},
        {"label": "Skills 文档", "url": "https://docs.trae.cn/ide_skills"},
    ],
    "note": "以上为 TRAE CN 官方公开信息；国际版在产品形态、账号与计费上可能不同，请以对应官网为准。",
    "is_you": True,
}

LEARNING_TRACKS = [
    {
        "id": "base",
        "name": "第 1 段 · 数学与编程地基",
        "goal": "能把论文里的公式翻译成代码，看懂张量形状与梯度。",
        "weeks": "3–6 周",
        "items": [
            {"title": "线性代数的本质（3Blue1Brown）", "type": "视频",
             "url": "https://www.3blue1brown.com/topics/linear-algebra", "source": "3Blue1Brown 官网",
             "note": "把矩阵看成变换，后面读 attention 会轻松很多。"},
            {"title": "概率与统计（可汗学院 中文）", "type": "课程",
             "url": "https://zh.khanacademy.org/math/statistics-probability", "source": "Khan Academy",
             "note": "假设检验、置信区间是实验章节的必备。"},
            {"title": "Python 官方教程（中文）", "type": "文档",
             "url": "https://docs.python.org/zh-cn/3/tutorial/", "source": "Python 官方",
             "note": "先把虚拟环境、包管理、文件读写练熟。"},
            {"title": "PyTorch 官方教程", "type": "文档",
             "url": "https://pytorch.org/tutorials/", "source": "PyTorch 官方",
             "note": "跟着写一遍 autograd 与 DataLoader。"},
        ],
    },
    {
        "id": "ml",
        "name": "第 2 段 · 机器学习与深度学习",
        "goal": "能独立复现一个 baseline，并解释指标为什么这样变。",
        "weeks": "6–10 周",
        "items": [
            {"title": "Machine Learning Specialization（吴恩达）", "type": "课程",
             "url": "https://www.coursera.org/specializations/machine-learning-introduction", "source": "Coursera",
             "note": "节奏友好，适合作为第一门系统课。"},
            {"title": "李宏毅 · 机器学习课程", "type": "课程",
             "url": "https://speech.ee.ntu.edu.tw/~hylee/ml/2023-spring.php", "source": "台湾大学",
             "note": "中文授课，作业配套完整。"},
            {"title": "动手学深度学习（中文版）", "type": "教材",
             "url": "https://zh.d2l.ai/", "source": "D2L 官方",
             "note": "从线性回归到 Transformer，代码可直接跑。"},
            {"title": "CS231n 课程主页", "type": "课程",
             "url": "https://cs231n.stanford.edu/", "source": "Stanford",
             "note": "视觉方向打底，作业质量高。"},
        ],
    },
    {
        "id": "llm",
        "name": "第 3 段 · 大模型与 RAG",
        "goal": "能从零讲清 Transformer、检索增强、评测口径三件事。",
        "weeks": "6–12 周",
        "items": [
            {"title": "Attention Is All You Need", "type": "论文",
             "url": "https://arxiv.org/abs/1706.03762", "source": "arXiv",
             "note": "原文优先，配合一篇中文解读对照读。"},
            {"title": "Retrieval-Augmented Generation (Lewis et al., 2020)", "type": "论文",
             "url": "https://arxiv.org/abs/2005.11401", "source": "arXiv",
             "note": "RAG 的原始设定：检索器 + 生成器联合。"},
            {"title": "Hugging Face NLP Course", "type": "课程",
             "url": "https://huggingface.co/learn/nlp-course", "source": "Hugging Face",
             "note": "从 tokenizer 到微调，全流程有代码。"},
            {"title": "CS224N: NLP with Deep Learning", "type": "课程",
             "url": "https://web.stanford.edu/class/cs224n/", "source": "Stanford",
             "note": "讲清表征学习与序列模型的理论脉络。"},
            {"title": "LangChain 官方文档", "type": "文档",
             "url": "https://python.langchain.com/docs/introduction/", "source": "LangChain",
             "note": "看检索链与工具调用的工程写法，注意版本差异。"},
        ],
    },
    {
        "id": "research",
        "name": "第 4 段 · 科研落地",
        "goal": "把一次实验做成可复现、可投稿、可质疑的研究。",
        "weeks": "持续",
        "items": [
            {"title": "Papers with Code", "type": "索引",
             "url": "https://paperswithcode.com/", "source": "Papers with Code",
             "note": "按任务找 SOTA 与开源实现，顺带看评测口径。"},
            {"title": "arXiv cs.CL 最新预印本", "type": "索引",
             "url": "https://arxiv.org/list/cs.CL/recent", "source": "arXiv",
             "note": "每天刷 10 分钟标题，比追公众号可靠。"},
            {"title": "Weights & Biases 文档", "type": "工具",
             "url": "https://docs.wandb.ai/", "source": "W&B 官方",
             "note": "记录超参、曲线与产物，方便回溯。"},
            {"title": "Overleaf 学术写作", "type": "工具",
             "url": "https://www.overleaf.com/", "source": "Overleaf",
             "note": "期刊模板齐全，注意免费版协作限制。"},
        ],
    },
]

COMMUNITIES = [
    {"name": "GitHub", "kind": "ranked", "url": "https://github.com/",
     "desc": "代码托管与开源协作主阵地，AI 相关项目最集中的地方。",
     "metric": "仓库 stars / forks（本页实时抓取 GitHub 公开 API）"},
    {"name": "Hugging Face", "kind": "entry", "url": "https://huggingface.co/",
     "desc": "模型、数据集与 Space 演示的集散地，论文复现常在这里找权重。",
     "metric": "站点有公开下载/点赞数，但本页不做抓取排名，请以站内页面为准"},
    {"name": "Stack Overflow", "kind": "entry", "url": "https://stackoverflow.com/",
     "desc": "工程报错检索，英文提问质量高。",
     "metric": "站点按标签有公开统计，请以站内标签页为准"},
    {"name": "Papers with Code", "kind": "entry", "url": "https://paperswithcode.com/",
     "desc": "论文 + 代码 + 榜单三合一，找 baseline 很快。",
     "metric": "榜单由站点维护，以页面当时数据为准"},
    {"name": "掘金", "kind": "entry", "url": "https://juejin.cn/",
     "desc": "中文前端 / 后端 / AI 工程实践文章较多，适合查踩坑记录。",
     "metric": "站点有公开作者榜，此处不复制，避免过期数字"},
    {"name": "V2EX", "kind": "entry", "url": "https://www.v2ex.com/",
     "desc": "中文技术社区，讨论偏工程与职业话题。",
     "metric": "无官方总榜，本页不排名"},
    {"name": "开源中国 OSChina", "kind": "entry", "url": "https://www.oschina.net/",
     "desc": "国内开源资讯与项目库。",
     "metric": "站点有公开项目排行，以站内为准"},
    {"name": "InfoQ 中文", "kind": "entry", "url": "https://www.infoq.cn/",
     "desc": "架构与工程实践长文，适合补工程视角。",
     "metric": "无统一排行，本页不排名"},
    {"name": "机器之心", "kind": "entry", "url": "https://www.jiqizhixin.com/",
     "desc": "AI 行业与论文解读资讯，适合跟踪动态。",
     "metric": "无官方榜，本页不排名"},
    {"name": "PaperWeekly", "kind": "entry", "url": "https://www.paperweekly.site/",
     "desc": "论文笔记与解读合集，适合入门一个陌生方向。",
     "metric": "无官方榜，本页不排名"},
    {"name": "CSDN", "kind": "entry", "url": "https://www.csdn.net/",
     "desc": "中文技术文章量大，需自行判断时效与正确性。",
     "metric": "站点有公开排名，此处不复制"},
    {"name": "国家哲学社会科学文献中心", "kind": "entry", "url": "https://www.ncpssd.org/",
     "desc": "人文社科文献免费检索，非技术社区但对文科研究有用。",
     "metric": "非排行类站点"},
]

# 参与 stars 排行的公开仓库（GitHub 公开 API 可查）
REPOS = [
    {"repo": "bytedance/trae-agent", "label": "TRAE Agent（字节跳动开源智能体）", "highlight": True},
    {"repo": "microsoft/vscode", "label": "VS Code"},
    {"repo": "cline/cline", "label": "Cline（IDE 内编码 Agent）"},
    {"repo": "continuedev/continue", "label": "Continue（开源编码助手）"},
    {"repo": "All-Hands-AI/OpenHands", "label": "OpenHands"},
    {"repo": "Aider-AI/aider", "label": "Aider"},
    {"repo": "langchain-ai/langchain", "label": "LangChain"},
    {"repo": "run-llama/llama_index", "label": "LlamaIndex"},
    {"repo": "langgenius/dify", "label": "Dify"},
    {"repo": "infiniflow/ragflow", "label": "RAGFlow"},
    {"repo": "vllm-project/vllm", "label": "vLLM"},
    {"repo": "ollama/ollama", "label": "Ollama"},
    {"repo": "huggingface/transformers", "label": "Transformers"},
    {"repo": "pytorch/pytorch", "label": "PyTorch"},
    {"repo": "deepseek-ai/DeepSeek-V3", "label": "DeepSeek-V3"},
    {"repo": "QwenLM/Qwen3", "label": "Qwen3"},
]

UA = {"User-Agent": "grad-desk/1.0 (+local research workbench)", "Accept": "application/vnd.github+json"}


def _now():
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M")


def _fetch_repo(repo):
    url = "https://api.github.com/repos/" + repo
    req = urllib.request.Request(url, headers=UA)
    with net.open_url(req, timeout=8) as r:
        data = json.loads(r.read().decode("utf-8"))
    return {
        "repo": data.get("full_name") or repo,
        "stars": int(data.get("stargazers_count") or 0),
        "forks": int(data.get("forks_count") or 0),
        "issues": int(data.get("open_issues_count") or 0),
        "url": data.get("html_url") or ("https://github.com/" + repo),
        "pushed_at": (data.get("pushed_at") or "")[:10],
    }


def _read_cache():
    try:
        with open(CACHE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _write_cache(obj):
    try:
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with open(CACHE, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


def github(force=False):
    """返回 GitHub stars 排行；优先走缓存（6 小时），失败则退回旧缓存并标注。"""
    cache = _read_cache()
    if not force and cache:
        try:
            age = dt.datetime.now().timestamp() - float(cache.get("ts") or 0)
            if age < CACHE_TTL and cache.get("items"):
                return _decorate(cache, stale=False)
        except Exception:
            pass

    errors, rows = [], []
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        fut = {pool.submit(_fetch_repo, r["repo"]): r for r in REPOS}
        for f in concurrent.futures.as_completed(fut):
            cfg = fut[f]
            try:
                item = f.result()
                item["label"] = cfg.get("label") or item["repo"]
                item["highlight"] = bool(cfg.get("highlight"))
                rows.append(item)
            except Exception as e:
                errors.append("%s：%s" % (cfg["repo"], getattr(e, "code", "") or e))

    if rows:
        payload = {"ts": dt.datetime.now().timestamp(), "fetched_at": _now(),
                   "items": rows, "errors": errors, "source": "https://api.github.com"}
        _write_cache(payload)
        return _decorate(payload, stale=False)

    if cache and cache.get("items"):
        return _decorate(cache, stale=True, errors=errors or ["本次抓取失败"])
    return {"items": [], "fetched_at": "", "stale": True, "errors": errors or ["未获取到 GitHub 数据"],
            "source": "https://api.github.com", "notice": NOTICE}


def _decorate(payload, stale=False, errors=None):
    items = sorted(payload.get("items") or [], key=lambda x: -int(x.get("stars") or 0))
    for i, it in enumerate(items):
        it["rank"] = i + 1
    return {
        "items": items,
        "fetched_at": payload.get("fetched_at", ""),
        "stale": stale,
        "errors": errors or payload.get("errors") or [],
        "source": payload.get("source") or "https://api.github.com",
        "notice": NOTICE,
    }


def overview(force=False):
    return {
        "tracks": LEARNING_TRACKS,
        "communities": COMMUNITIES,
        "trae": TRAE,
        "github": github(force=force),
        "glossary": GLOSSARY,
        "glossary_notice": GLOSSARY_NOTICE,
        "notice": NOTICE,
        "as_of": dt.date.today().isoformat(),
    }


# ---------- 术语速查卡（每条都附论文/官方文档链接，可逐条核验） ----------
GLOSSARY_NOTICE = (
    "术语解释为一句话概括，链接指向论文原文或官方文档；概括会损失细节，"
    "定义与符号约定请以对应文献与教材为准。"
)

GLOSSARY = [
    {"term": "Transformer", "en": "Transformer", "tag": "模型架构",
     "def": "用自注意力替代循环结构做序列建模的架构，由编码器与解码器堆叠而成。",
     "url": "https://arxiv.org/abs/1706.03762", "source": "arXiv:1706.03762（Attention Is All You Need）"},
    {"term": "注意力机制", "en": "Attention", "tag": "模型架构",
     "def": "按相关性给输入的不同位置分配权重并加权求和；点积形式为 softmax(QKᵀ/√d)V。",
     "url": "https://arxiv.org/abs/1706.03762", "source": "arXiv:1706.03762"},
    {"term": "自注意力", "en": "Self-Attention", "tag": "模型架构",
     "def": "同一个序列内部两两计算注意力，用来捕捉长距离依赖。",
     "url": "https://arxiv.org/abs/1706.03762", "source": "arXiv:1706.03762"},
    {"term": "BERT", "en": "BERT", "tag": "预训练模型",
     "def": "只保留 Transformer 编码器，用掩码语言模型与下一句预测做双向预训练。",
     "url": "https://arxiv.org/abs/1810.04805", "source": "arXiv:1810.04805"},
    {"term": "预训练", "en": "Pre-training", "tag": "训练流程",
     "def": "先在大规模无标注语料上用自监督目标训练通用表示，再迁移到下游任务。",
     "url": "https://arxiv.org/abs/1810.04805", "source": "arXiv:1810.04805"},
    {"term": "微调", "en": "Fine-tuning", "tag": "训练流程",
     "def": "在预训练权重基础上，用任务数据继续训练（全参数或部分参数）。",
     "url": "https://arxiv.org/abs/1801.06146", "source": "arXiv:1801.06146（ULMFiT）"},
    {"term": "LoRA", "en": "Low-Rank Adaptation", "tag": "训练流程",
     "def": "冻结原权重，只训练低秩旁路矩阵，用很少的可训练参数完成适配。",
     "url": "https://arxiv.org/abs/2106.09685", "source": "arXiv:2106.09685"},
    {"term": "RAG", "en": "Retrieval-Augmented Generation", "tag": "检索增强",
     "def": "先检索外部文档，再把检索到的段落作为条件交给生成模型作答。",
     "url": "https://arxiv.org/abs/2005.11401", "source": "arXiv:2005.11401"},
    {"term": "稠密检索", "en": "Dense Retrieval", "tag": "检索增强",
     "def": "把问题与文档编码为向量，用内积或余弦相似度召回，而非字面匹配。",
     "url": "https://arxiv.org/abs/2004.04906", "source": "arXiv:2004.04906（DPR）"},
    {"term": "BM25", "en": "BM25", "tag": "检索增强",
     "def": "基于词频、逆文档频率与文档长度归一化的经典检索打分函数。",
     "url": "https://www.elastic.co/guide/en/elasticsearch/reference/current/index-modules-similarity.html", "source": "Elasticsearch 官方文档（BM25 相似度）"},
    {"term": "嵌入向量", "en": "Embedding", "tag": "检索增强",
     "def": "把文本映射为固定维度的稠密向量，使语义相近的文本距离更近。",
     "url": "https://arxiv.org/abs/1908.10084", "source": "arXiv:1908.10084（Sentence-BERT）"},
    {"term": "幻觉", "en": "Hallucination", "tag": "风险",
     "def": "模型输出看似合理，但与输入或事实不一致、无法溯源的内容。",
     "url": "https://arxiv.org/abs/2311.05232", "source": "arXiv:2311.05232（幻觉综述）"},
    {"term": "对齐", "en": "Alignment", "tag": "训练流程",
     "def": "让模型行为符合人类意图与偏好，常用人类反馈数据做训练。",
     "url": "https://arxiv.org/abs/2203.02155", "source": "arXiv:2203.02155（InstructGPT）"},
    {"term": "RLHF", "en": "RLHF", "tag": "训练流程",
     "def": "先用人类偏好比较训练奖励模型，再用强化学习优化策略模型。",
     "url": "https://arxiv.org/abs/2203.02155", "source": "arXiv:2203.02155"},
    {"term": "思维链", "en": "Chain-of-Thought", "tag": "提示",
     "def": "在提示中要求模型显式写出中间推理步骤，再给出结论。",
     "url": "https://arxiv.org/abs/2201.11903", "source": "arXiv:2201.11903"},
    {"term": "过拟合", "en": "Overfitting", "tag": "机器学习基础",
     "def": "模型把训练集的噪声也学了进去，训练集表现好而新数据表现差。",
     "url": "https://zh.d2l.ai/chapter_multilayer-perceptrons/underfit-overfit.html", "source": "《动手学深度学习》中文版"},
    {"term": "交叉验证", "en": "Cross-validation", "tag": "机器学习基础",
     "def": "把数据切成多份轮流做验证集，用多次结果的平均估计泛化性能。",
     "url": "https://scikit-learn.org/stable/glossary.html#term-cross-validation", "source": "scikit-learn 术语表"},
    {"term": "正则化", "en": "Regularization", "tag": "机器学习基础",
     "def": "在目标函数中加入对参数大小的惩罚（如 L2），抑制模型过度拟合训练数据。",
     "url": "https://scikit-learn.org/stable/modules/linear_model.html#ridge-regression", "source": "scikit-learn 官方文档（岭回归）"},
    {"term": "反向传播", "en": "Backpropagation", "tag": "机器学习基础",
     "def": "按链式法则从输出层向前逐层计算损失对参数的梯度。",
     "url": "https://zh.d2l.ai/chapter_multilayer-perceptrons/backprop.html", "source": "《动手学深度学习》中文版"},
    {"term": "梯度下降", "en": "Gradient Descent", "tag": "机器学习基础",
     "def": "沿损失函数负梯度方向按学习率迭代更新参数。",
     "url": "https://pytorch.org/tutorials/beginner/basics/optimization_tutorial.html", "source": "PyTorch 官方教程"},
    {"term": "Softmax", "en": "Softmax", "tag": "机器学习基础",
     "def": "把一组实数指数归一化成和为 1 的概率分布。",
     "url": "https://zh.d2l.ai/chapter_linear-networks/softmax-regression.html", "source": "《动手学深度学习》中文版"},
    {"term": "Dropout", "en": "Dropout", "tag": "机器学习基础",
     "def": "训练时按概率随机丢弃神经元，减少特征间的相互依赖以缓解过拟合。",
     "url": "https://zh.d2l.ai/chapter_multilayer-perceptrons/dropout.html", "source": "《动手学深度学习》中文版"},
    {"term": "假设检验", "en": "Hypothesis Testing", "tag": "研究方法",
     "def": "先设定原假设，再用样本统计量判断数据是否足以拒绝它。",
     "url": "https://www.itl.nist.gov/div898/handbook/prc/section1/prc13.htm", "source": "NIST/SEMATECH 统计手册"},
    {"term": "p 值", "en": "p-value", "tag": "研究方法",
     "def": "在原假设成立的前提下，观察到当前或更极端结果的概率；它不是“假设为真的概率”。",
     "url": "https://www.itl.nist.gov/div898/handbook/prc/section1/prc131.htm", "source": "NIST/SEMATECH 统计手册"},
    {"term": "置信区间", "en": "Confidence Interval", "tag": "研究方法",
     "def": "用样本估计出的一个区间，重复抽样下约有一定比例的区间会覆盖真值。",
     "url": "https://www.itl.nist.gov/div898/handbook/eda/section3/eda352.htm", "source": "NIST/SEMATECH 统计手册"},
    {"term": "效应量", "en": "Effect Size", "tag": "研究方法",
     "def": "衡量差异或关联强弱的指标（如 Cohen's d），与显著性互补。",
     "url": "https://www.itl.nist.gov/div898/handbook/eda/section3/eda35.htm", "source": "NIST/SEMATECH 统计手册"},
    {"term": "信度", "en": "Reliability", "tag": "研究方法",
     "def": "测量结果的一致性与稳定性，常用 Cronbach's α 或重测信度衡量。",
     "url": "https://www.cosmin.nl/", "source": "COSMIN 官网（测量属性研究规范）"},
    {"term": "元分析", "en": "Meta-analysis", "tag": "研究方法",
     "def": "按统一标准汇总多项独立研究的效应量，并评估异质性与发表偏倚。",
     "url": "https://www.prisma-statement.org/", "source": "PRISMA 官方声明"},
    {"term": "可复现性", "en": "Reproducibility", "tag": "开放科学",
     "def": "用相同数据与代码能得到相同结果；需要公开数据、代码与环境版本。",
     "url": "https://the-turing-way.netlify.app/reproducible-research/reproducible-research", "source": "The Turing Way 官方指南"},
]

GLOSSARY_BY_TERM = dict((g["term"], g) for g in GLOSSARY)


# ---------- 资源级学习进度（本机 SQLite，与教材库共用 data/lab.db） ----------
DB = os.path.join(BASE, "data", "lab.db")

PROGRESS_SCHEMA = """
CREATE TABLE IF NOT EXISTS learn_progress (
  item_key TEXT PRIMARY KEY,
  track_id TEXT DEFAULT '', title TEXT DEFAULT '', url TEXT DEFAULT '',
  done INTEGER DEFAULT 0, note TEXT DEFAULT '', updated_at TEXT
);
"""

PROGRESS_NOTICE = (
    "勾选与笔记只存在本机 data/lab.db，不上传、不参与任何评分；"
    "“学完”由你自己判断，系统不会自动打勾。"
)


def _conn():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    c = sqlite3.connect(DB, timeout=10)
    c.row_factory = sqlite3.Row
    c.executescript(PROGRESS_SCHEMA)
    return c


def _items():
    out = []
    for t in LEARNING_TRACKS:
        for it in t["items"]:
            out.append({"key": t["id"] + "::" + it["title"], "track_id": t["id"],
                        "track": t["name"], "title": it["title"], "url": it["url"],
                        "type": it["type"], "source": it["source"]})
    return out


def progress():
    with _conn() as c:
        state = dict((r["item_key"], dict(r)) for r in c.execute("SELECT * FROM learn_progress"))
    items = _items()
    tracks = []
    for t in LEARNING_TRACKS:
        keys = [x["key"] for x in items if x["track_id"] == t["id"]]
        done = sum(1 for k in keys if (state.get(k) or {}).get("done"))
        tracks.append({"id": t["id"], "name": t["name"], "total": len(keys), "done": done,
                       "pct": int(round(done * 100.0 / len(keys))) if keys else 0})
    done_all = sum(1 for x in items if (state.get(x["key"]) or {}).get("done"))
    return {"state": state, "tracks": tracks,
            "overall": {"total": len(items), "done": done_all},
            "notice": PROGRESS_NOTICE}


def set_progress(item_key, done=None, note=None):
    key = (item_key or "").strip()
    src = next((x for x in _items() if x["key"] == key), None)
    if not src:
        raise ValueError("未知的学习资源")
    with _conn() as c:
        row = c.execute("SELECT * FROM learn_progress WHERE item_key=?", (key,)).fetchone()
        if not row:
            c.execute("""INSERT INTO learn_progress (item_key,track_id,title,url,done,note,updated_at)
                         VALUES (?,?,?,?,?,?,?)""",
                      (key, src["track_id"], src["title"], src["url"],
                       1 if done else 0, (note or "").strip()[:1000], _now()))
        else:
            if done is not None:
                c.execute("UPDATE learn_progress SET done=?, updated_at=? WHERE item_key=?",
                          (1 if done else 0, _now(), key))
            if note is not None:
                c.execute("UPDATE learn_progress SET note=?, updated_at=? WHERE item_key=?",
                          ((note or "").strip()[:1000], _now(), key))
    return progress()
