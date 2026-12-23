# -*- coding: utf-8 -*-
"""构建“在线演示版”静态站点：从本地服务抓取快照 + 复用真实前端视图。

输出目录在系统临时目录下（不放进项目），只包含可公开发布的静态文件。
用法：python deploy/build_demo.py
"""
import json
import os
import re
import shutil
import sys
import tempfile
import urllib.request
import uuid

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC = os.path.join(BASE, "static")
DEMO = os.path.join(BASE, "deploy", "demo")
API = "http://127.0.0.1:8777"

OPEN = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def fetch(path):
    with OPEN.open(API + path, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def main():
    try:
        learning = fetch("/api/learning/overview")
        workflow = fetch("/api/workflow/templates")
        ds_ov = fetch("/api/datasets/overview")
        ds_list = fetch("/api/datasets?q=&category=all&access=all&limit=80")
    except Exception as e:
        print("抓取快照失败，请先启动本地服务（python server.py）：%s" % e)
        return 1

    source = os.path.join(tempfile.gettempdir(), "trae-deploy-" + uuid.uuid4().hex)
    pub = os.path.join(source, "public")
    for d in ("js/views", "img"):
        os.makedirs(os.path.join(pub, d), exist_ok=True)

    shutil.copy2(os.path.join(STATIC, "styles.css"), os.path.join(pub, "styles.css"))
    shutil.copy2(os.path.join(DEMO, "demo.css"), os.path.join(pub, "demo.css"))
    shutil.copy2(os.path.join(STATIC, "js", "ui.js"), os.path.join(pub, "js", "ui.js"))
    shutil.copy2(os.path.join(STATIC, "js", "api.js"), os.path.join(pub, "js", "api.js"))
    for v in ("ai", "workflow", "knowledge", "datasets"):
        shutil.copy2(os.path.join(STATIC, "js", "views", v + ".js"), os.path.join(pub, "js", "views", v + ".js"))
    shutil.copy2(os.path.join(DEMO, "js", "demo-api.js"), os.path.join(pub, "js", "demo-api.js"))
    shutil.copy2(os.path.join(DEMO, "js", "demo-shell.js"), os.path.join(pub, "js", "demo-shell.js"))

    data = {
        "learning": learning,
        "workflow": workflow,
        "datasets": {"overview": ds_ov, "list": ds_list.get("results") or []},
        "built_at": ds_ov.get("as_of") or "",
    }
    with open(os.path.join(pub, "js", "demo-data.js"), "w", encoding="utf-8") as f:
        f.write("/* 构建快照：来自本地服务的真实数据（只读） */\n")
        f.write("window.DEMO = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n")

    html = open(os.path.join(DEMO, "index.template.html"), encoding="utf-8").read()
    real = open(os.path.join(STATIC, "index.html"), encoding="utf-8").read()
    sprite = re.search(r'<svg class="sprite".*?</svg>', real, re.S)
    if not sprite:
        print("未能从 index.html 提取图标 sprite")
        return 1
    html = html.replace("<!--SPRITE-->", sprite.group(0))
    with open(os.path.join(pub, "index.html"), "w", encoding="utf-8") as f:
        f.write(html)

    files, total = 0, 0
    for root, _, names in os.walk(pub):
        for n in names:
            p = os.path.join(root, n)
            files += 1
            total += os.path.getsize(p)
    print(json.dumps({"ok": True, "source_dir": source, "public_dir": pub,
                      "files": files, "bytes": total,
                      "datasets": len(data["datasets"]["list"]),
                      "glossary": len(learning.get("glossary") or [])}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
