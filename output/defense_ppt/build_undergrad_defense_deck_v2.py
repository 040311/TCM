# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import math
import sqlite3
from pathlib import Path

from PIL import Image, ImageEnhance, ImageOps
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.util import Inches, Pt


BASE_DIR = Path(r"D:\PythonProject\bishe")
OUT_DIR = BASE_DIR / "output" / "defense_ppt"
ASSET_DIR = OUT_DIR / "online_assets"
CACHE_DIR = OUT_DIR / "v2_image_cache"
DB_PATH = BASE_DIR / "backend" / "data" / "tcm_gyn_system.db"
PPTX_PATH = OUT_DIR / "中医妇科疾病诊疗知识图谱系统_本科毕业答辩_优化版.pptx"

SLIDE_W = 16.0
SLIDE_H = 9.0

FONT_TITLE = "Noto Serif SC"
FONT_BODY = "DengXian"
FONT_UI = "Microsoft YaHei UI"
FONT_NUM = "Georgia"
FONT_EN = "Bahnschrift"


class C:
    bg = RGBColor(248, 250, 249)
    paper = RGBColor(255, 255, 255)
    navy = RGBColor(21, 39, 71)
    blue = RGBColor(36, 65, 134)
    blue_2 = RGBColor(63, 89, 166)
    teal = RGBColor(0, 112, 118)
    mint = RGBColor(232, 244, 243)
    mint_2 = RGBColor(210, 235, 232)
    coral = RGBColor(218, 116, 95)
    red = RGBColor(184, 42, 57)
    gold = RGBColor(218, 166, 74)
    ink = RGBColor(26, 36, 48)
    muted = RGBColor(91, 105, 120)
    line = RGBColor(213, 224, 225)
    pale = RGBColor(241, 247, 248)
    dark = RGBColor(14, 31, 42)


def emu(v: float):
    return Inches(v)


def set_fill(shape, color: RGBColor, transparency: int = 0):
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.fill.transparency = transparency


def set_line(shape, color: RGBColor, width: float = 0.8, transparency: int = 0):
    shape.line.color.rgb = color
    shape.line.width = Pt(width)
    shape.line.transparency = transparency


def text_box(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    size: float,
    color: RGBColor = C.ink,
    bold: bool = False,
    align: PP_ALIGN | None = None,
    font: str = FONT_BODY,
    valign: MSO_ANCHOR | None = None,
    fit: bool = True,
    line_spacing: float | None = None,
):
    shape = slide.shapes.add_textbox(emu(x), emu(y), emu(w), emu(h))
    tf = shape.text_frame
    tf.clear()
    tf.word_wrap = True
    if fit:
        tf.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    if valign is not None:
        tf.vertical_anchor = valign
    p = tf.paragraphs[0]
    if align is not None:
        p.alignment = align
    if line_spacing is not None:
        p.line_spacing = line_spacing
    r = p.add_run()
    r.text = text
    r.font.name = font
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = color
    return shape


def rect(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    fill: RGBColor = C.paper,
    outline: RGBColor = C.line,
    radius: bool = False,
    lw: float = 0.8,
    transparency: int = 0,
):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE, emu(x), emu(y), emu(w), emu(h))
    set_fill(shape, fill, transparency)
    set_line(shape, outline, lw)
    return shape


def oval(slide, x: float, y: float, d: float, fill: RGBColor, outline: RGBColor | None = None, lw: float = 0.8):
    shape = slide.shapes.add_shape(MSO_SHAPE.OVAL, emu(x), emu(y), emu(d), emu(d))
    set_fill(shape, fill)
    set_line(shape, outline or fill, lw)
    return shape


def rings(slide, cx: float, cy: float, max_d: float, count: int = 7, color: RGBColor = C.blue_2):
    for i in range(count):
        d = max_d - i * 0.21
        if d <= 0:
            continue
        shp = slide.shapes.add_shape(MSO_SHAPE.OVAL, emu(cx - d / 2), emu(cy - d / 2), emu(d), emu(d))
        shp.fill.background()
        set_line(shp, color, 0.75, transparency=40 + i * 6)


def connector(slide, x1: float, y1: float, x2: float, y2: float, color: RGBColor = C.line, width: float = 1.0):
    shape = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, emu(x1), emu(y1), emu(x2), emu(y2))
    shape.line.color.rgb = color
    shape.line.width = Pt(width)
    return shape


def bg(slide):
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = C.bg
    rect(slide, 0, 0, SLIDE_W, 0.16, C.teal, C.teal)
    rings(slide, 14.55, 1.05, 2.15, color=C.blue_2)


def footer(slide, page: int):
    connector(slide, 0.70, 8.44, 15.22, 8.44, C.line, 0.8)
    text_box(slide, 0.72, 8.58, 5.9, 0.22, "中医妇科疾病诊疗知识图谱系统的设计与实现", 8.8, C.muted, False, PP_ALIGN.LEFT, FONT_BODY)
    oval(slide, 14.80, 8.27, 0.46, C.teal)
    text_box(slide, 14.80, 8.375, 0.46, 0.14, f"{page:02d}", 8.8, RGBColor(255, 255, 255), True, PP_ALIGN.CENTER, FONT_EN)


def header(slide, section: str, title: str, page: int):
    bg(slide)
    text_box(slide, 0.75, 0.48, 2.1, 0.28, section, 12, C.teal, True, PP_ALIGN.LEFT, FONT_EN)
    text_box(slide, 0.74, 0.95, 11.9, 0.72, title, 31, C.ink, True, PP_ALIGN.LEFT, FONT_TITLE)
    text_box(slide, 13.10, 0.68, 1.8, 0.24, "本科毕业设计答辩", 10, C.muted, False, PP_ALIGN.RIGHT, FONT_UI)
    footer(slide, page)


def asset(name: str) -> Path:
    matches = list(ASSET_DIR.glob(name + ".*"))
    if not matches:
        raise FileNotFoundError(name)
    return matches[0]


def prepared_image(src: Path, w_px: int, h_px: int, *, darken: float = 1.0, suffix: str = "") -> Path:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    out = CACHE_DIR / f"{src.stem}_{w_px}x{h_px}_{int(darken*100)}{suffix}.jpg"
    if out.exists():
        return out
    im = Image.open(src).convert("RGB")
    im = ImageOps.fit(im, (w_px, h_px), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
    if darken != 1.0:
        im = ImageEnhance.Brightness(im).enhance(darken)
    im.save(out, quality=92)
    return out


def photo(slide, src: Path, x: float, y: float, w: float, h: float, *, darken: float = 1.0, border: bool = False):
    img = prepared_image(src, int(w * 160), int(h * 160), darken=darken)
    if border:
        rect(slide, x, y, w, h, C.paper, C.line, radius=True)
    slide.shapes.add_picture(str(img), emu(x), emu(y), width=emu(w), height=emu(h))


def bullets(slide, x: float, y: float, w: float, items: list[str], size: float = 17.0, gap: float = 0.58, color: RGBColor = C.ink):
    for i, item in enumerate(items):
        yy = y + i * gap
        oval(slide, x, yy + 0.12, 0.14, C.coral)
        text_box(slide, x + 0.28, yy, w - 0.28, 0.43, item, size, color, False, PP_ALIGN.LEFT, FONT_BODY, line_spacing=1.05)


def metric(slide, x: float, y: float, w: float, value: str, label: str, color: RGBColor):
    rect(slide, x, y, w, 1.25, C.paper, C.line, radius=True, lw=0.9)
    text_box(slide, x + 0.10, y + 0.24, w - 0.20, 0.40, value, 30, color, True, PP_ALIGN.CENTER, FONT_NUM)
    text_box(slide, x + 0.18, y + 0.80, w - 0.36, 0.24, label, 11.5, C.muted, False, PP_ALIGN.CENTER, FONT_UI)


def table(slide, x: float, y: float, w: float, h: float, rows: list[list[str]], col_widths: list[float], font_size: float = 12, head: RGBColor = C.teal):
    t_shape = slide.shapes.add_table(len(rows), len(rows[0]), emu(x), emu(y), emu(w), emu(h))
    t = t_shape.table
    for i, cw in enumerate(col_widths):
        t.columns[i].width = emu(cw)
    for r_i, row in enumerate(rows):
        for c_i, txt in enumerate(row):
            cell = t.cell(r_i, c_i)
            cell.text = txt
            cell.margin_left = Inches(0.08)
            cell.margin_right = Inches(0.08)
            cell.margin_top = Inches(0.04)
            cell.margin_bottom = Inches(0.04)
            cell.fill.solid()
            if r_i == 0:
                cell.fill.fore_color.rgb = head
                color, bold = RGBColor(255, 255, 255), True
            else:
                cell.fill.fore_color.rgb = C.paper if r_i % 2 else C.mint
                color, bold = C.ink, False
            for p in cell.text_frame.paragraphs:
                p.alignment = PP_ALIGN.CENTER if r_i == 0 else PP_ALIGN.LEFT
                for run in p.runs:
                    run.font.name = FONT_BODY
                    run.font.size = Pt(font_size if r_i else font_size + 0.8)
                    run.font.bold = bold
                    run.font.color.rgb = color
    return t_shape


def stats():
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    counts = {name: cur.execute(f'select count(*) from "{name}"').fetchone()[0] for name in ["diagnosis_records", "entities", "triples", "term_explanations", "favorites", "qa_sessions"]}
    entity = cur.execute("select entity_type,count(*) from entities group by entity_type order by count(*) desc").fetchall()
    rel = cur.execute("select predicate,count(*) from triples group by predicate order by count(*) desc").fetchall()
    disease = cur.execute("select disease,count(*) from diagnosis_records group by disease order by count(*) desc limit 8").fetchall()
    syndrome = cur.execute("select syndrome,count(*) from diagnosis_records group by syndrome order by count(*) desc limit 8").fetchall()
    con.close()
    return counts, entity, rel, disease, syndrome


def bar_chart(slide, x: float, y: float, w: float, data: list[tuple[str, int]], max_v: int, title: str, colors: list[RGBColor]):
    text_box(slide, x, y - 0.44, w, 0.30, title, 15, C.teal, True, PP_ALIGN.LEFT, FONT_UI)
    for i, (label, val) in enumerate(data):
        yy = y + i * 0.45
        text_box(slide, x, yy, 1.45, 0.20, label, 11.5, C.ink, False, PP_ALIGN.RIGHT, FONT_BODY)
        rect(slide, x + 1.68, yy + 0.04, w - 2.50, 0.20, RGBColor(232, 237, 238), RGBColor(232, 237, 238), radius=True)
        bw = (w - 2.50) * val / max_v
        rect(slide, x + 1.68, yy + 0.04, bw, 0.20, colors[i % len(colors)], colors[i % len(colors)], radius=True)
        text_box(slide, x + w - 0.58, yy - 0.01, 0.55, 0.20, str(val), 10.8, C.muted, False, PP_ALIGN.RIGHT, FONT_NUM)


def source_note(slide, text: str, x: float = 0.78, y: float = 8.15, w: float = 8.0):
    text_box(slide, x, y, w, 0.18, text, 7.6, C.muted, False, PP_ALIGN.LEFT, FONT_BODY)


def section(slide, num: str, title: str, subtitle: str, image: Path, page: int):
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = C.dark
    photo(slide, image, 0, 0, SLIDE_W, SLIDE_H, darken=0.55)
    rect(slide, 0, 0, SLIDE_W, SLIDE_H, C.dark, C.dark, transparency=38)
    rings(slide, 13.6, 1.15, 2.7, 8, RGBColor(255, 255, 255))
    text_box(slide, 0.98, 1.22, 2.0, 0.62, num, 40, RGBColor(255, 255, 255), True, PP_ALIGN.LEFT, FONT_NUM)
    rect(slide, 1.02, 2.25, 1.28, 0.12, C.coral, C.coral)
    text_box(slide, 0.98, 2.80, 8.4, 0.70, title, 36, RGBColor(255, 255, 255), True, PP_ALIGN.LEFT, FONT_TITLE)
    text_box(slide, 1.02, 3.75, 7.2, 0.44, subtitle, 17, RGBColor(235, 242, 244), False, PP_ALIGN.LEFT, FONT_BODY)
    text_box(slide, 14.62, 8.34, 0.48, 0.16, f"{page:02d}", 11, RGBColor(255, 255, 255), True, PP_ALIGN.CENTER, FONT_EN)


def slide_cover(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    photo(s, asset("tcm_herbs_landscape"), 0, 0, SLIDE_W, SLIDE_H, darken=0.72)
    rect(s, 0, 0, 7.7, SLIDE_H, C.bg, C.bg, transparency=4)
    rect(s, 0, 0, 0.22, SLIDE_H, C.teal, C.teal)
    text_box(s, 0.88, 0.82, 2.25, 0.30, "Graduation Thesis", 12, C.teal, True, PP_ALIGN.LEFT, FONT_EN)
    text_box(s, 0.86, 1.58, 6.4, 1.55, "中医妇科疾病诊疗\n知识图谱系统", 41, C.ink, True, PP_ALIGN.LEFT, FONT_TITLE, line_spacing=0.92)
    text_box(s, 0.90, 3.45, 3.6, 0.42, "设计与实现", 24, C.teal, True, PP_ALIGN.LEFT, FONT_UI)
    text_box(s, 0.92, 4.24, 5.72, 0.82, "基于重庆市医院病历诊断单、线上诊疗知识与本地 GraphRAG 的本科毕业设计答辩", 17, C.muted, False, PP_ALIGN.LEFT, FONT_BODY, line_spacing=1.15)
    info = [("学生", "李侭中"), ("学号", "12207980704"), ("指导教师", "谭暑秋 讲师"), ("时间", "2026年05月")]
    for i, (k, v) in enumerate(info):
        y = 5.80 + i * 0.42
        text_box(s, 0.92, y, 0.82, 0.22, k, 10.5, C.muted, False, PP_ALIGN.LEFT, FONT_UI)
        text_box(s, 1.78, y - 0.01, 2.6, 0.24, v, 12, C.ink, True, PP_ALIGN.LEFT, FONT_UI)
    text_box(s, 0.92, 8.22, 4.8, 0.24, "重庆理工大学  计算机科学与工程学院", 11, C.teal, False, PP_ALIGN.LEFT, FONT_UI)
    source_note(s, "图源：Wikimedia Commons - TCM herbs 3", 9.50, 8.32, 4.0)


def slide_toc(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    bg(s)
    text_box(s, 0.92, 0.90, 1.6, 0.54, "目录", 35, C.ink, True, PP_ALIGN.LEFT, FONT_TITLE)
    items = [
        ("01", "课题背景及难点", "知识图谱化的必要性与工程边界"),
        ("02", "数据收集与处理", "医院病历诊断单与线上知识的结构化"),
        ("03", "相关技术及实现", "SQLite / Neo4j / Flask / GraphRAG"),
        ("04", "实验结果与分析", "功能测试、典型问答与系统边界"),
        ("05", "论文总结与展望", "成果、局限、参考与答辩收束"),
    ]
    for i, (num, title, sub) in enumerate(items):
        x = 1.10 + (i % 2) * 6.95
        y = 2.02 + (i // 2) * 1.55
        if i == 4:
            x, y = 4.52, 6.38
        oval(s, x, y, 0.62, C.mint, C.teal, 1.2)
        text_box(s, x + 0.12, y + 0.20, 0.40, 0.16, num, 12, C.teal, True, PP_ALIGN.CENTER, FONT_NUM)
        text_box(s, x + 0.88, y, 3.8, 0.32, title, 21, C.ink, True, PP_ALIGN.LEFT, FONT_UI)
        text_box(s, x + 0.90, y + 0.48, 4.72, 0.26, sub, 12.5, C.muted, False, PP_ALIGN.LEFT, FONT_BODY)
    footer(s, 2)


def slide_background(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "01 背景", "为什么要把中医妇科诊疗知识图谱化", 4)
    photo(s, asset("chinese_herbal_drugs"), 9.40, 1.70, 5.45, 3.85, border=True)
    bullets(s, 0.95, 2.02, 7.15, [
        "中医妇科诊疗知识不是孤立条目，而是疾病、证型、症状、舌脉、治法、方剂与中药的连续链条。",
        "传统资料散落在教材、方书、表格和诊断单中，学习者需要跨资料反复比对。",
        "知识图谱能把隐含诊疗关系转化为可检索、可展示、可解释的结构化网络。"
    ], 18, 0.76)
    rect(s, 1.05, 6.28, 12.85, 0.90, C.paper, C.line, radius=True)
    text_box(s, 1.40, 6.56, 12.10, 0.25, "核心命题：把“文本描述”变成“证据链”，让问答结果能够回到实体、关系和来源记录。", 17, C.teal, True, PP_ALIGN.CENTER, FONT_UI)
    source_note(s, "图源：Wikimedia Commons - A Bag Chinese herbal drugs and Chinese candies")


def slide_challenges(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "01 难点", "关键难点：术语、证据、边界与部署", 5)
    items = [
        ("术语粒度", "症状、舌脉、中药字段常由顿号或分号连接，拆分过细会失义，过粗会影响复用。", C.teal),
        ("证候排序", "自然语言输入需要综合关键词命中、症状舌脉匹配和本地相似度。", C.gold),
        ("安全边界", "系统只能做学习辅助，不能输出诊断结论、处方剂量或疗效承诺。", C.red),
        ("演示稳定", "Neo4j 依赖本地服务，核心检索与问答需要在 SQLite 下仍可运行。", C.coral),
    ]
    for i, (title, body, color) in enumerate(items):
        x = 0.95 + (i % 2) * 7.00
        y = 1.95 + (i // 2) * 2.20
        rect(s, x, y, 6.1, 1.62, C.paper, C.line, radius=True)
        oval(s, x + 0.35, y + 0.32, 0.36, color)
        text_box(s, x + 0.88, y + 0.28, 2.2, 0.28, title, 20, C.ink, True, PP_ALIGN.LEFT, FONT_UI)
        text_box(s, x + 0.40, y + 0.88, 5.15, 0.38, body, 14.8, C.muted, False, PP_ALIGN.LEFT, FONT_BODY)
    text_box(s, 1.15, 7.05, 13.40, 0.28, "应对思路：先保证结构化数据可信，再在可解释范围内增强问答体验。", 18, C.teal, True, PP_ALIGN.CENTER, FONT_UI)


def slide_position(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "01 定位", "系统定位：辅助学习与知识检索，而非临床诊断", 6)
    titles = [("输入", "疾病、症状、舌脉、关键词"), ("处理", "图谱召回、规则排序、证据组织"), ("输出", "候选证型、诊疗链、追问建议")]
    for i, (t, b) in enumerate(titles):
        x = 1.10 + i * 4.75
        rect(s, x, 2.02, 3.80, 2.15, C.paper, C.line, radius=True)
        text_box(s, x + 0.25, 2.42, 3.3, 0.32, t, 24, [C.teal, C.gold, C.red][i], True, PP_ALIGN.CENTER, FONT_TITLE)
        text_box(s, x + 0.35, 3.12, 3.1, 0.36, b, 15.5, C.ink, False, PP_ALIGN.CENTER, FONT_BODY)
        if i < 2:
            connector(s, x + 3.95, 3.10, x + 4.55, 3.10, C.teal, 2.0)
    rect(s, 2.08, 5.55, 11.55, 1.18, C.mint, C.line, radius=True)
    text_box(s, 2.40, 5.90, 10.9, 0.30, "系统边界：不提供处方剂量、不替代医生面诊、不声称临床诊断准确率。", 19, C.red, True, PP_ALIGN.CENTER, FONT_UI)


def slide_data_sources(prs, counts):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "02 数据", "数据来源：524 份病历诊断单 + 17 条线上结构化知识", 8)
    photo(s, asset("hospital_data_entry"), 0.90, 1.78, 5.80, 3.95, border=True)
    metric(s, 7.10, 1.85, 1.70, "524", "医院病历诊断单", C.teal)
    metric(s, 9.12, 1.85, 1.70, "17", "线上诊疗知识", C.coral)
    metric(s, 11.14, 1.85, 1.70, str(counts["diagnosis_records"]), "诊疗样本总数", C.gold)
    metric(s, 13.16, 1.85, 1.70, str(counts["triples"]), "三元组", C.red)
    rows = [
        ["来源", "规模", "用途"],
        ["重庆市医院病历诊断单", "524", "抽取真实诊疗字段，形成结构化样本"],
        ["线上整理诊疗知识", "17", "补充经典诊疗链和测试基准"],
    ]
    table(s, 7.10, 3.82, 7.78, 1.62, rows, [2.65, 1.0, 4.13], font_size=12)
    source_note(s, "图源：Wikimedia Commons - A technician enters data into a computer at Gorgas Army Hospital")


def slide_data_pipeline(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "02 数据", "数据处理：从病历文本到可建图字段", 9)
    steps = ["原始病历", "字段合并", "诊断抽取", "症状归并", "舌脉抽取", "方药识别", "实体去重", "三元组生成"]
    for i, step in enumerate(steps):
        x = 0.95 + (i % 4) * 3.72
        y = 2.10 + (i // 4) * 1.55
        rect(s, x, y, 2.75, 0.82, C.paper if i % 2 else C.mint, C.line, radius=True)
        text_box(s, x + 0.18, y + 0.28, 2.38, 0.18, step, 15.5, C.ink, True, PP_ALIGN.CENTER, FONT_UI)
        if i % 4 != 3:
            connector(s, x + 2.82, y + 0.41, x + 3.20, y + 0.41, C.teal, 1.6)
    rect(s, 1.10, 6.05, 13.60, 0.92, C.paper, C.line, radius=True)
    text_box(s, 1.45, 6.34, 12.9, 0.25, "保留来源行号、剔除空值、合并同名实体，避免把无依据经验判断写入推理规则。", 17, C.teal, True, PP_ALIGN.CENTER, FONT_UI)


def slide_data_chart(prs, disease, entity):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "02 数据", "数据分布：样本集中在月经病相关场景", 10)
    colors = [C.teal, C.gold, C.coral, C.red, C.blue_2]
    bar_chart(s, 0.95, 2.05, 6.40, [(str(a), int(b)) for a, b in disease], max(v for _, v in disease), "诊疗样本疾病分布 TOP 8", colors)
    bar_chart(s, 8.25, 2.05, 5.85, [(str(a), int(b)) for a, b in entity[:7]], max(v for _, v in entity[:7]), "知识实体类型分布", colors)
    rect(s, 1.35, 7.02, 12.85, 0.70, C.paper, C.line, radius=True)
    text_box(s, 1.70, 7.24, 12.15, 0.20, "答辩口径：当前评测强调工程闭环与可解释候选，不泛化为全部妇科疾病的临床诊断能力。", 14.5, C.red, True, PP_ALIGN.CENTER, FONT_UI)


def slide_data_governance(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "02 数据", "数据严谨性：结构化、脱敏、可追溯", 11)
    rows = [
        ["原则", "具体处理"],
        ["不展示身份信息", "答辩稿只展示聚合统计，不呈现姓名、联系方式等患者身份信息"],
        ["保留来源记录", "诊疗样本保留 source_id 与 row_index，方便定位来源行"],
        ["标准化字段", "统一映射到疾病、证型、症状、舌脉、治法、方剂、中药"],
        ["边界说明", "系统输出包含非诊断声明与风险提示"],
    ]
    table(s, 1.05, 1.92, 13.80, 3.78, rows, [3.0, 10.8], font_size=13, head=C.blue)
    text_box(s, 1.25, 6.55, 13.20, 0.32, "数据层严谨性是后续图谱构建、问答推理和实验分析可信的前提。", 19, C.teal, True, PP_ALIGN.CENTER, FONT_TITLE)


def slide_tech_stack(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "03 技术", "技术路线：轻量 Web 架构 + 图谱增强问答", 13)
    labels = [
        ("前端呈现", "HTML / CSS / JS / ECharts", C.teal),
        ("服务接口", "Flask 路由与 JSON 响应", C.gold),
        ("业务逻辑", "检索、问答、收藏、统计", C.coral),
        ("数据存储", "SQLite 主存储 + Neo4j 可视化", C.red),
    ]
    for i, (a, b, color) in enumerate(labels):
        y = 1.92 + i * 1.20
        rect(s, 1.00, y, 6.05, 0.84, C.paper if i % 2 else C.mint, C.line, radius=True)
        oval(s, 1.30, y + 0.24, 0.34, color)
        text_box(s, 1.85, y + 0.22, 1.55, 0.25, a, 16.5, C.ink, True, PP_ALIGN.LEFT, FONT_UI)
        text_box(s, 3.55, y + 0.24, 3.0, 0.22, b, 14, C.muted, False, PP_ALIGN.LEFT, FONT_BODY)
    photo(s, asset("open_knowledge_visualization"), 8.00, 1.75, 6.45, 4.72, border=True)
    source_note(s, "图源：Wikimedia Commons - WikiGraphers Visualizing Open Knowledge Project")


def slide_architecture(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "03 实现", "系统架构：前端交互、业务推理与数据存储分层", 14)
    layers = [
        ("表示层", "浏览器页面、模块切换、图谱渲染"),
        ("接口层", "Flask 路由、参数校验、统一错误响应"),
        ("业务层", "知识检索、问答推理、收藏复盘、统计分析"),
        ("数据层", "SQLite 持久化、Neo4j 图谱展示、资源索引"),
    ]
    for i, (name, desc) in enumerate(layers):
        y = 1.86 + i * 1.10
        rect(s, 2.15, y, 11.70, 0.72, C.paper if i % 2 else C.mint, C.line, radius=True)
        text_box(s, 2.55, y + 0.23, 1.55, 0.18, name, 15, C.teal, True, PP_ALIGN.LEFT, FONT_UI)
        text_box(s, 4.30, y + 0.23, 8.8, 0.18, desc, 14.2, C.ink, False, PP_ALIGN.LEFT, FONT_BODY)
    text_box(s, 2.20, 6.70, 11.50, 0.32, "架构价值：SQLite 保证核心流程稳定，Neo4j 作为图谱可视化增强层。", 18, C.red, True, PP_ALIGN.CENTER, FONT_UI)


def slide_ontology(prs, entity):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "03 实现", "领域本体：保留“疾病-证型-证据-方药”层级", 15)
    chain = [("疾病", C.teal), ("证型", C.coral), ("症状/舌脉", C.gold), ("治法", C.blue_2), ("方剂", C.red), ("中药", C.teal)]
    for i, (label, color) in enumerate(chain):
        x = 1.00 + i * 2.35
        y = 2.25 + (0.28 if i % 2 else 0)
        oval(s, x, y, 1.02, color)
        text_box(s, x + 0.08, y + 0.39, 0.86, 0.18, label, 11, RGBColor(255, 255, 255), True, PP_ALIGN.CENTER, FONT_UI)
        if i < len(chain) - 1:
            connector(s, x + 1.05, y + 0.51, x + 2.20, 2.25 + (0.28 if (i + 1) % 2 else 0) + 0.51, C.line, 1.6)
    rows = [["实体类型", "数量"]] + [[str(k), str(v)] for k, v in entity[:7]]
    table(s, 5.55, 4.42, 4.80, 2.35, rows, [2.55, 2.25], font_size=12.2)
    text_box(s, 1.00, 4.78, 3.70, 0.72, "关系类型\n属证型 / 有症状 / 见舌脉 / 宜治法 / 用方剂 / 含中药", 17, C.teal, True, PP_ALIGN.LEFT, FONT_UI, line_spacing=1.1)


def slide_database(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "03 实现", "数据库设计：让知识、问答和收藏都可追溯", 16)
    nodes = [
        ("knowledge_sources", 1.15, 2.10),
        ("diagnosis_records", 4.00, 2.10),
        ("entities", 6.95, 2.10),
        ("triples", 9.70, 2.10),
        ("qa_sessions", 2.05, 4.90),
        ("favorites", 4.90, 4.90),
        ("term_explanations", 7.75, 4.90),
        ("operation_logs", 10.80, 4.90),
    ]
    for name, x, y in nodes:
        rect(s, x, y, 2.08, 0.72, C.paper, C.line, radius=True)
        text_box(s, x + 0.10, y + 0.24, 1.88, 0.16, name, 11.2, C.ink, True, PP_ALIGN.CENTER, FONT_EN)
    connector(s, 3.25, 2.46, 4.00, 2.46, C.teal, 1.4)
    connector(s, 6.08, 2.46, 6.95, 2.46, C.teal, 1.4)
    connector(s, 9.03, 2.46, 9.70, 2.46, C.teal, 1.4)
    connector(s, 4.13, 5.26, 4.90, 5.26, C.coral, 1.4)
    connector(s, 8.80, 2.85, 8.80, 4.90, C.gold, 1.2)
    rect(s, 1.15, 6.55, 12.9, 0.62, C.mint, C.line, radius=True)
    text_box(s, 1.50, 6.75, 12.15, 0.20, "设计重点：诊疗记录保留来源，三元组保留 source_record_id，问答和收藏形成复盘闭环。", 15.5, C.teal, True, PP_ALIGN.CENTER, FONT_UI)


def slide_kg_results(prs, rel):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "03 实现", "图谱构建：8728 条三元组支撑关系检索", 17)
    photo(s, asset("network_visualization"), 8.45, 1.68, 5.78, 4.35, border=True)
    bar_chart(s, 0.95, 2.10, 6.60, [(str(a), int(b)) for a, b in rel], max(v for _, v in rel), "关系类型分布", [C.teal, C.coral, C.gold, C.red, C.blue_2])
    text_box(s, 1.20, 6.70, 13.0, 0.32, "构建策略：实体按类型去重，关系保留来源记录，Neo4j 同步失败不影响 SQLite 主流程。", 17, C.teal, True, PP_ALIGN.CENTER, FONT_UI)
    source_note(s, "图源：Wikimedia Commons - Network Visualization")


def slide_graphrag(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "03 实现", "GraphRAG 问答：把自然语言输入约束在本地图谱证据内", 18)
    steps = [("输入整理", "描述 + 症状 + 舌脉 + 历史上下文"), ("多层召回", "实体命中 / 模糊检索 / 字符向量"), ("候选排序", "症状命中 + 舌脉命中 + 图谱路径"), ("证据输出", "候选证型 / 方药链 / 追问 / 安全提示")]
    for i, (t, b) in enumerate(steps):
        x = 1.05 + i * 3.55
        rect(s, x, 2.20, 2.78, 1.62, C.paper if i % 2 else C.mint, C.line, radius=True)
        text_box(s, x + 0.18, 2.55, 2.42, 0.28, t, 18, [C.teal, C.gold, C.coral, C.red][i], True, PP_ALIGN.CENTER, FONT_UI)
        text_box(s, x + 0.22, 3.10, 2.34, 0.32, b, 12.8, C.ink, False, PP_ALIGN.CENTER, FONT_BODY)
        if i < 3:
            connector(s, x + 2.85, 3.02, x + 3.42, 3.02, C.teal, 1.5)
    rect(s, 2.05, 5.30, 11.85, 1.02, C.paper, C.line, radius=True)
    text_box(s, 2.35, 5.62, 11.2, 0.25, "输出不是一段自由文本，而是带有候选、依据、链路和边界提示的结构化结果。", 18, C.red, True, PP_ALIGN.CENTER, FONT_UI)


def slide_scoring(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "03 实现", "候选证型评分：规则命中与本地相似度共同作用", 19)
    rect(s, 1.15, 1.90, 13.55, 0.90, C.paper, C.line, radius=True)
    text_box(s, 1.50, 2.22, 12.80, 0.24, "候选得分 = 关键词命中 + 症状命中 + 舌脉命中 + 字符片段向量相似度 + 图谱路径完整度", 18, C.teal, True, PP_ALIGN.CENTER, FONT_UI)
    blocks = [
        ("精确匹配", "疾病、证型、方剂、中药直接命中"),
        ("模糊检索", "实体名称和说明中包含关键词"),
        ("向量召回", "字符片段计数与余弦相似度"),
        ("图谱路径", "疾病到中药的完整证据链"),
    ]
    for i, (t, b) in enumerate(blocks):
        x = 1.20 + i * 3.55
        rect(s, x, 3.70, 2.85, 1.55, C.mint if i % 2 == 0 else C.paper, C.line, radius=True)
        text_box(s, x + 0.22, 4.03, 2.42, 0.25, t, 17, [C.teal, C.gold, C.coral, C.red][i], True, PP_ALIGN.CENTER, FONT_UI)
        text_box(s, x + 0.24, 4.62, 2.38, 0.30, b, 12.3, C.ink, False, PP_ALIGN.CENTER, FONT_BODY)
    text_box(s, 1.25, 6.70, 13.2, 0.30, "该指标用于工程可解释排序，不等同于临床诊断准确率。", 18, C.red, True, PP_ALIGN.CENTER, FONT_TITLE)


def slide_ui_modules(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "03 实现", "前端模块：数据看板、知识检索、问答、图谱与收藏", 20)
    modules = [("数据看板", "统计样本、实体、三元组"), ("知识检索", "关键词精确/模糊检索"), ("诊疗问答", "候选证型与证据链"), ("图谱浏览", "全图与局部关系"), ("收藏复盘", "保存问答摘要")]
    for i, (t, b) in enumerate(modules):
        x = 0.95 + i * 2.95
        rect(s, x, 2.10, 2.35, 2.25, C.paper if i % 2 else C.mint, C.line, radius=True)
        oval(s, x + 0.82, 2.45, 0.58, [C.teal, C.gold, C.coral, C.red, C.blue_2][i])
        text_box(s, x + 0.20, 3.22, 1.95, 0.25, t, 16, C.ink, True, PP_ALIGN.CENTER, FONT_UI)
        text_box(s, x + 0.20, 3.72, 1.95, 0.30, b, 11.5, C.muted, False, PP_ALIGN.CENTER, FONT_BODY)
    rect(s, 1.30, 6.08, 13.05, 0.78, C.paper, C.line, radius=True)
    text_box(s, 1.65, 6.34, 12.35, 0.22, "页面不是展示型静态网页，而是围绕问答、检索和复盘形成学习闭环。", 17, C.teal, True, PP_ALIGN.CENTER, FONT_UI)


def slide_graph_browser(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "03 实现", "图谱浏览：支持全图与局部三跳关系展示", 21)
    photo(s, asset("medical_knowledge_graph"), 0.95, 1.88, 5.10, 3.95, border=True)
    nodes = [("痛经", 8.0, 2.2, C.teal), ("寒凝血瘀证", 9.75, 1.75, C.coral), ("畏寒肢冷", 11.55, 2.35, C.gold), ("少腹逐瘀汤", 10.05, 3.85, C.red), ("延胡索", 12.20, 4.45, C.teal)]
    for a, b in [(0,1),(1,2),(1,3),(3,4)]:
        x1,y1,_c1 = nodes[a][1],nodes[a][2],nodes[a][3]
        x2,y2,_c2 = nodes[b][1],nodes[b][2],nodes[b][3]
        connector(s, x1+0.42,y1+0.42,x2+0.42,y2+0.42,C.line,1.4)
    for label,x,y,color in nodes:
        oval(s, x, y, 0.84, color)
        text_box(s, x-0.04, y+0.33, 0.92, 0.14, label, 8.6, RGBColor(255,255,255), True, PP_ALIGN.CENTER, FONT_UI)
    text_box(s, 7.65, 6.15, 5.2, 0.28, "点击节点后复用实体详情接口，显示说明、来源和图片信息。", 15.5, C.teal, True, PP_ALIGN.CENTER, FONT_UI)
    source_note(s, "图源：Wikimedia Commons - Medical knowledge graph visualization")


def slide_safety(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "03 实现", "安全提示与收藏复盘：让结果有边界、可沉淀", 22)
    rows = [["风险信号", "提示策略"], ["妊娠期出血", "建议尽快线下妇产科就诊"], ["大量异常出血", "提示急诊或线下评估"], ["剧烈腹痛", "不依赖问答系统判断"], ["感染表现", "建议线下妇科检查"]]
    table(s, 0.95, 2.00, 6.40, 3.65, rows, [2.25, 4.15], font_size=13, head=C.red)
    rect(s, 8.05, 2.00, 5.95, 3.65, C.paper, C.line, radius=True)
    text_box(s, 8.45, 2.45, 5.2, 0.32, "收藏复盘", 22, C.teal, True, PP_ALIGN.LEFT, FONT_TITLE)
    bullets(s, 8.45, 3.20, 4.75, ["问答会话写入 qa_sessions", "收藏摘要写入 favorites", "按时间倒序查看，可删除记录"], 16, 0.55)
    text_box(s, 1.20, 6.72, 13.1, 0.28, "学术边界：验证知识组织与交互流程，不验证临床诊断准确率。", 18, C.red, True, PP_ALIGN.CENTER, FONT_UI)


def slide_test_strategy(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "04 实验", "测试设计：覆盖数据一致性和核心业务流程", 24)
    rows = [["测试范围", "代表内容", "判断依据"], ["数据与检索", "统计接口、症状选项、疾病/方剂检索", "返回结构与知识点命中"], ["诊疗问答", "痛经辨证、最终推理、安全提示、追问生成", "候选证型与证据链"], ["图谱与收藏", "全图加载、局部过滤、知识卡片、收藏增删", "接口状态与记录持久化"]]
    table(s, 1.02, 1.95, 13.80, 3.48, rows, [3.0, 5.75, 5.05], font_size=12.6, head=C.blue)
    text_box(s, 1.28, 6.35, 13.25, 0.34, "测试不编造吞吐量、响应时间百分位或临床准确率，保持与本科设计目标一致。", 19, C.red, True, PP_ALIGN.CENTER, FONT_TITLE)


def slide_qa_case(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "04 实验", "典型问答案例：痛经寒凝血瘀证的可解释返回", 25)
    rect(s, 0.95, 1.75, 6.20, 5.10, C.paper, C.line, radius=True)
    text_box(s, 1.35, 2.15, 5.25, 0.30, "输入描述", 22, C.teal, True, PP_ALIGN.LEFT, FONT_TITLE)
    text_box(s, 1.35, 2.78, 5.20, 0.68, "经期小腹冷痛，得热痛减，经血色黯有块，畏寒肢冷，舌黯，脉沉紧", 18, C.ink, False, PP_ALIGN.LEFT, FONT_BODY)
    bullets(s, 1.35, 4.15, 5.20, ["候选：痛经 - 寒凝血瘀证", "匹配度：中（60%）", "治法：温经散寒，化瘀止痛", "方剂：少腹逐瘀汤"], 16, 0.52)
    rect(s, 8.00, 1.75, 6.20, 5.10, C.paper, C.line, radius=True)
    text_box(s, 8.38, 2.15, 5.45, 0.30, "证据链", 22, C.teal, True, PP_ALIGN.LEFT, FONT_TITLE)
    for i, lab in enumerate(["痛经", "寒凝血瘀证", "少腹逐瘀汤"]):
        x = 8.55 + i * 1.85
        rect(s, x, 3.10, 1.48, 0.64, C.mint if i != 1 else C.paper, C.line, radius=True)
        text_box(s, x + 0.08, 3.32, 1.32, 0.14, lab, 11.3, C.ink, True, PP_ALIGN.CENTER, FONT_UI)
        if i < 2:
            connector(s, x + 1.52, 3.42, x + 1.78, 3.42, C.teal, 1.4)
    text_box(s, 8.55, 4.50, 5.10, 0.28, "命中证据：畏寒肢冷 / 舌黯 / 脉沉紧", 16, C.ink, True, PP_ALIGN.LEFT, FONT_UI)
    rect(s, 8.55, 5.50, 5.05, 0.56, C.mint, C.line, radius=True)
    text_box(s, 8.80, 5.70, 4.55, 0.14, "不提供剂量和处方执行建议", 12.5, C.red, True, PP_ALIGN.CENTER, FONT_UI)


def slide_results(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "04 实验", "测试结果：核心流程达到毕业设计演示要求", 26)
    cards = [("数据与检索", "T1-T5", "5/5 通过", C.teal), ("诊疗问答", "T6-T9", "4/4 通过", C.gold), ("图谱与收藏", "T10-T14", "5/5 通过", C.red)]
    for i, (name, tests, result, color) in enumerate(cards):
        x = 1.05 + i * 4.65
        rect(s, x, 1.92, 3.80, 1.50, C.paper, C.line, radius=True)
        text_box(s, x + 0.20, 2.22, 3.40, 0.28, name, 19, color, True, PP_ALIGN.CENTER, FONT_TITLE)
        text_box(s, x + 0.35, 2.88, 1.25, 0.20, tests, 12, C.muted, False, PP_ALIGN.CENTER, FONT_EN)
        text_box(s, x + 1.65, 2.84, 1.75, 0.25, result, 14, C.ink, True, PP_ALIGN.CENTER, FONT_UI)
    rows = [["分析维度", "结果说明"], ["数据层", "能从结构化数据生成诊疗记录、实体和三元组"], ["检索层", "疾病、方剂、中药等关键词可返回实体详情"], ["问答层", "本地规则可召回候选证型并展示证据链"], ["图谱层", "Neo4j 可用时支持全图和局部子图，不可用时不阻断核心功能"]]
    table(s, 1.10, 4.30, 13.55, 2.30, rows, [2.4, 11.15], font_size=12.4)


def slide_summary(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "05 总结", "论文总结：完成从真实数据到图谱问答系统的闭环", 28)
    flow = ["数据收集", "标准化处理", "图谱构建", "系统实现", "功能测试"]
    for i, lab in enumerate(flow):
        x = 1.05 + i * 2.78
        rect(s, x, 2.35, 2.1, 0.72, C.mint if i % 2 == 0 else C.paper, C.line, radius=True)
        text_box(s, x + 0.12, 2.60, 1.86, 0.16, lab, 14, C.ink, True, PP_ALIGN.CENTER, FONT_UI)
        if i < len(flow) - 1:
            connector(s, x + 2.12, 2.71, x + 2.55, 2.71, C.teal, 1.5)
    bullets(s, 1.30, 4.15, 12.6, ["构建了中医妇科小规模领域知识库，并保留数据来源与结构化字段。", "围绕疾病、证型、症状、舌脉、治法、方剂和中药建立可追溯关系链。", "实现数据看板、知识检索、诊疗问答、图谱浏览和收藏复盘等可演示功能。"], 17, 0.62)
    text_box(s, 1.10, 7.12, 13.5, 0.30, "结论：项目达到本科毕业设计对系统分析、设计、实现与测试的完整性要求。", 18, C.red, True, PP_ALIGN.CENTER, FONT_TITLE)


def slide_limitations(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "05 总结", "局限性与后续改进方向", 29)
    rows = [["当前局限", "改进方向"], ["样本集中在部分妇科月经病场景", "扩充更多疾病、证型、方剂和随访记录"], ["规则与字符相似度难以完整理解医学语义", "引入规范同义词表、术语映射和离线评测集"], ["Neo4j 依赖本地服务启动", "增加自动检查、降级展示和部署脚本"], ["未实现账号体系与权限隔离", "补充用户登录、个人收藏和数据权限管理"]]
    table(s, 1.00, 2.00, 14.0, 3.95, rows, [6.1, 7.9], font_size=12.5, head=C.coral)
    text_box(s, 1.2, 6.80, 13.3, 0.30, "后续工作应优先补数据质量与评测体系，再考虑更复杂模型。", 19, C.teal, True, PP_ALIGN.CENTER, FONT_TITLE)


def slide_refs_thanks(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    photo(s, asset("graduation_ceremony"), 0, 0, SLIDE_W, SLIDE_H, darken=0.62)
    rect(s, 0, 0, SLIDE_W, SLIDE_H, C.dark, C.dark, transparency=45)
    rings(s, 13.85, 1.25, 2.6, 8, RGBColor(255, 255, 255))
    text_box(s, 0.98, 0.80, 4.2, 0.40, "参考与致谢", 23, RGBColor(235, 242, 244), True, PP_ALIGN.LEFT, FONT_TITLE)
    text_box(s, 0.98, 1.55, 5.8, 0.68, "感谢各位老师\n批评指正", 37, RGBColor(255, 255, 255), True, PP_ALIGN.LEFT, FONT_TITLE, line_spacing=0.92)
    rect(s, 0.98, 3.28, 8.05, 2.55, RGBColor(255,255,255), RGBColor(255,255,255), radius=True, transparency=8)
    refs = [
        "[7] 周涛, 常凯. 基于 Neo4j 的中医妇科知识图谱构建研究.",
        "[20] 戴建光等. RAG 驱动的自然资源与规划智能问答系统构建.",
        "[22] Gao F, Xu S, Hao W, et al. KA-RAG.",
        "图片来源：Wikimedia Commons，详见 online_assets/sources.json。",
    ]
    for i, ref in enumerate(refs):
        text_box(s, 1.30, 3.65 + i * 0.42, 7.2, 0.22, ref, 12.2, C.ink, False, PP_ALIGN.LEFT, FONT_BODY)
    text_box(s, 13.95, 8.34, 0.48, 0.16, "30", 11, RGBColor(255, 255, 255), True, PP_ALIGN.CENTER, FONT_EN)
    source_note(s, "图源：Wikimedia Commons - University Graduation Ceremony", 0.98, 8.25, 7.0)


def build():
    counts, entity, rel, disease, syndrome = stats()
    prs = Presentation()
    prs.slide_width = emu(SLIDE_W)
    prs.slide_height = emu(SLIDE_H)
    slide_cover(prs)                                                         # 1
    slide_toc(prs)                                                           # 2
    section(prs.slides.add_slide(prs.slide_layouts[6]), "01", "课题背景及难点", "明确知识图谱化的价值、难点和系统边界。", asset("tcm_herbs_landscape"), 3)
    slide_background(prs)                                                    # 4
    slide_challenges(prs)                                                    # 5
    slide_position(prs)                                                      # 6
    section(prs.slides.add_slide(prs.slide_layouts[6]), "02", "数据收集与处理", "以医院病历诊断单为主，以线上诊疗知识为补充。", asset("hospital_data_entry"), 7)
    slide_data_sources(prs, counts)                                          # 8
    slide_data_pipeline(prs)                                                 # 9
    slide_data_chart(prs, disease, entity)                                   # 10
    slide_data_governance(prs)                                               # 11
    section(prs.slides.add_slide(prs.slide_layouts[6]), "03", "相关技术及实现", "围绕 SQLite、Neo4j、Flask 与 GraphRAG 说明系统落地。", asset("network_visualization"), 12)
    slide_tech_stack(prs)                                                    # 13
    slide_architecture(prs)                                                  # 14
    slide_ontology(prs, entity)                                              # 15
    slide_database(prs)                                                      # 16
    slide_kg_results(prs, rel)                                               # 17
    slide_graphrag(prs)                                                      # 18
    slide_scoring(prs)                                                       # 19
    slide_ui_modules(prs)                                                    # 20
    slide_graph_browser(prs)                                                 # 21
    slide_safety(prs)                                                        # 22
    section(prs.slides.add_slide(prs.slide_layouts[6]), "04", "实验结果与分析", "以功能测试与典型问答案例验证系统可用性。", asset("open_knowledge_visualization"), 23)
    slide_test_strategy(prs)                                                 # 24
    slide_qa_case(prs)                                                       # 25
    slide_results(prs)                                                       # 26
    section(prs.slides.add_slide(prs.slide_layouts[6]), "05", "论文总结与展望", "总结成果、局限和后续改进方向。", asset("tcm_lecture_hall"), 27)
    slide_summary(prs)                                                       # 28
    slide_limitations(prs)                                                   # 29
    slide_refs_thanks(prs)                                                   # 30
    prs.save(PPTX_PATH)
    return counts


if __name__ == "__main__":
    counts = build()
    print(PPTX_PATH)
    print(f"slides=30 records={counts['diagnosis_records']} entities={counts['entities']} triples={counts['triples']}")
