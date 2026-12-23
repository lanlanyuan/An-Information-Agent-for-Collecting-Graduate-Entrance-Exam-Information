# -*- coding: utf-8 -*-
"""用户成长系统：经验值 → 等级 → 解锁练习 / 徽章 / 连续天数。

设计目标：让用户「越用越强」——每次倾诉、每次签到、每个练习都转化成可见的成长。
"""
import os
import sqlite3
import datetime as dt

LEVELS = [
    (0, "初识自己", "你愿意开口求助，这本身就是最强的起点。"),
    (60, "情绪觉察", "开始能说清自己的情绪，而不只是『难受』。"),
    (180, "关系沟通", "开始能为自己的需求找到语言。"),
    (380, "韧性成长", "遇到冲突，你知道往哪里靠一下不会塌。"),
    (660, "心力自驱", "低谷时你已经有一套自己的恢复流程。"),
    (1000, "身后有光", "你不仅能照顾自己，还能照亮身边的人。"),
    (1600, "稳如磐石", "风来的时候，你是别人的定海神针。"),
]

BADGES = [
    {"id": "first_talk", "name": "说出来", "icon": "🌱", "desc": "完成第一次倾诉"},
    {"id": "talk_10", "name": "倾诉者", "icon": "🫂", "desc": "完成 10 次对话"},
    {"id": "talk_30", "name": "对话家", "icon": "💬", "desc": "完成 30 次对话"},
    {"id": "ex_3", "name": "行动派", "icon": "🎯", "desc": "完成 3 个练习"},
    {"id": "ex_8", "name": "习惯养成", "icon": "🏅", "desc": "完成 8 个练习"},
    {"id": "streak_3", "name": "三天的力量", "icon": "🔥", "desc": "连续 3 天归来"},
    {"id": "streak_7", "name": "一周坚持", "icon": "🗓️", "desc": "连续 7 天归来"},
    {"id": "game_3", "name": "暂停键", "icon": "🎮", "desc": "在情绪上头时给自己留了 3 次缓冲"},
    {"id": "mood_7", "name": "情绪日记", "icon": "🌦️", "desc": "完成 7 次情绪签到"},
]


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id TEXT PRIMARY KEY,
  nickname TEXT,
  xp INTEGER DEFAULT 0,
  turns INTEGER DEFAULT 0,
  exercises INTEGER DEFAULT 0,
  games INTEGER DEFAULT 0,
  checkins INTEGER DEFAULT 0,
  streak INTEGER DEFAULT 0,
  last_active TEXT
);
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  uid TEXT, kind TEXT, xp INTEGER, detail TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS moods (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  uid TEXT, score INTEGER, note TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS badges (
  uid TEXT, badge_id TEXT, earned_at TEXT, PRIMARY KEY (uid, badge_id)
);
"""


def today():
    return dt.date.today().isoformat()


class Growth:
    def __init__(self, db_path: str):
        os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
        self.db = db_path
        with self._conn() as c:
            c.executescript(SCHEMA)

    def _conn(self):
        conn = sqlite3.connect(self.db)
        conn.row_factory = sqlite3.Row
        return conn

    # ---------- 基础 ----------
    def ensure(self, uid: str, nickname: str = "朋友"):
        with self._conn() as c:
            row = c.execute("SELECT id FROM users WHERE id=?", (uid,)).fetchone()
            if not row:
                c.execute("INSERT INTO users (id, nickname) VALUES (?,?)", (uid, nickname))

    def _level_of(self, xp: int):
        idx = 0
        for i, (th, *_rest) in enumerate(LEVELS):
            if xp >= th:
                idx = i
        th, name, desc = LEVELS[idx]
        nxt = LEVELS[idx + 1] if idx + 1 < len(LEVELS) else None
        if nxt:
            span = nxt[0] - th
            progress = min(1.0, (xp - th) / span) if span else 1.0
            need = max(0, nxt[0] - xp)
            next_name = nxt[1]
        else:
            progress, need, next_name = 1.0, 0, "满级"
        return {"index": idx + 1, "name": name, "desc": desc,
                "progress": round(progress, 3), "need": need, "next": next_name}

    def _streak_update(self, c, uid):
        row = c.execute("SELECT streak, last_active FROM users WHERE id=?", (uid,)).fetchone()
        last = row["last_active"]
        streak = row["streak"] or 0
        t = today()
        if last == t:
            return streak, False
        y = (dt.date.today() - dt.timedelta(days=1)).isoformat()
        streak = streak + 1 if last == y else 1
        c.execute("UPDATE users SET streak=?, last_active=? WHERE id=?", (streak, t, uid))
        return streak, streak >= 2

    def _grant_badges(self, c, uid, user) -> list:
        earned = {r["badge_id"] for r in c.execute("SELECT badge_id FROM badges WHERE uid=?", (uid,))}
        candidates = []
        if user["turns"] >= 1:
            candidates.append("first_talk")
        if user["turns"] >= 10:
            candidates.append("talk_10")
        if user["turns"] >= 30:
            candidates.append("talk_30")
        if user["exercises"] >= 3:
            candidates.append("ex_3")
        if user["exercises"] >= 8:
            candidates.append("ex_8")
        if user["streak"] >= 3:
            candidates.append("streak_3")
        if user["streak"] >= 7:
            candidates.append("streak_7")
        if user["games"] >= 3:
            candidates.append("game_3")
        if user["checkins"] >= 7:
            candidates.append("mood_7")
        new = [b for b in candidates if b not in earned]
        for b in new:
            c.execute("INSERT OR IGNORE INTO badges (uid, badge_id, earned_at) VALUES (?,?,?)",
                      (uid, b, dt.datetime.now().isoformat()))
        return new

    def add_xp(self, uid, kind: str, xp: int, detail: str = ""):
        """返回本次成长结果。"""
        self.ensure(uid)
        with self._conn() as c:
            before = self._level_of(c.execute("SELECT xp FROM users WHERE id=?", (uid,)).fetchone()["xp"])
            c.execute("INSERT INTO events (uid, kind, xp, detail, created_at) VALUES (?,?,?,?,?)",
                      (uid, kind, xp, detail, dt.datetime.now().isoformat()))
            c.execute("UPDATE users SET xp = xp + ? WHERE id=?", (xp, uid))
            user = dict(c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone())
            after = self._level_of(c.execute("SELECT xp FROM users WHERE id=?", (uid,)).fetchone()["xp"])
            streak, streak_xp = self._streak_update(c, uid)
            if streak_xp:
                c.execute("UPDATE users SET xp = xp + 3 WHERE id=?", (uid,))
                c.execute("INSERT INTO events (uid, kind, xp, detail, created_at) VALUES (?,?,?,?,?)",
                          (uid, "streak", 3, f"连续 {streak} 天", dt.datetime.now().isoformat()))
            user = dict(c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone())
            new_badges = self._grant_badges(c, uid, user)
        badges = [next(b for b in BADGES if b["id"] == nb) for nb in new_badges]
        return {
            "xp": user["xp"],
            "xp_gain": xp + (3 if streak_xp else 0),
            "level": after,
            "level_up": after["index"] > before["index"],
            "streak": streak,
            "badges": badges,
        }

    # ---------- 业务事件 ----------
    def turn(self, uid, text: str, risk_level: str):
        self.ensure(uid)
        with self._conn() as c:
            c.execute("UPDATE users SET turns = turns + 1 WHERE id=?", (uid,))
        xp = 10 if risk_level in ("elevated", "critical") else 8
        return self.add_xp(uid, "talk", xp, text[:40])

    def checkin(self, uid, score: int, note: str = ""):
        self.ensure(uid)
        with self._conn() as c:
            c.execute("INSERT INTO moods (uid, score, note, created_at) VALUES (?,?,?,?)",
                      (uid, score, note, dt.datetime.now().isoformat()))
            c.execute("UPDATE users SET checkins = checkins + 1 WHERE id=?", (uid,))
        r = self.add_xp(uid, "checkin", 6, note[:40])
        r["mood_ok"] = True
        return r

    def exercise(self, uid, ex_id: str, ex_name: str, xp: int):
        with self._conn() as c:
            done = c.execute("SELECT COUNT(*) c FROM events WHERE uid=? AND kind='exercise' AND detail=?",
                             (uid, ex_name)).fetchone()["c"]
        r = self.add_xp(uid, "exercise", 4 if done else xp, ex_name)
        if done == 0:
            with self._conn() as c:
                c.execute("UPDATE users SET exercises = exercises + 1 WHERE id=?", (uid,))
        return r

    def game(self, uid, game_name: str):
        with self._conn() as c:
            c.execute("UPDATE users SET games = games + 1 WHERE id=?", (uid,))
        return self.add_xp(uid, "game", 5, game_name)

    # ---------- 查询 ----------
    def profile(self, uid: str):
        self.ensure(uid)
        with self._conn() as c:
            u = dict(c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone())
            lvl = self._level_of(u["xp"])
            earned_ids = [r["badge_id"] for r in c.execute("SELECT badge_id FROM badges WHERE uid=?", (uid,))]
            moods = [dict(r) for r in c.execute(
                "SELECT score, note, created_at FROM moods WHERE uid=? ORDER BY id DESC LIMIT 14", (uid,))]
            # 今天是否签过到
            checked_today = any((m["created_at"] or "").startswith(today()) for m in moods)
            recent = [dict(r) for r in c.execute(
                "SELECT kind, xp, detail, created_at FROM events WHERE uid=? ORDER BY id DESC LIMIT 8", (uid,))]
        badges = [{**b, "earned": b["id"] in earned_ids} for b in BADGES]
        return {
            "uid": uid,
            "nickname": u["nickname"],
            "xp": u["xp"],
            "level": lvl,
            "streak": u["streak"],
            "stats": {"turns": u["turns"], "exercises": u["exercises"],
                      "games": u["games"], "checkins": u["checkins"]},
            "badges": badges,
            "moods": moods,
            "checked_today": checked_today,
            "recent": recent,
        }
