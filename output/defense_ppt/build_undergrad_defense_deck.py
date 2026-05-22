# -*- coding: utf-8 -*-
from __future__ import annotations

import math
import random
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE, MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.util import Inches, Pt


BASE_DIR = Path(r"D:\PythonProject\bishe")
OUT_DIR = BASE_DIR / "output" / "defense_ppt"
ASSET_DIR = OUT_DIR / "assets"
PPTX_PATH = OUT_DIR / "中医妇科疾病诊疗知识图谱系统_本科毕业答辩_30页.pptx"

FIG_DIR = BASE_DIR / "output" / "doc" / "figures"
DB_PATH = BASE_DIR / "backend" / "data" / "tcm_gyn_system.db"
HERB_DIR = BASE_DIR / "static" / "images" / "herbs"

SLIDE_W_IN = 13.333
SLIDE_H_IN = 7.5

FONT = "Microsoft YaHei"
FONT_HEAD = "Microsoft YaHei UI"


@dataclass(frozen=True)
class Theme:
    bg: RGBColor = RGBColor(250, 252, 251)
    paper: RGBColor = RGBColor(255, 255, 255)
    ink: RGBColor = RGBColor(31, 42, 51)
    muted: RGBColor = RGBColor(96, 112, 124)
    teal: RGBColor = RGBColor(0, 109, 119)
    teal_2: RGBColor = RGBColor(42, 157, 143)
    mint: RGBColor = RGBColor(237, 246, 249)
    coral: RGBColor = RGBColor(226, 149, 120)
    red: RGBColor = RGBColor(180, 44, 58)
    gold: RGBColor = RGBColor(224, 159, 62)
    line: RGBColor = RGBColor(214, 225, 226)
    gray: RGBColor = RGBColor(240, 244, 245)
    dark: RGBColor = RGBColor(23, 60, 64)


T = Theme()


def emu(value: float):
    return Inches(value)


def rgb(hex_color: str) -> RGBColor:
    value = hex_color.strip().lstrip("#")
    return RGBColor(int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))


def fill(shape, color: RGBColor, transparency: int = 0):
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.fill.transparency = transparency


def line(shape, color: RGBColor, width: float = 0.8, transparency: int = 0):
    shape.line.color.rgb = color
    shape.line.width = Pt(width)
    shape.line.transparency = transparency


def set_text(
    shape,
    text: str,
    size: float,
    color: RGBColor = T.ink,
    bold: bool = False,
    align: PP_ALIGN | None = None,
    font: str = FONT,
    valign: MSO_ANCHOR | None = None,
    line_spacing: float | None = None,
    fit: bool = True,
):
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


def add_text(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    size: float,
    color: RGBColor = T.ink,
    bold: bool = False,
    align: PP_ALIGN | None = None,
    font: str = FONT,
    valign: MSO_ANCHOR | None = None,
    line_spacing: float | None = None,
    fit: bool = True,
):
    box = slide.shapes.add_textbox(emu(x), emu(y), emu(w), emu(h))
    return set_text(box, text, size, color, bold, align, font, valign, line_spacing, fit)


def add_rect(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    fill_color: RGBColor = T.paper,
    line_color: RGBColor = T.line,
    radius: bool = False,
    line_width: float = 0.8,
    transparency: int = 0,
):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(shape_type, emu(x), emu(y), emu(w), emu(h))
    fill(shp, fill_color, transparency)
    line(shp, line_color, line_width)
    return shp


def add_circle(slide, x: float, y: float, d: float, color: RGBColor, line_color: RGBColor | None = None):
    shp = slide.shapes.add_shape(MSO_SHAPE.OVAL, emu(x), emu(y), emu(d), emu(d))
    fill(shp, color)
    line(shp, line_color or color, 0.8)
    return shp


def add_connector(slide, x1: float, y1: float, x2: float, y2: float, color: RGBColor = T.line, width: float = 1.0):
    conn = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, emu(x1), emu(y1), emu(x2), emu(y2))
    conn.line.color.rgb = color
    conn.line.width = Pt(width)
    return conn


def add_arrow(slide, x1: float, y1: float, x2: float, y2: float, color: RGBColor = T.teal, width: float = 1.2):
    conn = add_connector(slide, x1, y1, x2, y2, color, width)
    conn.line.end_arrowhead = True
    return conn


def add_page_bg(slide):
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = T.bg
    add_rect(slide, 0, 0, SLIDE_W_IN, 0.16, T.teal, T.teal)


def add_header(slide, section: str, title: str, page_no: int):
    add_page_bg(slide)
    add_text(slide, 0.55, 0.36, 1.25, 0.28, section, 8.5, T.teal, True, PP_ALIGN.LEFT)
    add_text(slide, 0.55, 0.68, 9.8, 0.46, title, 22.5, T.ink, True, PP_ALIGN.LEFT, FONT_HEAD)
    add_text(slide, 10.7, 0.48, 1.65, 0.26, "本科毕业设计答辩", 8.5, T.muted, False, PP_ALIGN.RIGHT)
    add_footer(slide, page_no)


def add_footer(slide, page_no: int):
    add_connector(slide, 0.55, 7.08, 12.78, 7.08, T.line, 0.7)
    add_text(slide, 0.55, 7.16, 4.8, 0.18, "中医妇科疾病诊疗知识图谱系统的设计与实现", 6.6, T.muted, False, PP_ALIGN.LEFT)
    add_circle(slide, 12.40, 7.04, 0.32, T.teal)
    add_text(slide, 12.40, 7.085, 0.32, 0.13, f"{page_no:02d}", 7.3, RGBColor(255, 255, 255), True, PP_ALIGN.CENTER)


def add_caption(slide, x: float, y: float, w: float, text: str):
    add_text(slide, x, y, w, 0.18, text, 7.4, T.muted, False, PP_ALIGN.CENTER)


def add_bullets(slide, x: float, y: float, w: float, bullets: list[str], size: float = 13.2, gap: float = 0.52):
    for idx, item in enumerate(bullets):
        yy = y + idx * gap
        add_circle(slide, x, yy + 0.09, 0.10, T.coral)
        add_text(slide, x + 0.18, yy, w - 0.18, 0.38, item, size, T.ink, False, PP_ALIGN.LEFT, line_spacing=1.04)


def add_kicker(slide, x: float, y: float, text: str, color: RGBColor = T.teal):
    add_rect(slide, x, y, 1.25, 0.28, T.mint, color, radius=True, line_width=0.8)
    add_text(slide, x + 0.06, y + 0.065, 1.13, 0.10, text, 7.5, color, True, PP_ALIGN.CENTER)


def add_metric(slide, x: float, y: float, w: float, h: float, value: str, label: str, accent: RGBColor = T.teal):
    add_rect(slide, x, y, w, h, T.paper, T.line, radius=True)
    add_text(slide, x + 0.10, y + 0.15, w - 0.20, h * 0.38, value, 24, accent, True, PP_ALIGN.CENTER, FONT_HEAD)
    add_text(slide, x + 0.12, y + h * 0.58, w - 0.24, h * 0.28, label, 8.8, T.muted, False, PP_ALIGN.CENTER)


def add_table(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    rows: list[list[str]],
    col_widths: list[float] | None = None,
    header_fill: RGBColor = T.teal,
    font_size: float = 8.2,
):
    table_shape = slide.shapes.add_table(len(rows), len(rows[0]), emu(x), emu(y), emu(w), emu(h))
    table = table_shape.table
    if col_widths:
        for idx, cw in enumerate(col_widths):
            table.columns[idx].width = emu(cw)
    for r_idx, row in enumerate(rows):
        for c_idx, text in enumerate(row):
            cell = table.cell(r_idx, c_idx)
            cell.text = text
            cell.margin_left = Inches(0.04)
            cell.margin_right = Inches(0.04)
            cell.margin_top = Inches(0.02)
            cell.margin_bottom = Inches(0.02)
            cell.fill.solid()
            if r_idx == 0:
                cell.fill.fore_color.rgb = header_fill
                color = RGBColor(255, 255, 255)
                bold = True
            else:
                cell.fill.fore_color.rgb = T.paper if r_idx % 2 else T.mint
                color = T.ink
                bold = False
            for p in cell.text_frame.paragraphs:
                p.alignment = PP_ALIGN.CENTER if r_idx == 0 else PP_ALIGN.LEFT
                for run in p.runs:
                    run.font.name = FONT
                    run.font.size = Pt(font_size if r_idx else font_size + 0.4)
                    run.font.bold = bold
                    run.font.color.rgb = color
    return table_shape


def add_picture_fit(slide, img_path: Path, x: float, y: float, w: float, h: float, border: bool = True):
    with Image.open(img_path) as im:
        iw, ih = im.size
    scale = min(w / iw, h / ih)
    pic_w = iw * scale
    pic_h = ih * scale
    px = x + (w - pic_w) / 2
    py = y + (h - pic_h) / 2
    if border:
        add_rect(slide, x, y, w, h, T.paper, T.line, radius=False, line_width=0.6)
    slide.shapes.add_picture(str(img_path), emu(px), emu(py), width=emu(pic_w), height=emu(pic_h))


def safe_font(size: int = 24):
    candidates = [
        Path(r"C:\Windows\Fonts\msyh.ttc"),
        Path(r"C:\Windows\Fonts\simhei.ttf"),
        Path(r"C:\Windows\Fonts\arial.ttf"),
    ]
    for p in candidates:
        if p.exists():
            return ImageFont.truetype(str(p), size=size)
    return ImageFont.load_default()


def create_cover_network(path: Path):
    rng = random.Random(12207980704)
    w, h = 1600, 900
    img = Image.new("RGB", (w, h), (250, 252, 251))
    draw = ImageDraw.Draw(img)
    nodes = []
    for i in range(46):
        cx = rng.randint(870, 1510)
        cy = rng.randint(90, 790)
        r = rng.choice([9, 11, 14, 17])
        nodes.append((cx, cy, r))
    for i, (x1, y1, _) in enumerate(nodes):
        close = sorted(nodes, key=lambda n: (n[0] - x1) ** 2 + (n[1] - y1) ** 2)[1:4]
        for x2, y2, _ in close:
            draw.line((x1, y1, x2, y2), fill=(190, 216, 214), width=2)
    palette = [(0, 109, 119), (42, 157, 143), (226, 149, 120), (224, 159, 62), (180, 44, 58)]
    for idx, (cx, cy, r) in enumerate(nodes):
        c = palette[idx % len(palette)]
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=c, outline=(255, 255, 255), width=3)
    font = safe_font(26)
    small = safe_font(20)
    labels = [("疾病", 1080, 260), ("证型", 1275, 190), ("症状", 1320, 425), ("方剂", 1115, 575), ("中药", 1425, 615)]
    for text, x, y in labels:
        tw = draw.textlength(text, font=font)
        draw.rounded_rectangle((x - 38, y - 20, x + tw + 38, y + 26), radius=18, fill=(255, 255, 255), outline=(214, 225, 226), width=2)
        draw.text((x, y - 12), text, fill=(31, 42, 51), font=font)
    draw.text((920, 805), "Evidence-grounded TCM gynecology knowledge graph", fill=(96, 112, 124), font=small)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)


def create_herb_strip(path: Path):
    names = ["当归", "川芎", "丹参", "延胡索", "蒲黄", "五灵脂"]
    imgs = []
    for name in names:
        found = None
        for ext in [".jpg", ".png", ".jpeg"]:
            p = HERB_DIR / f"{name}{ext}"
            if p.exists():
                found = p
                break
        if found:
            im = Image.open(found).convert("RGB")
            im.thumbnail((260, 170), Image.LANCZOS)
            canvas = Image.new("RGB", (260, 170), (255, 255, 255))
            canvas.paste(im, ((260 - im.width) // 2, (170 - im.height) // 2))
            imgs.append((name, canvas))
    font = safe_font(24)
    w = 260 * len(imgs)
    h = 220
    out = Image.new("RGB", (w, h), (250, 252, 251))
    draw = ImageDraw.Draw(out)
    for idx, (name, im) in enumerate(imgs):
        x = idx * 260
        out.paste(im, (x, 0))
        draw.rectangle((x, 0, x + 259, 169), outline=(214, 225, 226), width=2)
        tw = draw.textlength(name, font=font)
        draw.text((x + (260 - tw) / 2, 182), name, fill=(31, 42, 51), font=font)
    path.parent.mkdir(parents=True, exist_ok=True)
    out.save(path)


def collect_stats():
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    counts = {}
    for name in ["diagnosis_records", "entities", "triples", "term_explanations", "favorites", "qa_sessions"]:
        counts[name] = cur.execute(f'select count(*) from "{name}"').fetchone()[0]
    entity_counts = cur.execute(
        "select entity_type,count(*) from entities group by entity_type order by count(*) desc"
    ).fetchall()
    relation_counts = cur.execute(
        "select predicate,count(*) from triples group by predicate order by count(*) desc"
    ).fetchall()
    disease_counts = cur.execute(
        "select disease,count(*) from diagnosis_records group by disease order by count(*) desc limit 10"
    ).fetchall()
    sources = cur.execute(
        "select source_name,source_type,row_count from knowledge_sources order by id"
    ).fetchall()
    con.close()
    return {
        "counts": counts,
        "entity_counts": entity_counts,
        "relation_counts": relation_counts,
        "disease_counts": disease_counts,
        "sources": sources,
    }


def create_assets():
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    create_cover_network(ASSET_DIR / "cover_network.png")
    create_herb_strip(ASSET_DIR / "herb_strip.png")


def add_horizontal_bars(slide, x: float, y: float, w: float, data: list[tuple[str, int]], max_value: int, title: str):
    add_text(slide, x, y - 0.30, w, 0.22, title, 10.5, T.teal, True, PP_ALIGN.LEFT)
    for idx, (label, value) in enumerate(data):
        yy = y + idx * 0.34
        add_text(slide, x, yy + 0.01, 1.35, 0.18, label, 7.6, T.ink, False, PP_ALIGN.RIGHT)
        add_rect(slide, x + 1.50, yy + 0.04, w - 2.25, 0.13, T.gray, T.gray, radius=True)
        bw = (w - 2.25) * (value / max_value if max_value else 0)
        add_rect(slide, x + 1.50, yy + 0.04, bw, 0.13, [T.teal, T.teal_2, T.coral, T.gold, T.red][idx % 5], [T.teal, T.teal_2, T.coral, T.gold, T.red][idx % 5], radius=True)
        add_text(slide, x + w - 0.58, yy - 0.005, 0.55, 0.16, str(value), 7.4, T.muted, False, PP_ALIGN.RIGHT)


def add_flow_row(slide, x: float, y: float, labels: list[str], widths: list[float] | None = None, colors: list[RGBColor] | None = None):
    widths = widths or [1.55] * len(labels)
    colors = colors or [T.mint, T.paper, T.mint, T.paper, T.mint, T.paper]
    cx = x
    for idx, label in enumerate(labels):
        add_rect(slide, cx, y, widths[idx], 0.58, colors[idx % len(colors)], T.line, radius=True)
        add_text(slide, cx + 0.06, y + 0.16, widths[idx] - 0.12, 0.18, label, 9.2, T.ink, True, PP_ALIGN.CENTER)
        if idx < len(labels) - 1:
            add_arrow(slide, cx + widths[idx] + 0.08, y + 0.29, cx + widths[idx] + 0.33, y + 0.29, T.teal_2, 1.0)
        cx += widths[idx] + 0.38


def slide_cover(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = T.bg
    slide.shapes.add_picture(str(ASSET_DIR / "cover_network.png"), emu(0), emu(0), width=emu(SLIDE_W_IN), height=emu(SLIDE_H_IN))
    add_rect(slide, 0, 0, 7.15, SLIDE_H_IN, T.bg, T.bg, transparency=0)
    add_rect(slide, 0.0, 0.0, 0.22, SLIDE_H_IN, T.teal, T.teal)
    add_kicker(slide, 0.75, 0.70, "毕业设计答辩")
    add_text(slide, 0.72, 1.34, 6.0, 1.28, "中医妇科疾病诊疗\n知识图谱系统", 31, T.ink, True, PP_ALIGN.LEFT, FONT_HEAD, line_spacing=0.9)
    add_text(slide, 0.76, 2.95, 5.65, 0.36, "设计与实现", 20, T.teal, True, PP_ALIGN.LEFT, FONT_HEAD)
    add_text(slide, 0.78, 3.64, 5.45, 0.64, "基于重庆市医院病历诊断单、线上诊疗知识和本地 GraphRAG 问答流程的本科毕业设计汇报", 12.2, T.muted, False, PP_ALIGN.LEFT, line_spacing=1.12)
    rows = [("学生", "李侭中"), ("学号", "12207980704"), ("专业", "计算机科学与技术"), ("指导教师", "谭暑秋 讲师"), ("时间", "2026年05月")]
    for i, (k, v) in enumerate(rows):
        y = 4.66 + i * 0.34
        add_text(slide, 0.78, y, 0.78, 0.16, k, 7.5, T.muted, False, PP_ALIGN.LEFT)
        add_text(slide, 1.62, y - 0.01, 2.2, 0.18, v, 8.6, T.ink, True, PP_ALIGN.LEFT)
    add_text(slide, 0.78, 6.88, 4.4, 0.20, "重庆理工大学  计算机科学与工程学院", 8.3, T.teal, False, PP_ALIGN.LEFT)


def slide_toc(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_page_bg(slide)
    add_text(slide, 0.72, 0.78, 2.2, 0.54, "目录", 31, T.ink, True, PP_ALIGN.LEFT, FONT_HEAD)
    add_text(slide, 2.38, 0.96, 6.8, 0.24, "围绕背景难点、数据、技术实现、实验分析和论文总结展开", 10.8, T.muted, False, PP_ALIGN.LEFT)
    items = [
        ("01", "课题背景及难点", "为什么需要图谱化的中医妇科诊疗知识"),
        ("02", "数据收集与处理", "524份医院病历 + 17条线上结构化诊疗知识"),
        ("03", "相关技术及实现", "SQLite、Neo4j、Flask、GraphRAG与前端可视化"),
        ("04", "实验结果与分析", "功能测试、典型问答案例和系统边界"),
        ("05", "论文总结与展望", "工作成果、创新点、局限与后续改进"),
    ]
    for i, (num, title, desc) in enumerate(items):
        x = 0.95 + (i % 2) * 5.85
        y = 1.92 + (i // 2) * 1.35
        if i == 4:
            x = 3.88
            y = 5.98
        add_circle(slide, x, y, 0.52, T.mint, T.teal)
        add_text(slide, x + 0.11, y + 0.18, 0.31, 0.12, num, 8.2, T.teal, True, PP_ALIGN.CENTER)
        add_text(slide, x + 0.72, y + 0.03, 3.2, 0.24, title, 15.8, T.ink, True, PP_ALIGN.LEFT, FONT_HEAD)
        add_text(slide, x + 0.72, y + 0.40, 4.35, 0.22, desc, 8.7, T.muted, False, PP_ALIGN.LEFT)
    add_footer(slide, 2)


def section_divider(prs: Presentation, page_no: int, num: str, title: str, subtitle: str, accent: RGBColor):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = T.bg
    add_rect(slide, 0, 0, 4.3, SLIDE_H_IN, accent, accent)
    add_text(slide, 0.78, 1.18, 2.6, 0.84, num, 46, RGBColor(255, 255, 255), True, PP_ALIGN.LEFT, FONT_HEAD)
    add_text(slide, 4.95, 2.28, 6.9, 0.54, title, 30, T.ink, True, PP_ALIGN.LEFT, FONT_HEAD)
    add_text(slide, 5.00, 3.10, 6.4, 0.48, subtitle, 13.2, T.muted, False, PP_ALIGN.LEFT, line_spacing=1.08)
    for i in range(5):
        add_circle(slide, 1.00 + i * 0.45, 5.78, 0.18, [T.paper, T.mint, T.coral, T.gold, T.red][i], RGBColor(255, 255, 255))
    add_footer(slide, page_no)


def slide_background(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "01 背景", "中医妇科诊疗知识需要从文本条目转化为可追溯关系链", 3)
    add_bullets(
        slide,
        0.78,
        1.62,
        5.2,
        [
            "疾病、证型、症状、舌脉、治法、方剂和中药之间存在连续诊疗链。",
            "传统教材、方书、表格和病历诊断单分散保存，学习者需要跨资料反复比对。",
            "知识图谱可把隐含关系组织为可检索、可展示、可解释的结构化网络。",
        ],
    )
    add_rect(slide, 6.50, 1.55, 5.90, 4.58, T.paper, T.line, radius=True)
    labels = [
        ("疾病", 7.0, 3.28, T.teal),
        ("证型", 8.55, 2.25, T.coral),
        ("症状/舌脉", 10.16, 3.28, T.gold),
        ("治法", 8.48, 4.55, T.teal_2),
        ("方剂", 10.16, 5.34, T.red),
        ("中药", 11.45, 4.48, T.teal),
    ]
    edges = [(0, 1), (1, 2), (1, 3), (3, 4), (4, 5)]
    centers = []
    for text, x, y, color in labels:
        centers.append((x + 0.52, y + 0.28))
    for a, b in edges:
        add_arrow(slide, centers[a][0], centers[a][1], centers[b][0], centers[b][1], T.line, 1.2)
    for text, x, y, color in labels:
        add_rect(slide, x, y, 1.05, 0.55, RGBColor(255, 255, 255), color, radius=True, line_width=1.4)
        add_text(slide, x + 0.07, y + 0.18, 0.91, 0.14, text, 8.9, color, True, PP_ALIGN.CENTER)
    add_text(slide, 6.92, 1.88, 4.75, 0.24, "诊疗关系主链", 14, T.ink, True, PP_ALIGN.CENTER, FONT_HEAD)
    add_caption(slide, 6.75, 6.25, 5.40, "示意：答辩稿根据论文摘要与第1章背景重绘")


def slide_challenges(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "01 难点", "课题难点集中在术语粒度、证据约束和演示稳定性", 4)
    items = [
        ("术语粒度", "症状、舌脉和中药字段常由顿号/分号连接，拆分过细会失义，过粗会影响复用。", T.teal),
        ("证候排序", "用户输入可为自然语言，需综合关键词命中、症状舌脉匹配和本地向量相似度。", T.coral),
        ("安全边界", "系统定位为学习辅助，必须避免诊断、处方剂量和疗效承诺。", T.red),
        ("本地部署", "Neo4j 依赖外部服务，核心问答与检索需在 SQLite 可用时保持稳定。", T.gold),
    ]
    for i, (title, body, color) in enumerate(items):
        x = 0.75 + (i % 2) * 6.1
        y = 1.55 + (i // 2) * 2.2
        add_rect(slide, x, y, 5.35, 1.68, T.paper, T.line, radius=True)
        add_circle(slide, x + 0.28, y + 0.28, 0.34, color)
        add_text(slide, x + 0.78, y + 0.25, 2.3, 0.24, title, 15.2, T.ink, True, PP_ALIGN.LEFT, FONT_HEAD)
        add_text(slide, x + 0.32, y + 0.82, 4.7, 0.54, body, 10.5, T.muted, False, PP_ALIGN.LEFT, line_spacing=1.08)
    add_text(slide, 1.00, 6.10, 11.25, 0.36, "应对原则：先保证数据结构可信，再在可解释范围内增强问答体验。", 14, T.teal, True, PP_ALIGN.CENTER, FONT_HEAD)


def slide_positioning(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "01 定位", "系统服务于辅助学习和知识检索，不替代临床诊断", 5)
    add_rect(slide, 0.80, 1.58, 3.45, 4.78, T.paper, T.line, radius=True)
    add_text(slide, 1.02, 1.92, 2.9, 0.24, "面向用户", 16, T.teal, True, PP_ALIGN.CENTER, FONT_HEAD)
    add_bullets(slide, 1.05, 2.55, 2.65, ["中医药学习者", "需要快速查询知识的普通使用者", "维护本地知识库的系统维护者"], 11.5, 0.65)
    add_rect(slide, 4.90, 1.58, 3.55, 4.78, T.paper, T.line, radius=True)
    add_text(slide, 5.18, 1.92, 2.95, 0.24, "系统边界", 16, T.coral, True, PP_ALIGN.CENTER, FONT_HEAD)
    add_bullets(slide, 5.20, 2.55, 2.70, ["展示候选证型和证据链", "返回知识点说明与图谱关系", "不提供处方剂量和诊断结论"], 11.5, 0.65)
    add_rect(slide, 9.02, 1.58, 3.28, 4.78, T.paper, T.line, radius=True)
    add_text(slide, 9.23, 1.92, 2.85, 0.24, "答辩主张", 16, T.teal_2, True, PP_ALIGN.CENTER, FONT_HEAD)
    add_bullets(slide, 9.30, 2.55, 2.45, ["用图谱承载证据", "用规则保障可解释", "用本地部署降低演示风险"], 11.5, 0.65)


def slide_data_sources(prs: Presentation, stats):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "02 数据", "数据来源由医院病历诊断单和线上结构化知识共同构成", 6)
    c = stats["counts"]
    add_metric(slide, 0.78, 1.48, 2.15, 1.08, "524", "重庆市医院病历诊断单", T.teal)
    add_metric(slide, 3.20, 1.48, 2.15, 1.08, "17", "线上整理诊疗知识", T.coral)
    add_metric(slide, 5.62, 1.48, 2.15, 1.08, str(c["diagnosis_records"]), "系统诊疗样本总数", T.gold)
    add_metric(slide, 8.04, 1.48, 2.15, 1.08, str(c["entities"]), "知识实体", T.teal_2)
    add_metric(slide, 10.46, 1.48, 2.15, 1.08, str(c["triples"]), "知识三元组", T.red)
    rows = [
        ["来源", "记录数", "保留字段", "答辩使用方式"],
        ["医院病历诊断单", "524", "主诉、现病史、查体、诊断、处理、建议等", "抽取疾病、证型、症状、舌脉、治法、方剂、中药"],
        ["线上结构化诊疗知识", "17", "疾病、证型、症状、舌脉、治法、方剂、中药", "补充经典诊疗链与测试基准"],
    ]
    add_table(slide, 0.82, 3.08, 7.25, 1.72, rows, [1.55, 0.78, 2.45, 2.47], font_size=8.3)
    add_rect(slide, 8.55, 3.05, 3.95, 1.90, T.mint, T.line, radius=True)
    add_text(slide, 8.82, 3.35, 3.35, 0.24, "隐私与严谨性处理", 13.6, T.teal, True, PP_ALIGN.LEFT, FONT_HEAD)
    add_bullets(slide, 8.82, 3.86, 3.2, ["答辩稿不展示患者姓名、联系方式等身份信息。", "以结构化字段和聚合统计为主，避免暴露原始诊疗单细节。"], 9.4, 0.45)
    add_caption(slide, 0.85, 5.12, 11.6, "统计来源：项目 SQLite 数据库 knowledge_sources、diagnosis_records、entities 与 triples 表")


def slide_data_pipeline(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "02 数据", "数据清洗流程把病历文本压缩为可建图字段", 7)
    add_flow_row(
        slide,
        0.82,
        1.66,
        ["原始病历", "字段合并", "诊断抽取", "症状归并", "舌脉抽取", "方药识别"],
        [1.25, 1.25, 1.25, 1.25, 1.25, 1.25],
    )
    add_flow_row(
        slide,
        2.05,
        3.02,
        ["实体去重", "三元组生成", "SQLite入库", "Neo4j同步", "前端展示"],
        [1.35, 1.45, 1.35, 1.35, 1.35],
        [T.paper, T.mint, T.paper, T.mint, T.paper],
    )
    add_rect(slide, 0.90, 4.65, 5.35, 1.08, T.paper, T.line, radius=True)
    add_text(slide, 1.15, 4.90, 4.75, 0.24, "字段映射", 13.2, T.teal, True, PP_ALIGN.LEFT, FONT_HEAD)
    add_text(slide, 1.15, 5.26, 4.75, 0.24, "疾病 / 证型 / 症状 / 舌脉 / 治法 / 方剂 / 中药", 11.2, T.ink, True, PP_ALIGN.LEFT)
    add_rect(slide, 6.72, 4.65, 5.35, 1.08, T.paper, T.line, radius=True)
    add_text(slide, 6.98, 4.90, 4.75, 0.24, "质量控制", 13.2, T.coral, True, PP_ALIGN.LEFT, FONT_HEAD)
    add_text(slide, 6.98, 5.26, 4.75, 0.24, "去空值、去重复、保留来源行号、统一错误提示", 11.2, T.ink, True, PP_ALIGN.LEFT)
    add_caption(slide, 0.85, 6.12, 11.6, "实现依据：backend/case_excel_importer.py、backend/database.py、backend/graph_projection.py")


def slide_data_distribution(prs: Presentation, stats):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "02 数据", "样本与实体分布体现了项目的妇科月经病场景特征", 8)
    disease = [(str(k), int(v)) for k, v in stats["disease_counts"][:8]]
    entity = [(str(k), int(v)) for k, v in stats["entity_counts"]]
    add_horizontal_bars(slide, 0.82, 1.72, 5.65, disease, max(v for _, v in disease), "诊疗样本疾病分布 TOP 8")
    add_horizontal_bars(slide, 7.10, 1.72, 4.95, entity, max(v for _, v in entity), "知识实体类型分布")
    add_rect(slide, 0.92, 5.35, 11.05, 0.82, T.paper, T.line, radius=True)
    add_text(slide, 1.18, 5.58, 10.45, 0.22, "样本以月经过少、月经后期、妇科症状待查等为主；这决定了问答评测应强调可解释候选而非泛化到全部妇科疾病。", 10.5, T.ink, False, PP_ALIGN.CENTER)


def slide_tech_stack(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "03 技术", "系统采用轻量 Web 架构承载图谱检索与问答推理", 9)
    layers = [
        ("表示层", "HTML5 / CSS3 / JavaScript / Bootstrap / ECharts", T.teal),
        ("接口层", "Flask 路由、JSON 响应、参数校验、异常提示", T.coral),
        ("业务层", "知识检索、GraphRAG问答、收藏复盘、统计分析", T.gold),
        ("数据层", "SQLite 主存储、Neo4j 图谱展示、CSV/XLSX数据导入", T.teal_2),
        ("资源层", "名词解释、治法说明、中药图片资源、线上知识条目", T.red),
    ]
    for i, (name, desc, color) in enumerate(layers):
        y = 1.44 + i * 0.92
        add_rect(slide, 1.18, y, 10.75, 0.62, T.paper if i % 2 else T.mint, T.line, radius=True)
        add_circle(slide, 1.47, y + 0.17, 0.26, color)
        add_text(slide, 1.90, y + 0.18, 1.25, 0.18, name, 11.5, T.ink, True, PP_ALIGN.LEFT)
        add_text(slide, 3.30, y + 0.18, 7.95, 0.18, desc, 10.5, T.muted, False, PP_ALIGN.LEFT)
    add_caption(slide, 1.2, 6.36, 10.7, "技术选择原则：降低部署复杂度，同时保留图谱关系展示和问答证据链能力")


def slide_technical_route(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "03 技术", "技术路线以结构化证据为中心贯穿数据、图谱和问答", 10)
    add_picture_fit(slide, FIG_DIR / "fig4_3_kg_flow.png", 0.86, 1.48, 6.18, 3.70)
    add_caption(slide, 0.95, 5.28, 5.9, "论文图4.3：知识图谱构建流程图")
    add_rect(slide, 7.38, 1.62, 4.7, 3.42, T.paper, T.line, radius=True)
    add_text(slide, 7.70, 1.92, 4.0, 0.26, "答辩强调的主线", 15, T.teal, True, PP_ALIGN.LEFT, FONT_HEAD)
    add_bullets(
        slide,
        7.70,
        2.48,
        3.9,
        [
            "结构化字段先行，避免无来源的自动抽取扩展。",
            "SQLite 保证核心功能可运行，Neo4j 提供可视化增强。",
            "问答输出回到诊疗记录和三元组路径，形成证据链。",
        ],
        10.8,
        0.56,
    )
    add_text(slide, 7.70, 5.55, 4.0, 0.28, "数据 -> 图谱 -> 检索 -> 解释", 14, T.coral, True, PP_ALIGN.CENTER, FONT_HEAD)


def slide_requirements(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "03 实现", "需求分析围绕普通使用者和系统维护者两类角色展开", 11)
    add_picture_fit(slide, FIG_DIR / "fig3_2_usecase.png", 0.78, 1.44, 5.70, 3.42)
    rows = [
        ["编号", "功能需求", "实现支撑"],
        ["F1", "数据初始化", "CSV/XLSX 导入 + SQLite 建表"],
        ["F2", "知识检索", "精确/模糊检索 + 实体详情"],
        ["F3", "问答推理", "GraphRAG 召回 + 候选证型排序"],
        ["F4", "图谱可视化", "Neo4j 节点边 + ECharts 渲染"],
        ["F5", "收藏复盘", "问答会话持久化 + 收藏列表"],
    ]
    add_table(slide, 6.88, 1.52, 5.46, 3.58, rows, [0.62, 1.45, 3.39], font_size=8.2)
    add_caption(slide, 0.95, 5.03, 5.35, "论文图3.2：系统用户用例图")
    add_text(slide, 1.00, 5.70, 11.2, 0.32, "非功能需求：可靠性、易用性、可维护性、安全边界和可扩展性。", 12, T.teal, True, PP_ALIGN.CENTER, FONT_HEAD)


def slide_architecture(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "03 实现", "总体架构把前端交互、业务推理和双数据库职责拆开", 12)
    add_picture_fit(slide, FIG_DIR / "fig4_2_architecture.png", 0.76, 1.42, 7.1, 4.26)
    add_rect(slide, 8.35, 1.72, 3.85, 3.50, T.paper, T.line, radius=True)
    add_text(slide, 8.65, 2.02, 3.28, 0.22, "分层价值", 14.5, T.teal, True, PP_ALIGN.LEFT, FONT_HEAD)
    add_bullets(
        slide,
        8.65,
        2.54,
        3.0,
        [
            "前端只负责模块切换、表单提交和图谱渲染。",
            "接口层统一返回 JSON，便于调试和异常处理。",
            "SQLite 与 Neo4j 职责分离，降低演示风险。",
        ],
        10.4,
        0.55,
    )
    add_caption(slide, 0.95, 5.88, 6.8, "论文图4.2：系统总体架构图")


def slide_ontology(prs: Presentation, stats):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "03 实现", "领域本体保留“疾病-证型-证据-方药”的辨证层级", 13)
    rows = [
        ["实体类型", "含义", "当前数量"],
    ] + [[str(k), "知识图谱节点", str(v)] for k, v in stats["entity_counts"][:7]]
    add_table(slide, 0.82, 1.48, 4.7, 4.22, rows, [1.28, 2.16, 1.26], font_size=8.3)
    add_rect(slide, 6.05, 1.50, 5.75, 4.12, T.paper, T.line, radius=True)
    chain = [("疾病", T.teal), ("证型", T.coral), ("症状/舌脉", T.gold), ("治法", T.teal_2), ("方剂", T.red), ("中药", T.teal)]
    for i, (label, color) in enumerate(chain):
        x = 6.35 + i * 0.88
        y = 2.42 + (0.42 * math.sin(i))
        add_circle(slide, x, y, 0.58, color)
        add_text(slide, x - 0.02, y + 0.23, 0.62, 0.12, label, 6.8, RGBColor(255, 255, 255), True, PP_ALIGN.CENTER)
        if i < len(chain) - 1:
            add_arrow(slide, x + 0.62, y + 0.29, x + 0.82, 2.42 + (0.42 * math.sin(i + 1)) + 0.29, T.line, 1.0)
    rels = "属证型 / 有症状 / 见舌脉 / 宜治法 / 用方剂 / 含中药"
    add_text(slide, 6.42, 4.38, 4.9, 0.28, rels, 11.2, T.ink, True, PP_ALIGN.CENTER)
    add_caption(slide, 6.38, 5.78, 4.95, "本体设计对应论文第4章实体与关系模型")


def slide_database(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "03 实现", "数据库设计支撑知识追溯、问答会话和收藏复盘", 14)
    add_picture_fit(slide, FIG_DIR / "fig4_5_er.png", 0.76, 1.38, 6.75, 4.05)
    rows = [
        ["数据表", "用途"],
        ["knowledge_sources", "记录 CSV/XLSX 来源及行数"],
        ["diagnosis_records", "保存结构化诊疗样本"],
        ["entities / triples", "保存实体与三元组关系"],
        ["qa_sessions", "保存问答输入与完整回答"],
        ["favorites", "保存收藏复盘摘要"],
        ["term_explanations", "保存名词解释与知识增强文本"],
    ]
    add_table(slide, 8.00, 1.56, 4.35, 3.86, rows, [1.64, 2.71], font_size=8.0)
    add_caption(slide, 0.95, 5.60, 6.30, "论文图4.5：数据库 ER 图")


def slide_kg_build(prs: Presentation, stats):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "03 实现", "图谱构建结果形成可查询实体和关系网络", 15)
    rels = [(str(k), int(v)) for k, v in stats["relation_counts"]]
    add_horizontal_bars(slide, 0.82, 1.70, 5.7, rels, max(v for _, v in rels), "关系类型分布")
    add_rect(slide, 6.90, 1.55, 5.15, 3.75, T.paper, T.line, radius=True)
    add_text(slide, 7.18, 1.86, 4.55, 0.26, "构建策略", 14.8, T.teal, True, PP_ALIGN.LEFT, FONT_HEAD)
    add_bullets(
        slide,
        7.18,
        2.42,
        4.15,
        [
            "实体按类型去重，避免同名药物或证型重复建点。",
            "关系保留来源诊疗记录编号，便于回到原始结构化样本。",
            "Neo4j 同步失败不影响 SQLite 检索和问答主流程。",
        ],
        10.5,
        0.56,
    )
    add_text(slide, 7.18, 5.78, 4.5, 0.24, "当前三元组总数：8728", 14, T.red, True, PP_ALIGN.CENTER, FONT_HEAD)


def slide_qa_flow(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "03 实现", "GraphRAG 式问答把自然语言输入约束在本地图谱证据内", 16)
    add_picture_fit(slide, FIG_DIR / "fig4_4_qa_sequence.png", 0.72, 1.36, 6.1, 3.68)
    steps = [
        ("1 输入整理", "合并描述、症状勾选、舌脉补充和历史上下文"),
        ("2 多层召回", "实体命中、症状舌脉匹配、字符向量相似度"),
        ("3 候选排序", "生成候选证型、匹配等级和证据列表"),
        ("4 证据输出", "返回诊疗链、追问建议和安全提示"),
    ]
    for i, (title, desc) in enumerate(steps):
        y = 1.55 + i * 0.84
        add_rect(slide, 7.15, y, 4.85, 0.58, T.paper if i % 2 else T.mint, T.line, radius=True)
        add_text(slide, 7.34, y + 0.18, 1.20, 0.14, title, 8.7, T.teal, True, PP_ALIGN.LEFT)
        add_text(slide, 8.55, y + 0.18, 3.1, 0.14, desc, 8.2, T.ink, False, PP_ALIGN.LEFT)
    add_caption(slide, 0.95, 5.18, 5.55, "论文图4.4：诊疗问答模块时序图")


def slide_scoring(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "03 实现", "候选证型评分由规则命中和本地相似度共同组成", 17)
    add_rect(slide, 0.95, 1.62, 11.20, 1.00, T.paper, T.line, radius=True)
    add_text(slide, 1.25, 1.95, 10.60, 0.24, "候选得分 = 实体/关键词命中 + 症状命中 + 舌脉命中 + 字符片段向量相似度 + 图谱路径完整度", 14, T.teal, True, PP_ALIGN.CENTER, FONT_HEAD)
    blocks = [
        ("精确匹配", "疾病、证型、方剂、中药直接命中", T.teal),
        ("模糊检索", "名称和说明中包含关键词", T.coral),
        ("向量召回", "字符片段计数 + 余弦相似度", T.gold),
        ("图谱路径", "疾病-证型-治法-方剂-中药链路", T.red),
    ]
    for i, (title, body, color) in enumerate(blocks):
        x = 1.05 + i * 2.95
        add_rect(slide, x, 3.18, 2.55, 1.45, T.paper, T.line, radius=True)
        add_circle(slide, x + 0.22, 3.46, 0.28, color)
        add_text(slide, x + 0.62, 3.43, 1.55, 0.20, title, 12.2, T.ink, True, PP_ALIGN.LEFT)
        add_text(slide, x + 0.28, 3.98, 1.95, 0.34, body, 9.3, T.muted, False, PP_ALIGN.CENTER)
    add_text(slide, 1.20, 5.62, 10.6, 0.34, "这种方案不声称达到临床诊断准确率，而是保证每个候选结果都能回到本地记录和三元组证据。", 12.2, T.ink, False, PP_ALIGN.CENTER)


def slide_frontend_modules(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "03 实现", "前端功能围绕数据看板、问答、图谱和收藏复盘展开", 18)
    add_picture_fit(slide, FIG_DIR / "fig4_1_function.png", 0.76, 1.34, 6.08, 3.65)
    add_rect(slide, 7.18, 1.56, 4.8, 3.42, T.paper, T.line, radius=True)
    add_text(slide, 7.48, 1.88, 4.1, 0.24, "模块协作", 14.5, T.teal, True, PP_ALIGN.LEFT, FONT_HEAD)
    add_bullets(
        slide,
        7.48,
        2.42,
        3.75,
        [
            "数据看板展示样本、实体和三元组规模。",
            "知识检索和实体详情复用同一知识卡片接口。",
            "问答结果可进入收藏复盘，形成学习闭环。",
        ],
        10.5,
        0.56,
    )
    add_caption(slide, 0.95, 5.16, 5.7, "论文图4.1：系统功能结构图")


def slide_search_card(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "03 实现", "知识检索支持从疾病、方剂、中药等多个入口进入图谱", 19)
    add_rect(slide, 0.82, 1.42, 5.45, 4.15, T.paper, T.line, radius=True)
    add_text(slide, 1.10, 1.72, 4.85, 0.25, "知识检索交互示意", 14.5, T.teal, True, PP_ALIGN.LEFT, FONT_HEAD)
    add_rect(slide, 1.12, 2.28, 4.65, 0.48, T.mint, T.line, radius=True)
    add_text(slide, 1.32, 2.43, 3.9, 0.14, "少腹逐瘀汤", 9.6, T.ink, False, PP_ALIGN.LEFT)
    add_rect(slide, 1.12, 3.04, 4.65, 1.34, T.paper, T.line, radius=True)
    add_text(slide, 1.36, 3.30, 1.2, 0.18, "方剂", 9.2, T.red, True, PP_ALIGN.LEFT)
    add_text(slide, 1.36, 3.68, 3.95, 0.28, "温经散寒、化瘀止痛；关联痛经寒凝血瘀证", 10.2, T.ink, False, PP_ALIGN.LEFT)
    add_rect(slide, 1.12, 4.62, 4.65, 0.55, T.mint, T.line, radius=True)
    add_text(slide, 1.34, 4.80, 4.18, 0.13, "可继续查看方剂组成、关联证型与图谱路径", 8.2, T.muted, False, PP_ALIGN.LEFT)
    add_rect(slide, 6.72, 1.42, 5.55, 4.15, T.paper, T.line, radius=True)
    add_text(slide, 7.02, 1.72, 4.8, 0.25, "知识增强资源", 14.5, T.coral, True, PP_ALIGN.LEFT, FONT_HEAD)
    add_picture_fit(slide, ASSET_DIR / "herb_strip.png", 7.08, 2.20, 4.84, 1.24, border=False)
    add_bullets(slide, 7.02, 3.88, 4.55, ["中药实体可显示图片资源与来源说明。", "名词解释、治法说明作为知识卡片的补充文本。"], 10.2, 0.48)
    add_caption(slide, 6.95, 5.70, 5.1, "药材图片来自项目 static/images/herbs 本地资源")


def slide_graph_browser(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "03 实现", "图谱浏览用于展示全图与局部三跳关系", 20)
    add_rect(slide, 0.85, 1.35, 7.25, 4.65, T.paper, T.line, radius=True)
    nodes = [
        ("痛经", 2.0, 3.28, T.teal),
        ("寒凝血瘀证", 3.65, 2.28, T.coral),
        ("畏寒肢冷", 5.25, 1.90, T.gold),
        ("温经散寒", 5.55, 3.30, T.teal_2),
        ("少腹逐瘀汤", 4.05, 4.55, T.red),
        ("延胡索", 6.55, 4.62, T.teal),
        ("当归", 6.55, 3.90, T.teal),
    ]
    centers = {n: (x + 0.35, y + 0.35) for n, x, y, _ in nodes}
    edges = [("痛经", "寒凝血瘀证"), ("寒凝血瘀证", "畏寒肢冷"), ("寒凝血瘀证", "温经散寒"), ("温经散寒", "少腹逐瘀汤"), ("少腹逐瘀汤", "延胡索"), ("少腹逐瘀汤", "当归")]
    for a, b in edges:
        add_connector(slide, centers[a][0], centers[a][1], centers[b][0], centers[b][1], T.line, 1.2)
    for label, x, y, color in nodes:
        add_circle(slide, x, y, 0.70, color)
        add_text(slide, x - 0.05, y + 0.27, 0.82, 0.12, label, 6.6, RGBColor(255, 255, 255), True, PP_ALIGN.CENTER)
    add_rect(slide, 8.52, 1.55, 3.55, 3.78, T.paper, T.line, radius=True)
    add_text(slide, 8.82, 1.88, 2.9, 0.25, "实现要点", 14.5, T.teal, True, PP_ALIGN.LEFT, FONT_HEAD)
    add_bullets(slide, 8.82, 2.46, 2.75, ["ECharts 力导向布局", "节点按实体类型着色", "点击节点复用实体详情接口", "Neo4j 不可用时返回清晰错误"], 10.0, 0.50)
    add_caption(slide, 0.95, 6.18, 6.95, "示意：按痛经相关链路重绘的局部图谱")


def slide_case_qa(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "04 实验", "典型问答案例：痛经寒凝血瘀证可返回可解释证据链", 23)
    add_rect(slide, 0.82, 1.36, 5.35, 4.82, T.paper, T.line, radius=True)
    add_text(slide, 1.12, 1.70, 4.75, 0.24, "输入描述", 14.2, T.teal, True, PP_ALIGN.LEFT, FONT_HEAD)
    q = "经期小腹冷痛，得热痛减，经血色黯有块，畏寒肢冷，舌黯，脉沉紧"
    add_text(slide, 1.12, 2.20, 4.50, 0.58, q, 12.4, T.ink, False, PP_ALIGN.LEFT, line_spacing=1.1)
    add_text(slide, 1.12, 3.10, 4.60, 0.22, "系统返回", 13.2, T.coral, True, PP_ALIGN.LEFT, FONT_HEAD)
    add_bullets(slide, 1.12, 3.58, 4.40, ["候选：痛经 - 寒凝血瘀证", "匹配度：中（60%）", "治法：温经散寒，化瘀止痛", "方剂：少腹逐瘀汤"], 10.4, 0.45)
    add_rect(slide, 6.65, 1.36, 5.70, 4.82, T.paper, T.line, radius=True)
    add_text(slide, 6.95, 1.70, 5.1, 0.24, "证据链", 14.2, T.teal, True, PP_ALIGN.LEFT, FONT_HEAD)
    add_flow_row(slide, 6.98, 2.28, ["痛经", "寒凝血瘀证", "少腹逐瘀汤"], [1.05, 1.45, 1.45], [T.mint, T.paper, T.mint])
    add_text(slide, 6.95, 3.20, 4.9, 0.28, "命中证据：畏寒肢冷 / 舌黯 / 脉沉紧", 11.5, T.ink, True, PP_ALIGN.LEFT)
    add_text(slide, 6.95, 3.76, 4.95, 0.56, "输出包含候选证型、匹配依据、图谱诊疗链、追问建议和非诊断声明。", 10.6, T.muted, False, PP_ALIGN.LEFT, line_spacing=1.08)
    add_rect(slide, 6.95, 4.80, 4.85, 0.50, T.mint, T.line, radius=True)
    add_text(slide, 7.14, 4.98, 4.45, 0.12, "不提供剂量和处方执行建议", 9.0, T.red, True, PP_ALIGN.CENTER)


def slide_safety_collection(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "03 实现", "收藏复盘与安全提示让问答结果可沉淀、可边界化", 21)
    add_rect(slide, 0.85, 1.42, 5.2, 4.25, T.paper, T.line, radius=True)
    add_text(slide, 1.18, 1.78, 4.55, 0.24, "收藏复盘", 14.5, T.teal, True, PP_ALIGN.LEFT, FONT_HEAD)
    add_bullets(slide, 1.18, 2.35, 4.1, ["问答会话写入 qa_sessions。", "收藏摘要写入 favorites。", "列表按时间倒序展示，可删除记录。"], 10.8, 0.55)
    add_rect(slide, 7.05, 1.42, 5.2, 4.25, T.paper, T.line, radius=True)
    add_text(slide, 7.38, 1.78, 4.55, 0.24, "安全信号", 14.5, T.red, True, PP_ALIGN.LEFT, FONT_HEAD)
    rows = [
        ["风险类别", "系统提示策略"],
        ["妊娠期出血", "建议尽快线下妇产科就诊"],
        ["大量异常出血", "提示急诊或线下评估"],
        ["剧烈腹痛", "不依赖问答系统判断"],
        ["感染表现", "建议线下妇科检查"],
    ]
    add_table(slide, 7.42, 2.38, 4.45, 2.22, rows, [1.32, 3.13], font_size=7.6, header_fill=T.red)
    add_text(slide, 1.05, 6.10, 11.25, 0.26, "学术边界：本系统验证的是知识组织与交互流程，不验证临床诊断准确率。", 11.8, T.teal, True, PP_ALIGN.CENTER, FONT_HEAD)


def slide_code_mapping(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "03 实现", "核心代码模块与论文功能描述保持对应", 26)
    rows = [
        ["模块", "主要职责", "对应文件"],
        ["服务入口", "首页、接口路由、统一返回结构", "app.py"],
        ["数据访问", "建表、导入、检索、收藏、统计", "backend/database.py"],
        ["病历导入", "从诊断单提取结构化字段", "backend/case_excel_importer.py"],
        ["图谱投影", "实体归一化、边去重、图谱数据生成", "backend/graph_projection.py"],
        ["问答推理", "多层召回、候选排序、追问与安全提示", "backend/qa_agent.py"],
        ["前端交互", "模块切换、检索、问答、收藏渲染", "static/js/main.js"],
    ]
    add_table(slide, 0.80, 1.44, 11.78, 4.55, rows, [1.45, 4.42, 5.91], font_size=8.4)
    add_text(slide, 1.05, 6.28, 11.1, 0.26, "该对应关系用于答辩问到“论文内容是否落到代码”时快速说明。", 11.4, T.muted, False, PP_ALIGN.CENTER)


def slide_test_strategy(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "04 实验", "测试重点覆盖数据一致性和核心业务流程可用性", 22)
    rows = [
        ["测试项", "环境或工具"],
        ["操作系统", "Windows 本地开发环境"],
        ["后端语言", "Python"],
        ["Web框架", "Flask"],
        ["本地数据库", "SQLite"],
        ["图数据库", "Neo4j 本地服务"],
        ["浏览器", "Chrome / Edge"],
    ]
    add_table(slide, 0.82, 1.44, 4.35, 3.45, rows, [1.65, 2.70], font_size=8.6)
    add_rect(slide, 5.82, 1.44, 6.18, 3.45, T.paper, T.line, radius=True)
    add_text(slide, 6.15, 1.78, 5.50, 0.24, "测试策略", 14.5, T.teal, True, PP_ALIGN.LEFT, FONT_HEAD)
    add_bullets(slide, 6.15, 2.34, 5.1, ["不编造并发吞吐、响应时间百分位或临床准确率。", "以接口可用、返回结构、知识点命中、记录持久化作为判断依据。", "Neo4j 不可用时检查是否返回可读错误，不影响核心流程。"], 10.8, 0.56)
    add_caption(slide, 0.95, 5.18, 10.95, "依据论文第6章系统测试内容整理")


def slide_test_results(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "04 实验", "功能测试结果显示系统已满足毕业设计演示要求", 24)
    groups = [
        ("数据与检索", "T1-T5", "5/5 通过", T.teal),
        ("诊疗问答", "T6-T9", "4/4 通过", T.coral),
        ("图谱与收藏", "T10-T14", "5/5 通过", T.gold),
    ]
    for i, (name, tests, result, color) in enumerate(groups):
        x = 0.95 + i * 4.05
        add_rect(slide, x, 1.56, 3.35, 1.35, T.paper, T.line, radius=True)
        add_text(slide, x + 0.20, 1.86, 2.85, 0.24, name, 14.2, color, True, PP_ALIGN.CENTER, FONT_HEAD)
        add_text(slide, x + 0.20, 2.32, 1.25, 0.18, tests, 9.0, T.muted, False, PP_ALIGN.CENTER)
        add_text(slide, x + 1.42, 2.30, 1.55, 0.20, result, 10.2, T.ink, True, PP_ALIGN.CENTER)
    rows = [
        ["类别", "代表测试", "结果说明"],
        ["数据库统计", "返回样本、实体、三元组数量", "通过"],
        ["知识检索", "痛经、少腹逐瘀汤等关键词", "通过"],
        ["问答推理", "痛经寒凝血瘀证典型输入", "通过"],
        ["安全提示", "妊娠期出血相关描述", "通过"],
        ["收藏复盘", "新增、列表、删除收藏记录", "通过"],
    ]
    add_table(slide, 1.05, 3.45, 11.05, 2.25, rows, [2.0, 5.0, 4.05], font_size=8.2)
    add_text(slide, 1.05, 6.12, 11.05, 0.24, "结论：系统可完成本科毕业设计范围内的知识组织、检索、问答和演示闭环。", 11.6, T.teal, True, PP_ALIGN.CENTER)


def slide_analysis(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "04 分析", "实验结果说明系统价值主要体现在结构化与可解释性", 25)
    items = [
        ("数据层", "能从本地结构化数据生成诊疗记录、实体和三元组，并通过统计接口校验数量。"),
        ("检索层", "疾病、方剂、中药等关键词可返回实体详情和来源信息。"),
        ("问答层", "本地 GraphRAG 规则可召回候选证型，并展示症状、舌脉、治法和方药链。"),
        ("图谱层", "Neo4j 可用时支持全图和局部子图；不可用时不阻断核心功能。"),
    ]
    for i, (title, body) in enumerate(items):
        x = 0.95 + (i % 2) * 5.9
        y = 1.52 + (i // 2) * 2.05
        add_rect(slide, x, y, 5.0, 1.40, T.paper, T.line, radius=True)
        add_text(slide, x + 0.30, y + 0.28, 1.05, 0.22, title, 12.8, [T.teal, T.coral, T.gold, T.red][i], True, PP_ALIGN.LEFT, FONT_HEAD)
        add_text(slide, x + 1.38, y + 0.27, 3.20, 0.48, body, 9.8, T.ink, False, PP_ALIGN.LEFT, line_spacing=1.08)
    add_text(slide, 1.05, 6.12, 11.0, 0.34, "评价口径保持克制：证明工程闭环和可解释流程，不把系统描述为临床诊断工具。", 12, T.red, True, PP_ALIGN.CENTER, FONT_HEAD)


def slide_innovations(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "05 总结", "项目成果体现为轻量知识图谱、可解释问答和本地化部署", 26)
    items = [
        ("轻量图谱闭环", "从病历/线上知识到实体、三元组、检索、可视化形成完整链路。", T.teal),
        ("可解释问答", "候选证型给出症状、舌脉、治法、方剂和中药证据链。", T.coral),
        ("工程可运行", "SQLite 承担核心数据，Neo4j 作为增强层，降低现场演示风险。", T.gold),
        ("安全边界", "系统内置非诊断声明与风险信号提示，符合学习辅助定位。", T.red),
    ]
    for i, (title, body, color) in enumerate(items):
        x = 0.86 + (i % 2) * 6.15
        y = 1.55 + (i // 2) * 2.12
        add_rect(slide, x, y, 5.32, 1.48, T.paper, T.line, radius=True)
        add_circle(slide, x + 0.28, y + 0.30, 0.34, color)
        add_text(slide, x + 0.78, y + 0.28, 2.2, 0.22, title, 13.5, T.ink, True, PP_ALIGN.LEFT, FONT_HEAD)
        add_text(slide, x + 0.32, y + 0.85, 4.58, 0.36, body, 10.0, T.muted, False, PP_ALIGN.LEFT)


def slide_limitations(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "05 总结", "局限性与后续改进方向", 27)
    rows = [
        ["当前局限", "改进方向"],
        ["样本仍集中在部分妇科疾病场景", "扩充更多疾病、证型、方剂和随访记录"],
        ["规则与字符相似度难以完整理解医学语义", "引入更规范的同义词表、术语映射和评测集"],
        ["Neo4j 依赖本地服务启动", "增加自动检查、降级展示和部署脚本"],
        ["尚未实现账号体系和权限隔离", "补充用户登录、个人收藏和数据权限管理"],
        ["没有临床准确性验证", "在合规前提下与专家标注结果做离线评估"],
    ]
    add_table(slide, 0.86, 1.55, 11.70, 3.95, rows, [5.40, 6.30], font_size=8.8, header_fill=T.coral)
    add_text(slide, 1.20, 6.05, 10.9, 0.32, "后续工作应优先补数据质量和评测体系，再考虑更复杂模型。", 12.4, T.teal, True, PP_ALIGN.CENTER, FONT_HEAD)


def slide_summary(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "05 总结", "论文总结：完成从真实数据到知识图谱问答系统的本科设计闭环", 28)
    add_rect(slide, 0.92, 1.55, 11.45, 3.45, T.paper, T.line, radius=True)
    add_flow_row(slide, 1.38, 2.34, ["数据收集", "标准化处理", "图谱构建", "系统实现", "功能测试"], [1.40, 1.55, 1.40, 1.40, 1.40])
    add_bullets(
        slide,
        1.35,
        3.62,
        9.95,
        [
            "以医院病历诊断单和线上诊疗知识构建中医妇科小规模领域知识库。",
            "围绕疾病、证型、症状、舌脉、治法、方剂和中药建立可追溯关系链。",
            "实现浏览器端数据看板、知识检索、诊疗问答、图谱浏览和收藏复盘功能。",
        ],
        11.4,
        0.48,
    )
    add_text(slide, 1.20, 5.72, 10.95, 0.40, "答辩结论：本项目达到本科毕业设计对系统分析、设计、实现与测试的完整性要求。", 14, T.red, True, PP_ALIGN.CENTER, FONT_HEAD)


def slide_references(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "参考支撑", "代表性文献支撑知识图谱构建与 GraphRAG 问答方案", 29)
    refs = [
        "[5] 蒲思岚, 马捷. 中医妇科古籍多维度本体构建及语义关系扩展研究.",
        "[7] 周涛, 常凯. 基于Neo4j的中医妇科知识图谱构建研究.",
        "[11] 陈喆等. 中医药“辨证论治”智能知识语义网络图谱的构建和应用.",
        "[20] 戴建光等. RAG驱动的自然资源与规划智能问答系统的构建.",
        "[22] Gao F, Xu S, Hao W, et al. KA-RAG: Integrating Knowledge Graphs and Agentic RAG.",
        "[23] Wu Q. Design of Intelligent Q&A System Based on Knowledge Graph Combined with LLM.",
        "[27] Kamalipour A A, Asadi S, Chimeh A M M. Modern retrieval-augmented generation architectures.",
    ]
    for i, ref in enumerate(refs):
        y = 1.55 + i * 0.62
        add_rect(slide, 0.92, y, 11.45, 0.42, T.paper if i % 2 else T.mint, T.line, radius=False)
        add_text(slide, 1.18, y + 0.13, 10.85, 0.12, ref, 8.8, T.ink, False, PP_ALIGN.LEFT)
    add_text(slide, 1.0, 6.33, 11.2, 0.26, "完整参考文献以论文正稿为准，本页保留与答辩内容最相关的代表性文献。", 10, T.muted, False, PP_ALIGN.CENTER)


def slide_thanks(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = T.bg
    add_rect(slide, 0, 0, SLIDE_W_IN, 0.16, T.teal, T.teal)
    add_text(slide, 0.80, 1.18, 3.8, 0.48, "感谢聆听", 31, T.ink, True, PP_ALIGN.LEFT, FONT_HEAD)
    add_text(slide, 0.84, 2.02, 5.85, 0.48, "恳请各位老师批评指正", 20, T.teal, True, PP_ALIGN.LEFT, FONT_HEAD)
    add_rect(slide, 0.88, 3.08, 5.95, 1.70, T.paper, T.line, radius=True)
    add_bullets(slide, 1.22, 3.45, 5.1, ["感谢指导教师谭暑秋老师的悉心指导。", "感谢学院提供的学习环境与答辩平台。", "感谢同学和家人在资料整理与调试中的支持。"], 11.2, 0.43)
    add_picture_fit(slide, ASSET_DIR / "cover_network.png", 7.20, 0.62, 5.42, 5.78, border=False)
    add_text(slide, 8.12, 6.62, 3.62, 0.22, "Q & A", 18, T.teal, True, PP_ALIGN.CENTER, FONT_HEAD)
    add_footer(slide, 30)


def build_deck():
    create_assets()
    stats = collect_stats()
    prs = Presentation()
    prs.slide_width = emu(SLIDE_W_IN)
    prs.slide_height = emu(SLIDE_H_IN)
    slide_cover(prs)                 # 01
    slide_toc(prs)                   # 02
    slide_background(prs)            # 03
    slide_challenges(prs)            # 04
    slide_positioning(prs)           # 05
    slide_data_sources(prs, stats)   # 06
    slide_data_pipeline(prs)         # 07
    slide_data_distribution(prs, stats)  # 08
    slide_tech_stack(prs)            # 09
    slide_technical_route(prs)       # 10
    slide_requirements(prs)          # 11
    slide_architecture(prs)          # 12
    slide_ontology(prs, stats)       # 13
    slide_database(prs)              # 14
    slide_kg_build(prs, stats)       # 15
    slide_qa_flow(prs)               # 16
    slide_scoring(prs)               # 17
    slide_frontend_modules(prs)      # 18
    slide_search_card(prs)           # 19
    slide_graph_browser(prs)         # 20
    slide_safety_collection(prs)     # 21
    slide_test_strategy(prs)         # 22
    slide_case_qa(prs)               # 23
    slide_test_results(prs)          # 24
    slide_analysis(prs)              # 25
    slide_innovations(prs)           # 26
    slide_limitations(prs)           # 27
    slide_summary(prs)               # 28
    slide_references(prs)            # 29
    slide_thanks(prs)                # 30
    prs.save(PPTX_PATH)
    return stats


if __name__ == "__main__":
    stats = build_deck()
    print(PPTX_PATH)
    print(f"slides=30 records={stats['counts']['diagnosis_records']} entities={stats['counts']['entities']} triples={stats['counts']['triples']}")
