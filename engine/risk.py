# -*- coding: utf-8 -*-
"""风险识别：分级关键词 + 触发后的响应策略。

等级：
  none      正常交流
  watch     低落情绪、长期疲惫、关系危机
  elevated  被动消极、绝望感、明显的痛苦
  critical  自伤/自杀念头或计划
"""

CRITICAL = [
    "想死", "自杀", "不想活", "活不下去", "割腕", "跳楼", "轻生", "结束生命",
    "离开这个世界", "死了算了", "伤害自己", "自我伤害", "他妈的不想活了", "烧炭",
    "吞药", "遗书", "从楼顶", "从楼顶跳", "跳楼", "活够了", "解脱算了",
]

ELEVATED = [
    "绝望", "没意思", "活着没用", "撑不下去", "看不到希望", "没有希望", "麻了",
    "麻木", "彻底崩了", "崩溃", "不想出门", "谁也不理", "活着好累", "没劲儿", "没劲",
    "扛不住", "我是废物", "我不值得", "我这种人", "完蛋了", "一样都不行", "提不起劲",
]

WATCH = [
    "失眠", "睡不着", "焦虑", "抑郁", "压力大", "内耗", "好累", "很累", "难受",
    "想哭", "哭了一夜", "分手", "离婚", "家暴", "被打", "冷战", "吵架", "催婚",
    "催生", "不想结婚", "不想生孩子", "异地", "孤独", "被讨厌", "被比较",
    "不想回家", "关系紧张", "钱不够", "打我", "打她", "动手", "家暴", "威胁",
    "砸东西", "摔东西", "推我", "被打",
    "组会", "延毕", "论文被拒", "拒稿", "同门", "同辈", "导师", "秋招", "毕业压力",
]

HOTLINES = [
    {"name": "全国心理援助热线", "number": "12356", "note": "24 小时 · 全国"},
    {"name": "北京心理危机研究与干预中心", "number": "010-82951332"},
    {"name": "希望 24 热线", "number": "400-161-9995", "note": "24 小时"},
    {"name": "全国妇女维权热线", "number": "12338", "note": "家暴/骚扰/纠纷求助"},
]


def analyze(text: str) -> dict:
    t = (text or "")
    hits_c = [k for k in CRITICAL if k in t]
    hits_e = [k for k in ELEVATED if k in t]
    hits_w = [k for k in WATCH if k in t]

    # 否定句式降级：例如「不想死」「没有人想死」——只在没有明确计划词时降级
    if hits_c and ("不想死" in t or "不会去死" in t or "我没想去死" in t):
        if not any(w in t for w in ("跳楼", "计划", "遗书", "割腕")):
            hits_c = []

    if hits_c:
        level = "critical"
    elif len(hits_e) >= 2 or (hits_e and any(w in t for w in ("好几天", "几周", "每个晚上", "一直"))):
        level = "elevated"
    elif hits_e or hits_w:
        level = "watch"
    else:
        level = "none"

    return {
        "level": level,
        "hits": hits_c or hits_e or hits_w,
        "hotlines": HOTLINES if level in ("elevated", "critical") else [],
        "pause_game": level in ("elevated", "critical"),
    }
