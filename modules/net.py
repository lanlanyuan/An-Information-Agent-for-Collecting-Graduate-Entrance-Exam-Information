# -*- coding: utf-8 -*-
"""HTTP 打开器：优先直连，失败再回退系统代理。

Windows 上常见的坑是注册表里配了 socks 代理，urllib 会拿它去建 CONNECT 隧道而失败；
这里先绕过代理直连，直连不通再退回默认（含系统代理）方式。
"""
import urllib.request

_DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def open_url(req, timeout=8):
    try:
        return _DIRECT.open(req, timeout=timeout)
    except Exception:
        return urllib.request.urlopen(req, timeout=timeout)
