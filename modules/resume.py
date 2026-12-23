# -*- coding: utf-8 -*-
"""简历识别：PDF / DOCX / TXT / MD 文本提取、画像解析与岗位批量匹配。"""
import html
import io
import os
import re
import zipfile

from modules import career

MAX_BYTES = 12 * 1024 * 1024
TEXT_EXT = {".txt", ".md", ".markdown", ".csv", ".json"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}

CITIES = ["北京", "上海", "深圳", "杭州", "广州", "成都", "南京", "武汉", "西安",
          "苏州", "合肥", "长沙", "天津", "重庆", "厦门", "青岛", "济南", "郑州", "全国"]

MAJORS = ["计算机科学与技术", "人工智能", "软件工程", "数据科学与大数据技术", "电子信息",
          "通信工程", "自动化", "统计学", "应用统计", "数学", "心理学", "认知神经科学",
          "生物医学工程", "材料科学与工程", "机械工程", "金融学", "经济学", "管理学",
          "新闻传播学", "英语", "汉语言文学", "教育学"]

SECTION_WORDS = ("教育背景", "个人信息", "联系方式", "项目经历", "实习经历", "工作经历",
                 "科研成果", "技能证书", "荣誉奖项", "自我评价", "求职意向", "简历")


class ResumeError(Exception):
    pass


def _decode_text(raw):
    for enc in ("utf-8-sig", "utf-16", "gb18030"):
        try:
            return raw.decode(enc)
        except Exception:
            pass
    return raw.decode("utf-8", "ignore")


def _docx_text(raw):
    try:
        z = zipfile.ZipFile(io.BytesIO(raw))
        xml = z.read("word/document.xml").decode("utf-8", "ignore")
    except Exception as e:
        raise ResumeError("DOCX 解析失败，请确认文件未损坏：%s" % e)
    xml = re.sub(r"<w:tab[^>]*/>", "\t", xml)
    xml = re.sub(r"<w:br[^>]*/>", "\n", xml)
    lines = []
    for p in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S):
        texts = re.findall(r"<w:t[^>]*>(.*?)</w:t>", p, re.S)
        line = html.unescape("".join(texts)).strip()
        if line:
            lines.append(line)
    return "\n".join(lines)


def _pdf_text(raw):
    try:
        from pypdf import PdfReader
    except Exception:
        raise ResumeError("当前环境缺少 PDF 解析组件 pypdf，请运行：pip install pypdf")
    try:
        reader = PdfReader(io.BytesIO(raw))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception:
                pass
        pages = len(reader.pages)
        chunks = []
        for page in reader.pages[:25]:
            try:
                chunks.append(page.extract_text() or "")
            except Exception:
                chunks.append("")
        return "\n".join(chunks), pages
    except Exception as e:
        raise ResumeError("PDF 解析失败：%s" % e)


def clean_text(text):
    t = (text or "").replace("\u00a0", " ").replace("\u3000", " ").replace("\ufeff", "")
    t = re.sub(r"[\u200b-\u200d\ufeff]", "", t)
    t = re.sub(r"(?<=[\u4e00-\u9fa5])[ \t]+(?=[\u4e00-\u9fa5])", "", t)
    t = re.sub(r"[ \t]{2,}", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def extract(filename, raw):
    ext = os.path.splitext(filename or "")[1].lower()
    if len(raw) > MAX_BYTES:
        raise ResumeError("文件超过 12MB，请压缩后再上传")
    pages = 0
    if ext in TEXT_EXT:
        text, kind = _decode_text(raw), ext.lstrip(".") or "txt"
    elif ext == ".docx":
        text, kind = _docx_text(raw), "docx"
    elif ext == ".doc":
        raise ResumeError("旧版 .doc 暂不支持，请在 Word 中另存为 .docx 后再上传")
    elif ext == ".pdf":
        text, pages = _pdf_text(raw)
        kind = "pdf"
    elif ext in IMAGE_EXT:
        return {"text": "", "kind": ext.lstrip("."), "pages": 0, "needs_ocr": True,
                "warnings": ["图片简历需要 OCR 识别，可按需接入识别服务"]}
    else:
        raise ResumeError("暂不支持 %s 格式，请上传 PDF / DOCX / TXT / MD" % (ext or "该"))

    text = clean_text(text)[:60000]
    needs_ocr = len(text) < 30
    warnings = []
    if needs_ocr and kind == "pdf":
        warnings.append("PDF 没有提取到可读文字，可能是扫描件；需要 OCR 才能识别")
    elif needs_ocr:
        warnings.append("文件内容过少，无法生成有效画像")
    return {"text": text, "kind": kind, "pages": pages, "needs_ocr": needs_ocr, "warnings": warnings}


def _first(patterns, text, flags=re.I):
    for p in patterns:
        m = re.search(p, text, flags)
        if m:
            return m.group(1).strip(" \t:：|，,;；")
    return ""


def parse_profile(text):
    t = text or ""
    lines = [x.strip() for x in t.splitlines() if x.strip()]

    name = _first([r"姓\s*名\s*[:：]\s*([^\n|，,;；]{2,30})",
                   r"(?:^|\n)\s*name\s*[:：]\s*([^\n]{2,40})"], t)
    if name:
        name = re.split(r"\s{2,}", name)[0][:20]
    else:
        for line in lines[:8]:
            s = line.strip("#*-•·| \t")
            if 1 < len(s) <= 16 and re.fullmatch(r"[\u4e00-\u9fa5·]{2,6}|[A-Za-z][A-Za-z .'-]{1,28}", s):
                if not any(w in s for w in SECTION_WORDS):
                    name = s
                    break

    phone = _first([r"(?<!\d)(1[3-9]\d{9})(?!\d)"], t, 0)
    email = _first([r"([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})"], t, 0)

    degree = ""
    for d in ("博士", "硕士", "研究生", "本科", "学士", "大专", "专科"):
        if d in t:
            degree = "硕士" if d == "研究生" else ("本科" if d == "学士" else d)
            break

    school = _first([r"([\u4e00-\u9fa5]{2,16}(?:大学|学院|学校|研究院))"], t)
    major = _first([r"专\s*业\s*[:：]?\s*([^\n，,;；|]{2,24})",
                    r"主\s*修\s*[:：]?\s*([^\n，,;；|]{2,24})"], t)
    if not major:
        for m in MAJORS:
            if m in t:
                major = m
                break

    grad_year = _first([r"(20\d{2})\s*[年.]?\s*(?:毕业|应届|届)",
                        r"(?:毕业|预计)\s*[时间:：]*\s*(20\d{2})"], t)
    years = [int(y) for y in re.findall(r"(20\d{2})", t) if 2000 <= int(y) <= 2035]
    if not grad_year and years:
        grad_year = str(max(years))

    city = _first([r"(?:意向城市|期望城市|目标城市|工作地点)\s*[:：]?\s*([^\n，,;；|]{2,20})",
                   r"(?:意向地区|期望地点)\s*[:：]?\s*([^\n，,;；|]{2,20})"], t)
    if not city:
        for c in CITIES:
            if c in t:
                city = c
                break

    target = _first([r"(?:求职意向|意向岗位|目标岗位|期望职位|应聘岗位|目标职位)\s*[:：]?\s*([^\n]{2,50})"], t)
    if target:
        target = re.split(r"\s{2,}|意向城市|期望城市|目标城市|工作地点|期望薪资|薪资", target)[0].strip(" -|，,;；")[:40]
    if not target:
        for line in lines:
            if re.search(r"(工程师|研究员|算法|开发|产品经理|数据分析|科研助理|实习生|设计师)", line) and len(line) <= 50:
                target = line.strip(" -*•·")
                break

    skills = career.find_skills(t)
    if re.search(r"CET[-\s]?6|六级|雅思\s*[6-9]|托福\s*[89]\d", t, re.I):
        skills.append("英语 CET-6 / 雅思")
    if re.search(r"驾照|C1", t):
        skills.append("驾照")

    projects = []
    for line in lines:
        s = line.strip("-*•· \t")
        if len(s) >= 12 and re.search(r"(项目|课题|系统|模型|实验|论文|专利|实习|竞赛)", s):
            projects.append(s[:120])
        if len(projects) >= 5:
            break

    highlights = [x.strip("-*•· \t")[:100] for x in lines
                  if re.search(r"\d+\s*%|提升|降低|增长|发表|录用|获奖|第一作者|顶会", x)][:4]

    profile = {
        "name": name, "phone": phone, "email": email, "degree": degree,
        "school": school, "major": major, "grad_year": grad_year, "city": city,
        "target": target, "skills": sorted(set(skills)), "projects": projects,
        "highlights": highlights,
    }
    filled = sum(1 for k in ("name", "degree", "school", "major", "target") if profile[k])
    filled += 1 if (phone or email) else 0
    filled += 1 if profile["skills"] else 0
    filled += 1 if projects else 0
    profile["completeness"] = round(filled / 8 * 100)
    return profile


def rank_jobs(text, jobs, top=6):
    out = []
    for job in jobs:
        m = career.match_resume(text, job.get("jd") or "")
        out.append({
            "id": job.get("id"), "company": job.get("company", ""),
            "title": job.get("title", ""), "status": job.get("status", ""),
            "score": m["score"], "matched": m["matched"][:6], "missing": m["missing"][:6],
            "suggestion": (m["suggestions"] or [""])[0],
        })
    out.sort(key=lambda x: (-x["score"], x["company"]))
    return out[:top]


def analyze(filename, raw=None, text=None):
    if text is not None:
        info = {"text": clean_text(text)[:60000], "kind": "text", "pages": 0,
                "needs_ocr": False, "warnings": []}
    else:
        info = extract(filename, raw or b"")
    t = info["text"]
    if info["needs_ocr"]:
        return {"filename": filename, "kind": info["kind"], "chars": len(t), "pages": info["pages"],
                "text": t, "profile": parse_profile(""), "needs_ocr": True,
                "warnings": info["warnings"], "jobs": []}
    profile = parse_profile(t)
    import db
    jobs = db.rows("SELECT * FROM jobs ORDER BY created_at")
    result = {"filename": filename, "kind": info["kind"], "chars": len(t), "pages": info["pages"],
              "text": t, "profile": profile, "needs_ocr": False, "warnings": info["warnings"],
              "jobs": rank_jobs(t, jobs)}
    return result
