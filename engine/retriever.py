# -*- coding: utf-8 -*-
"""轻量中文检索引擎：字符二元组 + IDF 加权，零依赖，适合小知识库。"""
import json
import math
import os
import re

CJK = re.compile(r'[\u4e00-\u9fff]+')
LATIN = re.compile(r'[a-z0-9]+')
STOP_CHARS = set("的了是我你他她它在吗呢吧啊呀就都也还和跟说想么这那有个不没很太又才着过被把让给对里上下来去可以会能要")

# 语义空洞的二元组：作为打分噪音屏蔽掉
STOP_BIGRAMS = {"给我", "让我", "给他", "给她", "我跟", "他跟", "我说", "我说", "要说",
                "我想", "他想", "让我", "你也", "我也", "这是", "那是", "一个", "这个",
                "那个", "什么", "怎么", "因为", "所以", "但是", "而且", "然后", "还有",
                "时候", "现在", "已经", "还是", "就是", "不是", "可是", "如果", "真的"}


def tokenize(text: str) -> set:
    text = text.lower()
    tokens = set()
    for run in CJK.findall(text):
        if len(run) == 1:
            tokens.add(run)
        else:
            for i in range(len(run) - 1):
                tokens.add(run[i:i + 2])
    tokens.update(LATIN.findall(text))
    return tokens


def content_chars(text: str) -> set:
    """用于召回的单字（剔除虚词），补足「借钱 / 借给他」这类同根词变体。"""
    return {c for run in CJK.findall(text) for c in run if c not in STOP_CHARS}


class KnowledgeBase:
    def __init__(self, kb_dir: str):
        self.entries = []
        self.exercises = []
        self.domains = {}
        self._load(kb_dir)
        self._build_index()

    def _load(self, kb_dir: str):
        for fn in sorted(os.listdir(kb_dir)):
            if not fn.endswith('.json'):
                continue
            with open(os.path.join(kb_dir, fn), encoding='utf-8') as f:
                data = json.load(f)
            domain = data.get('domain', fn)
            self.domains[domain] = data.get('emoji', '📘')
            for e in data.get('entries', []):
                e['domain'] = domain
                e['_title'] = tokenize(e.get('title', ''))
                e['_tags'] = tokenize(' '.join(e.get('tags', [])))
                e['_doc'] = e['_title'] | e['_tags'] | tokenize(e.get('content', ''))
                e['_chars'] = content_chars(e.get('title', '') + ' '.join(e.get('tags', [])) + e.get('content', ''))
                e['_titlechars'] = content_chars(e.get('title', '') + ' '.join(e.get('tags', [])))
                self.entries.append(e)
            for x in data.get('exercises', []):
                x['domain'] = domain
                self.exercises.append(x)

    def _build_index(self):
        n = max(len(self.entries), 1)
        df = {}
        for e in self.entries:
            for t in e['_doc']:
                df[t] = df.get(t, 0) + 1
        self.idf = {t: math.log(1 + n / c) for t, c in df.items()}
        # 噪音词阈值：出现在 30% 以上条目里的二元组（如「不知」「一个」）不参与打分
        self.idf_floor = math.log(1 + 1 / 0.30)
        # 单字 idf（召回同根词变体，权重低）
        cdf = {}
        for e in self.entries:
            for c in e['_chars']:
                cdf[c] = cdf.get(c, 0) + 1
        self.char_idf = {c: math.log(1 + n / v) * 0.55 for c, v in cdf.items()}

    def search(self, query: str, domain: str = None, k: int = 3):
        q = {t for t in tokenize(query) if self.idf.get(t, 0) >= self.idf_floor}
        if not q:
            q = tokenize(query)
        if not q:
            return []
        q_chars = content_chars(query)
        q = {t for t in q if t not in STOP_BIGRAMS}
        scored = []
        for e in self.entries:
            base = sum(self.idf.get(t, 1.0) for t in sorted(q) if t in e['_doc'])
            bonus = 0.0
            for t in sorted(q):
                if t in e['_doc']:
                    w = self.idf.get(t, 1.0)
                    if t in e['_title']:
                        bonus += 2.0 * min(w, 2.0)
                    if t in e['_tags']:
                        bonus += 2.2 * min(w, 2.0)
            char_hits = [c for c in sorted(q_chars) if c in e['_chars']]
            # 同根词召回：至少 2 个实词字重合才计分，避免单字误伤
            char_score = 0.0
            if len(char_hits) >= 2:
                char_score = sum(self.char_idf.get(c, 0) for c in char_hits) * 0.9
                char_score += 1.5 * sum(1 for c in char_hits if c in e['_titlechars'])
            score = base + bonus + char_score
            if score > 0:
                scored.append([score, e])
        if not scored:
            return []
        scored.sort(key=lambda p: p[0], reverse=True)
        # 域内优先：域内最佳只要不低于全局最佳的 60%，就提到最前（其后保持分数序）
        if domain:
            in_dom = [p for p in scored if p[1]['domain'] == domain]
            if in_dom and in_dom[0][0] >= scored[0][0] * 0.6:
                top_e = in_dom[0][1]
                scored = [in_dom[0]] + [p for p in scored if p[1] is not top_e]
        # 相关性下限：避免把勉强沾边的条目标成「强相关」；但至少返回最佳一条
        top = scored[0][0]
        floor = max(2.5, top * 0.55)
        kept = [e for s, e in scored if s >= floor][:k]
        return kept or [scored[0][1]]

    def levels_of(self, entry) -> list:
        return [self.domains.get(e['domain'], '') ]


_w = {}


def get_kb(kb_dir: str) -> KnowledgeBase:
    kb_dir = os.path.abspath(kb_dir)
    if kb_dir not in _w:
        _w[kb_dir] = KnowledgeBase(kb_dir)
    return _w[kb_dir]
