# -*- coding: utf-8 -*-
"""对话引擎：共情 → 澄清 → 知识（可行动） → 小行动。规则驱动，零外部依赖。"""
import random

from engine import risk as risk_mod

DOMAIN_RULES = [
    ("研究生科研心理", ["组会", "导师", "论文", "科研", "实验", "投稿", "拒稿", "审稿", "毕业",
                        "延毕", "同门", "同辈", "秋招", "求职", "面试", "简历", "开题",
                        "文献", "综述", "代码", "数据集", "跑实验"]),
    ("与长辈沟通", ["爸妈", "父母", "长辈", "亲戚", "催婚", "催生", "七大姑", "二舅",
                    "家里", "老人", "养老", "回老家", "见家长", "爸", "妈"]),
    ("婚姻经营", ["结婚", "婚后", "老公", "老婆", "丈夫", "妻子", "彩礼", "婚房", "婚礼", "家务",
                  "冷战", "婆媳", "离婚", "七年之痒", "纪念日", "婆婆", "岳父", "岳母", "婆家",
                  "亲密", "性生活", "二人世界", "二人"]),
    ("恋爱择偶", ["恋爱", "暗恋", "表白", "对象", "男朋友", "女朋友", "异地", "分手", "相亲", "前任", "喜欢"]),
    ("积极心理学", ["累", "焦虑", "内耗", "低谷", "意义", "感恩", "积极", "成长", "情绪", "心态",
                    "睡不着", "失眠", "空虚", "工作", "加班", "领导", "同事", "辞职", "上班",
                    "压力"]),
]

EMOTIONS = {
    "焦虑": ["焦虑", "紧张", "担心", "害怕", "吓", "慌", "不安", "压力", "喘不过"],
    "难过": ["难过", "想哭", "哭", "失落", "孤独", "寂寞", "委屈", "难受", "失望", "心碎", "想他"],
    "生气": ["生气", "烦", "火", "恨", "气死", "憋屈", "过分", "受不了", "恶心"],
    "迷茫": ["怎么办", "不知道", "纠结", "迷茫", "选择", "该不该", "要不要", "有没有意义"],
    "开心": ["开心", "高兴", "激动", "谢谢", "好多了", "感动"],
}

EMPATHY = {
    "焦虑": [
        "听起来这段时间，你心里那根弦一直绷着。",
        "这种担心不是小事——它说明你在乎得比自己以为的还多。",
        "先不用急着解决什么，让那个不安在这里待一会儿。",
    ],
    "难过": [
        "我听到了。这会儿难受就难受着，不用在人事面前装没事。",
        "能把这句话说出来，已经很不容易了。",
        "听起来真的挺难熬的，你不是在夸大。",
    ],
    "生气": [
        "这事确实挺憋屈的，火气不是凭空来的。",
        "生气常常是在说：我的边界被踩到了。",
        "你为这件事气到这种程度，说明它戳到了某个重要位置。",
    ],
    "迷茫": [
        "卡住的时候，往往不是答案没找到，而是问题还没被问清楚。",
        "先不急着选，我们把这个纠结拆开看看。",
        "有时候「不知道怎么选」，是两种需要都在拉扯你。",
    ],
    "开心": [
        "真好，先把这个好记下来。",
        "能听见你说这句，我也跟着松一点了。",
    ],
    "neutral": [
        "我在听，慢慢说。",
        "嗯，我记下了，你继续。",
        "好，我们一点点看。",
    ],
}

DOMAIN_HINT = {
    "研究生科研心理": "先把「我这个人不行」换成「这件事卡在哪一步」。",
    "恋爱择偶": "关于感情，先不急着给关系下结论。",
    "婚姻经营": "婚姻里很多事不是爱不爱的问题，是机制的问题。",
    "婚育焦虑": "婚育这件事，先分清哪些是你真正想要的，哪些是别人的需要。",
    "与长辈沟通": "和长辈之间，先看清冲突在哪一层，再决定说什么。",
    "积极心理学": "状态下滑的时候，先托底，再谈成长。",
}

CRISIS_TPL = (
    "我在。先停一下，好吗？\n\n"
    "你说出的这种感觉，不是矫情，也不是你不够坚强——是你在承受的东西已经超过了眼下能扛的量。"
    "这种时候不用一个人硬撑。\n\n"
    "可以先做三件很小的事：\n"
    "1. 把身体挪个位置——站起来、去窗边，或者出门走一圈；\n"
    "2. 找一个具体的人，发一句「我现在状态很不好，你能陪我一会吗」；\n"
    "3. 打通任何一个心理援助热线，哪怕只说一句「我不知道怎么说」。\n\n"
    "[HOTLINES]\n\n"
    "或者——我们先不聊道理，去捏一会儿泡泡、做几个呼吸？手心里的东西比脑子里的话有时候更有用。"
    "[OPEN_GAMES]\n\n"
    "答应我：等你缓一缓，我们再聊一次。我一直在。"
)

ELEVATED_TPL = (
    "先别自己一个人扛着这些话。\n\n"
    "你现在这种「麻了」「撑不下去」的状态，很像手机电量掉到了 1%——"
    "这时候不该继续跑程序，该找个插座。\n\n"
    "要不要先来点不需要动脑的事？捏泡泡、把呼吸放慢、或者玩两局小游戏，"
    "三分钟就行，我们先把电源接上。"
)

GAMES_HINT = "🎮 想换换脑子的话，随时说一声「来点解压小游戏」，我这边有捏泡泡、呼吸训练和 2048 迷你版；也可以打开 GitHub 上的开源小游戏。"


def detect_domain(text: str):
    best, best_n = None, 0
    for domain, words in DOMAIN_RULES:
        n = sum(1 for w in words if w in text)
        if n > best_n:
            best, best_n = domain, n
    return best


def detect_emotion(text: str):
    for emo, words in EMOTIONS.items():
        if any(w in text for w in words):
            return emo
    return "neutral"


def _mirror(text: str) -> str:
    t = text.strip().replace("\n", " ")
    return t[:24] + ("…" if len(t) > 24 else "")


def _fmt_hotlines(hotlines) -> str:
    return "\n".join(f"· {h['name']} {h['number']}" + (f"（{h['note']}）" if h.get("note") else "")
                     for h in hotlines)


SYSTEM_CARD = (
    "我是**阿岩·研究生心理陪伴模式**🪨——你可以跟我聊组会焦虑、论文卡点、导学关系、同辈比较、"
    "毕业与求职压力，也可以聊感情、家庭和跟长辈相处。\n\n"
    "我这里有：一个整理过的心理知识库（研究生科研心理 / 恋爱择偶 / 婚姻经营 / 与长辈沟通 / 积极心理学 / 危机求助）、"
    "一套让你越聊越强的成长体系（经验值、等级、徽章、行动练习），"
    "还有在你说「想不出路了」的时候，能立刻玩的小游戏。\n\n"
    "先说清楚一件事：我是辅助，不是医生。真到需要专业帮助的那天，请一定拨心理援助热线或去学校心理中心。\n\n"
    "最近有什么压在心里的事？或者先跟我说说：你更想先聊哪块？"
)

FOLLOWUP_POOL = [
    "你愿意多说说，具体是哪一刻让你觉得最难受吗？",
    "如果这件事里有一个部分是你最想先解决掉的，会是哪部分？",
    "在你说出来之前，有没有一个人知道这件事？",
    "这个问题如果换成你最好的朋友来问你，你会怎么回他？",
    "你觉得现在最需要的是被理解、被建议，还是只要有人在旁边？",
]


def reply(user_text: str, kb, profile=None) -> dict:
    """核心入口，返回结构化回复。"""
    text = (user_text or "").strip()
    r = risk_mod.analyze(text)
    level = r["level"]

    # ---------- 1) 危机优先 ----------
    if level == "critical":
        msg = CRISIS_TPL.replace("[HOTLINES]", _fmt_hotlines(r["hotlines"]))
        return {
            "text": msg,
            "risk": r,
            "kind": "crisis",
            "meta": {"open_games": True, "auto_breath": True},
            "chips": ["我现在真的很不好", "好，我去拨一下热线", "先陪我坐着就好"],
        }
    if level == "elevated":
        body = ELEVATED_TPL
        top = kb.search(text, k=1)
        act = ""
        if top:
            act = "\n\n等缓过来，我们可以先看看这个：**" + top[0]["title"] + "**。" + top[0]["content"][:90] + "…"
        return {
            "text": body + act + "\n\n" + GAMES_HINT,
            "risk": r,
            "kind": "elevated",
            "meta": {"open_games": True},
            "chips": ["来点解压小游戏", "我想说说发生了什么"],
        }

    # ---------- 1.5) 暴力安全通道：关系暴力不谈「沟通技巧」，先谈安全 ----------
    VIOLENCE = ("家暴", "打我", "打她", "打了", "动手", "被打", "威胁", "一巴掌", "掐",
                "砸东西", "摔东西", "推我", "拽我", "拧我", "掐我", "关门不让我走", "不给钱")
    if any(w in text for w in VIOLENCE):
        entry = next((e for e in kb.entries if e["id"] == "cry-005"), None)
        body = ("你说的事，我必须先说清楚：**动手、威胁、限制自由，都不是「家务事」，是暴力，责任不在你。**\n\n"
                "现在最要紧的不是「怎么把他哄好」，是这三步：\n"
                "1. 先保安全：重要证件、少量现金、备用手机，放到他碰不到的地方；\n"
                "2. 留证据：伤情拍照、录音、就医记录都存好，发给可信的人保管；\n"
                "3. 求助力：110 出警会留记录；全国妇女维权热线 12338、法律咨询 12348。\n\n"
                "如果你此刻不方便说话，就先回我一个字「好」。我会一直在这里。\n\n"
                "（如果你愿意，我们稍后再聊怎么把日子过下去——但先答应我，下一次危险来临之前，先把安全网铺好。）")
        if entry:
            body = body + "\n\n可以读读这条，存下来：**" + entry["title"] + "**\n" + entry["content"][:120] + "…"
        return {
            "text": body,
            "risk": {**r, "level": "elevated", "hotlines": r["hotlines"] or risk_mod.HOTLINES},
            "kind": "elevated",
            "meta": {"open_games": True},
            "chips": ["我暂时是安全的", "我现在不敢报警", "帮我想想下一步"],
        }

    # ---------- 2) 特殊意图 ----------
    if any(w in text for w in ("你是谁", "能做什么", "介绍一", "有什么用", "怎么玩")):
        return {"text": SYSTEM_CARD, "risk": r, "kind": "system",
                "chips": ["感情里最近有点迷茫", "爸妈一直催婚", "我最近总失眠"]}

    if text in ("你好", "你好啊", "hi", "Hi", "在吗", "您好", "hello") or text.startswith("你好"):
        return {"text": "在的。先别急着说「正事」——你现在是什么状态？心里堵着点事，还是想找人随便聊聊？",
                "risk": r, "kind": "greet", "chips": ["心里有点堵", "被家里催得难受", "想找人说说话"]}

    if level == "watch" and any(w in text for w in ("游戏", "玩", "解压", "放松")):
        return {"text": "好啊，先把脑子关机三分钟。🎮\n\n我这边有：捏泡泡（按压解压）、呼吸训练（4-7-8）、2048 迷你版（无脑刷分）——点右下角「解压小游戏」就行。想要更多，GitHub 上还有开源的《2048》《Hextris》可以玩。",
                "risk": r, "kind": "play", "meta": {"open_games": True},
                "chips": ["选个游戏", "陪我说说刚刚的事"]}

    # ---------- 3) 知识检索 ----------
    # 口语归一：「催我结婚」「催着我们结婚」都等价于「催婚」
    norm = (text.replace("催我结婚", "催婚").replace("催着我结婚", "催婚")
                .replace("催结婚", "催婚").replace("催我们结婚", "催婚")
                .replace("催我生", "催生").replace("逼我结婚", "催婚"))
    domain = detect_domain(norm)
    emo = detect_emotion(text)
    hits = kb.search(norm, domain=domain, k=3)
    # 危机类知识只在明确涉及安全话题时出现，避免普通抱怨被推「自杀预防」
    CRISIS_WORDS = ("自杀", "自伤", "想死", "轻生", "抑郁", "家暴", "被打", "打我", "打她", "动手",
                    "威胁", "热线", "求助", "咨询", "看病", "医生")
    if not any(w in text for w in CRISIS_WORDS):
        hits = [h for h in hits if h["domain"] != "危机识别与求助"]
    hits = hits[:2]

    parts = []
    opener = random.choice(EMPATHY[emo])
    if domain and domain in DOMAIN_HINT and len(text) > 6:
        opener += " " + DOMAIN_HINT[domain]

    if hits:
        top = hits[0]
        parts.append(opener)
        parts.append("你刚说的「" + _mirror(text) + "」其实挺典型的，很多人卡在这。")
        parts.append("**" + top["title"] + "**\n" + top["content"])
        if top.get("actions"):
            parts.append("可以试一个小动作：\n" + "\n".join("· " + a for a in top["actions"]))
        if top.get("source"):
            parts.append("（依据：" + top["source"] + "）")
        question = random.choice(FOLLOWUP_POOL)
        if top.get("actions") and random.random() < 0.5:
            question = top["actions"][0].rstrip("。") + "？"
        parts.append(question)
        if level == "watch" or any(w in text for w in ("累", "焦虑", "失眠", "睡不着", "难受")):
            parts.append("对了，如果这会儿情绪上头，马上点右下角的「解压小游戏」缓三分钟，我们再往下聊。")
        related = [h["title"] for h in hits[1:]]
        return {
            "text": "\n\n".join(parts),
            "risk": r,
            "kind": "answer",
            "meta": {"entry": top["id"], "domain": top["domain"], "related": related},
            "chips": ["想再深入一点", "这周我就试一次", "其实还有一件更难开口的事"],
        }

    # ---------- 4) 无命中的托底 ----------
    parts = [opener,
             "你刚说的「" + _mirror(text) + "」，可以再具体一点吗？比如是最近发生的一个瞬间，还是一种持续了很久的感觉？",
             "你也可以换个角度说：如果你现在能对某个人说一句狠话，你想对谁说、说什么？"]
    if profile and profile.get("stats", {}).get("turns", 0) < 2:
        parts.append("（顺便说一句：你多说几句，我这边会更懂你——我们之间是有记忆的。）")
    return {
        "text": "\n\n".join(parts),
        "risk": r,
        "kind": "fallback",
        "chips": ["就是最近发生的一件事", "是一种持续很久的感觉", "我不知道该怎么说"],
    }
