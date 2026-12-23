# -*- coding: utf-8 -*-
"""求职支持：简历-岗位匹配、STAR 面试评分与题库。规则驱动。"""
import re

SKILLS = {
    "Python": ["python"], "Java": ["java"], "C++": ["c++", "cpp"], "Go": ["golang", "go 语言"],
    "JavaScript": ["javascript", "js", "typescript", "ts"],
    "SQL": ["sql", "mysql", "postgres"],
    "PyTorch": ["pytorch", "torch"], "TensorFlow": ["tensorflow"],
    "机器学习": ["机器学习", "machine learning", "ml"], "深度学习": ["深度学习", "deep learning"],
    "大语言模型": ["大语言模型", "大模型", "llm", "gpt", "llama", "qwen"],
    "Transformer": ["transformer", "attention", "注意力机制"],
    "RAG": ["rag", "检索增强", "retrieval augmented"],
    "知识图谱": ["知识图谱", "knowledge graph", "neo4j"],
    "多模态": ["多模态", "multimodal", "vision-language", "vlm"],
    "强化学习": ["强化学习", "reinforcement learning", "rlhf"],
    "自然语言处理": ["nlp", "自然语言处理", "文本挖掘"],
    "计算机视觉": ["计算机视觉", "cv", "图像识别", "目标检测"],
    "数据分析": ["数据分析", "data analysis", "可视化", "tableau"],
    "Pandas/NumPy": ["pandas", "numpy", "scipy"],
    "Spark": ["spark", "hadoop", "hive", "flink"],
    "统计建模": ["统计", "回归", "因果推断", "假设检验", "ab 测试", "a/b"],
    "实验设计": ["实验设计", "对照实验", "消融", "ablation", "benchmark"],
    "论文写作": ["论文", "paper", "投稿", "发表", "publication"],
    "文献综述": ["文献综述", "survey", "review", "related work"],
    "学术英语": ["学术英语", "英文写作", "english writing", "雅思", "托福"],
    "LaTeX": ["latex", "overleaf"],
    "Docker": ["docker", "容器"], "Kubernetes": ["kubernetes", "k8s"],
    "Git": ["git", "github", "gitlab"], "Linux": ["linux", "shell", "bash"],
    "云原生": ["云原生", "cloud", "aws", "阿里云", "腾讯云"],
    "项目管理": ["项目管理", "project management", "敏捷", "scrum"],
    "团队协作": ["团队协作", "跨部门", "协同", "合作"],
    "沟通表达": ["沟通", "汇报", "演讲", "presentation"],
}

SECTIONS = {
    "教育背景": ["教育", "学校", "本科", "硕士", "博士", "gpa", "专业"],
    "项目经历": ["项目", "project", "课题"],
    "实习/工作": ["实习", "工作", "intern", "在职"],
    "科研成果": ["论文", "专利", "paper", "publication", "会议", "期刊"],
    "技能": ["技能", "skill", "熟练", "掌握"],
    "荣誉": ["奖学金", "荣誉", "竞赛", "获奖", "award"],
}


def _low(s):
    return (s or "").lower()


def find_skills(text):
    low = _low(text)
    found = []
    for name, aliases in SKILLS.items():
        if any(a.lower() in low for a in aliases):
            found.append(name)
    return found


def match_resume(resume, jd):
    resume = resume or ""
    jd = jd or ""
    r_skills = set(find_skills(resume))
    j_skills = set(find_skills(jd))
    matched = sorted(j_skills & r_skills)
    missing = sorted(j_skills - r_skills)
    extra = sorted(r_skills - j_skills)
    coverage = (len(matched) / len(j_skills)) if j_skills else 0.0

    # 非技能关键词重合
    from modules.literature import keywords
    r_kw = {x.lower() for x in keywords(resume, 30)}
    j_kw = {x.lower() for x in keywords(jd, 30)}
    kw_cov = (len(r_kw & j_kw) / len(j_kw)) if j_kw else 0.0

    present = [k for k, words in SECTIONS.items() if any(w in _low(resume) for w in words)]
    structure = min(1.0, len(present) / 4.0)
    length_score = 1.0 if 400 <= len(resume) <= 2500 else (0.6 if 200 <= len(resume) < 400 else 0.3)

    score = round(100 * (0.55 * coverage + 0.15 * kw_cov + 0.15 * structure + 0.15 * length_score))
    suggestions = []
    if missing:
        suggestions.append("岗位明确要求但你简历里没体现：" + "、".join(missing[:6]) +
                           "。建议在项目或课程经历中补一条可验证的成果。")
    if not any("结果" in s or re.search(r"\d+%|\d+ ", s) for s in [resume]):
        suggestions.append("经历描述缺少量化结果。把「参与了」改成「做了什么 + 指标变化多少」。")
    weak = [k for k in ("项目经历", "科研成果", "实习/工作") if k not in present]
    if weak:
        suggestions.append("简历结构缺少：" + "、".join(weak) + "。研究生求职建议突出项目与科研成果。")
    if len(resume) < 400:
        suggestions.append("简历内容偏短（少于 400 字），可能信息量不足；建议补充项目细节与技术栈。")
    if len(resume) > 3000:
        suggestions.append("简历偏长，建议压缩到 1 页（应届/实习）或 2 页（有多年经历）。")
    if extra:
        suggestions.append("可强化与岗位相关的既有优势：" + "、".join(extra[:5]) + "。")
    if not suggestions:
        suggestions.append("整体匹配度不错。建议针对岗位 JD 调整项目顺序，把最相关的放前面。")
    return {
        "score": max(0, min(100, score)),
        "coverage": round(coverage, 3),
        "keyword_coverage": round(kw_cov, 3),
        "matched": matched, "missing": missing, "extra": extra,
        "sections": present,
        "jd_skills": sorted(j_skills),
        "suggestions": suggestions,
    }


# ---------------- STAR 面试评分 ----------------
ACTION_WORDS = ["负责", "主导", "设计", "实现", "搭建", "优化", "推动", "协调", "分析", "验证",
                "落地", "复现", "改进", "提出", "完成", "排查", "迁移", "部署"]
SITUATION_WORDS = ["当时", "背景", "项目", "团队", "面临", "目标", "任务是", "问题", "挑战", "场景"]
RESULT_WORDS = ["结果", "最终", "提升", "降低", "达到", "节省", "增长", "上线", "录用", "获奖", "按期"]


def star_score(question, answer):
    answer = (answer or "").strip()
    if not answer:
        return {"score": 0, "dimensions": [], "feedback": ["请先写下你的回答。"], "ready": False}
    n = len(answer)
    has_s = any(w in answer for w in SITUATION_WORDS)
    has_a = sum(1 for w in ACTION_WORDS if w in answer) >= 2
    nums = len(re.findall(r"\d+(?:\.\d+)?\s*(?:%|倍|个|人|天|周|月|万|千|次|篇|分)?", answer))
    has_r = any(w in answer for w in RESULT_WORDS) or nums >= 2
    structure = 1.0 if 150 <= n <= 800 else (0.6 if 80 <= n < 150 else 0.3)
    from modules.literature import keywords
    q_kw = {x.lower() for x in keywords(question, 12)}
    a_kw = {x.lower() for x in keywords(answer, 30)}
    relevance = (len(q_kw & a_kw) / len(q_kw)) if q_kw else 0.5

    dims = [
        {"name": "情境与任务", "score": 20 if has_s else 8, "max": 20,
         "hint": "先交代背景、目标和约束，让面试官知道问题为什么难。"},
        {"name": "行动细节", "score": min(25, 10 + 3 * sum(1 for w in ACTION_WORDS if w in answer)), "max": 25,
         "hint": "用「我」做主语，说清你具体做了什么、为什么这么做。"},
        {"name": "结果与量化", "score": min(25, (12 if has_r else 5) + min(8, nums * 2)), "max": 25,
         "hint": "给出可验证的结果：指标变化、上线效果、论文/录用/获奖。"},
        {"name": "结构与长度", "score": int(15 * structure), "max": 15,
         "hint": "建议 150–500 字，按 STAR 顺序，不要流水账。"},
        {"name": "与问题相关", "score": int(15 * relevance), "max": 15,
         "hint": "回答要扣住问题关键词，不要答成另一个故事。"},
    ]
    total = sum(d["score"] for d in dims)
    feedback = []
    if not has_s:
        feedback.append("缺少情境：先补一句「当时在什么项目/团队、目标是什么」。")
    if not has_a:
        feedback.append("行动不够具体：补充 2–3 个你亲自完成的动作和技术细节。")
    if not has_r:
        feedback.append("结果不明确：加一个数字或可验证的产出（指标、论文、上线）。")
    if n < 120:
        feedback.append("回答偏短，信息不足；建议展开到 150 字以上。")
    if n > 900:
        feedback.append("回答偏长，容易失焦；删掉与问题无关的背景。")
    if relevance < 0.3:
        feedback.append("和问题的关键词重合较低，注意先正面回答再展开。")
    if not feedback:
        feedback.append("结构完整，可以再打磨开头 10 秒的「一句话结论」。")
    return {"score": total, "dimensions": dims, "feedback": feedback, "ready": total >= 70}


QUESTIONS = [
    {"cat": "行为", "q": "请讲一个你在科研或项目中遇到重大困难并解决它的经历。"},
    {"cat": "行为", "q": "请举例说明你如何在一个意见不一致的团队中推动事情向前。"},
    {"cat": "行为", "q": "讲一次你失败或被拒绝的经历，你后来做了什么？"},
    {"cat": "行为", "q": "你如何安排优先级，同时推进论文、课程和实习？"},
    {"cat": "行为", "q": "请介绍一次你主动学习新技能并快速用起来的经历。"},
    {"cat": "科研", "q": "用三分钟介绍你的硕士课题：问题、方法、结果、贡献。"},
    {"cat": "科研", "q": "你读过最有启发的一篇论文是什么？它如何影响你的研究？"},
    {"cat": "科研", "q": "如果实验结果和预期相反，你会怎么排查？"},
    {"cat": "科研", "q": "你如何判断一个研究问题值得做？"},
    {"cat": "科研", "q": "请解释你论文中的创新点，以及它和已有工作的区别。"},
    {"cat": "技术", "q": "介绍一下 Transformer 的注意力机制，以及它的计算复杂度。"},
    {"cat": "技术", "q": "RAG 的完整流程是什么？检索质量差时你会怎么优化？"},
    {"cat": "技术", "q": "如何评估一个大模型应用的效果？请设计一套评测方案。"},
    {"cat": "技术", "q": "过拟合和欠拟合如何判断？分别有哪些处理方式？"},
    {"cat": "技术", "q": "讲一个你做过的数据分析项目，如何处理缺失值和异常值？"},
    {"cat": "技术", "q": "Python 中 list 和 dict 的底层实现与复杂度？"},
    {"cat": "英语", "q": "Please introduce your research in two minutes."},
    {"cat": "英语", "q": "Why do you want to join our team, and what can you contribute?"},
    {"cat": "英语", "q": "Describe a challenge you faced and how you overcame it."},
    {"cat": "反问", "q": "你希望向面试官了解团队/岗位的哪些信息？"},
    {"cat": "反问", "q": "如果入职，前三个月你希望完成什么？"},
]
