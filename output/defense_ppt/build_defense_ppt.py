from __future__ import annotations

from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.util import Inches, Pt


OUT_DIR = Path(r"D:\PythonProject\bishe\output\defense_ppt")
PPTX_PATH = OUT_DIR / "中医妇科疾病诊疗知识图谱系统_本科毕业设计答辩_配图版.pptx"
ASSET_DIR = OUT_DIR / "assets"
FIG_DIR = Path(r"D:\PythonProject\bishe\output\doc\figures")

SLIDE_W = Inches(16)
SLIDE_H = Inches(9)

BLUE = RGBColor(36, 55, 126)
MID_BLUE = RGBColor(82, 111, 184)
LIGHT_BLUE = RGBColor(229, 236, 250)
PALE_BLUE = RGBColor(244, 247, 253)
INK = RGBColor(31, 38, 56)
MUTED = RGBColor(94, 105, 130)
RED = RGBColor(198, 37, 50)
WHITE = RGBColor(255, 255, 255)
GRID_BLUE = RGBColor(181, 198, 232)
LINE_GRAY = RGBColor(210, 218, 236)
GREEN = RGBColor(46, 141, 107)

FONT = "Microsoft YaHei"
TITLE_FONT = "Microsoft YaHei UI"


def emu(v: float):
    return Inches(v)


def rgb(hex_color: str) -> RGBColor:
    hex_color = hex_color.lstrip("#")
    return RGBColor(int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16))


def set_text(
    shape,
    text: str,
    size: float = 16,
    color: RGBColor = INK,
    bold: bool = False,
    align: PP_ALIGN | None = None,
    font: str = FONT,
    line_spacing: float | None = None,
):
    tf = shape.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE
    p = tf.paragraphs[0]
    if align is not None:
        p.alignment = align
    if line_spacing is not None:
        p.line_spacing = line_spacing
    run = p.add_run()
    run.text = text
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return shape


def add_text(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    size: float = 16,
    color: RGBColor = INK,
    bold: bool = False,
    align: PP_ALIGN | None = None,
    font: str = FONT,
    valign: MSO_ANCHOR | None = None,
    line_spacing: float | None = None,
):
    shape = slide.shapes.add_textbox(emu(x), emu(y), emu(w), emu(h))
    if valign is not None:
        shape.text_frame.vertical_anchor = valign
    return set_text(shape, text, size, color, bold, align, font, line_spacing)


def add_box(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    fill: RGBColor = WHITE,
    line: RGBColor = LINE_GRAY,
    radius: bool = False,
    width: float = 1.0,
):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(shape_type, emu(x), emu(y), emu(w), emu(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    shp.line.color.rgb = line
    shp.line.width = Pt(width)
    return shp


def add_concentric(slide, cx: float, cy: float, max_d: float, count: int = 8):
    for i in range(count):
        d = max_d - i * max_d / (count * 1.35)
        if d <= 0:
            continue
        shp = slide.shapes.add_shape(MSO_SHAPE.OVAL, emu(cx - d / 2), emu(cy - d / 2), emu(d), emu(d))
        shp.fill.background()
        shp.line.color.rgb = GRID_BLUE
        shp.line.width = Pt(0.65)


def add_footer(slide, slide_no: int, school: str = "重庆理工大学"):
    add_text(slide, 7.05, 8.36, 1.9, 0.22, school, 7.2, MID_BLUE, False, PP_ALIGN.CENTER)
    add_text(slide, 7.72, 8.60, 0.58, 0.16, str(slide_no), 6.5, INK, False, PP_ALIGN.CENTER)
    badge = slide.shapes.add_shape(MSO_SHAPE.OVAL, emu(14.65), emu(7.76), emu(0.55), emu(0.55))
    badge.fill.solid()
    badge.fill.fore_color.rgb = WHITE
    badge.line.color.rgb = MID_BLUE
    badge.line.width = Pt(1.4)
    add_text(slide, 14.76, 7.88, 0.34, 0.16, "校", 8.5, MID_BLUE, True, PP_ALIGN.CENTER)


def add_decor(slide, variant: int = 0):
    if variant % 3 == 0:
        add_concentric(slide, 1.55, 7.55, 2.6, 9)
        add_concentric(slide, 14.1, 1.0, 2.2, 8)
    elif variant % 3 == 1:
        add_concentric(slide, 1.15, 1.0, 2.2, 8)
        add_concentric(slide, 14.7, 7.3, 2.7, 9)
    else:
        add_concentric(slide, 1.2, 0.78, 2.0, 7)
        add_concentric(slide, 14.6, 7.45, 2.3, 8)


def add_section_pill(slide, section: str):
    pill = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, emu(1.0), emu(0.55), emu(1.05), emu(0.25))
    pill.fill.solid()
    pill.fill.fore_color.rgb = MID_BLUE
    pill.line.color.rgb = MID_BLUE
    set_text(pill, section, 7.5, WHITE, False, PP_ALIGN.CENTER)


def add_title(slide, title: str, section: str, slide_no: int, variant: int = 0):
    add_decor(slide, variant)
    add_section_pill(slide, section)
    add_text(slide, 1.0, 0.86, 9.8, 0.45, title, 20.5, BLUE, True, PP_ALIGN.LEFT, TITLE_FONT)
    line = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, emu(1.0), emu(1.40), emu(14.45), emu(1.40))
    line.line.color.rgb = LIGHT_BLUE
    line.line.width = Pt(1.3)
    add_footer(slide, slide_no)


def add_bullets(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    bullets: list[str],
    size: float = 15,
    color: RGBColor = INK,
    bullet_color: RGBColor = BLUE,
):
    box = slide.shapes.add_textbox(emu(x), emu(y), emu(w), emu(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE
    for i, item in enumerate(bullets):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.level = 0
        p.space_after = Pt(7)
        p.line_spacing = 1.1
        r1 = p.add_run()
        r1.text = "● "
        r1.font.name = FONT
        r1.font.size = Pt(size)
        r1.font.color.rgb = bullet_color
        r2 = p.add_run()
        r2.text = item
        r2.font.name = FONT
        r2.font.size = Pt(size)
        r2.font.color.rgb = color
    return box


def add_metric(slide, x: float, y: float, w: float, h: float, number: str, label: str, color: RGBColor = BLUE):
    shp = add_box(slide, x, y, w, h, fill=PALE_BLUE, line=LIGHT_BLUE, radius=True)
    add_text(slide, x + 0.12, y + 0.12, w - 0.24, h * 0.42, number, 23, color, True, PP_ALIGN.CENTER)
    add_text(slide, x + 0.12, y + h * 0.55, w - 0.24, h * 0.32, label, 9.8, MUTED, False, PP_ALIGN.CENTER)
    return shp


def add_info_pill(slide, x: float, y: float, w: float, label: str, value: str):
    shp = add_box(slide, x, y, w, 0.54, fill=PALE_BLUE, line=LIGHT_BLUE, radius=True)
    add_text(slide, x + 0.14, y + 0.12, 0.72, 0.22, label, 8.8, MUTED, False, PP_ALIGN.LEFT)
    add_text(slide, x + 0.88, y + 0.105, w - 1.02, 0.25, value, 12.2, BLUE, True, PP_ALIGN.LEFT)
    return shp


def add_placeholder(slide, x: float, y: float, w: float, h: float, label: str):
    box = add_box(slide, x, y, w, h, fill=RGBColor(248, 250, 255), line=MID_BLUE, radius=True, width=1.25)
    box.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    add_text(slide, x + 0.25, y + h / 2 - 0.18, w - 0.5, 0.36, label, 15, MID_BLUE, True, PP_ALIGN.CENTER)
    add_text(slide, x + 0.25, y + h / 2 + 0.25, w - 0.5, 0.26, "保持论文原图或系统截图比例，插入后请覆盖本框", 9.5, MUTED, False, PP_ALIGN.CENTER)
    icon = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, emu(x + 0.32), emu(y + 0.28), emu(0.34), emu(0.26))
    icon.fill.background()
    icon.line.color.rgb = MID_BLUE
    icon.line.width = Pt(1)
    return box


def add_image_card(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    image_path: str | Path,
    caption: str | None = None,
    padding: float = 0.12,
):
    image_path = Path(image_path)
    card = add_box(slide, x, y, w, h, fill=WHITE, line=LIGHT_BLUE, radius=True, width=1.1)
    card.shadow.inherit = False
    with Image.open(image_path) as im:
        iw, ih = im.size
    cap_h = 0.34 if caption else 0.0
    max_w = w - 2 * padding
    max_h = h - 2 * padding - cap_h
    scale = min(max_w / (iw / 100), max_h / (ih / 100))
    pic_w = iw / 100 * scale
    pic_h = ih / 100 * scale
    px = x + (w - pic_w) / 2
    py = y + padding + (max_h - pic_h) / 2
    slide.shapes.add_picture(str(image_path), emu(px), emu(py), width=emu(pic_w), height=emu(pic_h))
    if caption:
        add_text(slide, x + 0.18, y + h - 0.30, w - 0.36, 0.18, caption, 7.8, MUTED, False, PP_ALIGN.CENTER)
    return card


def add_stacked_image_cards(slide, x: float, y: float, w: float, h: float, paths: list[Path], captions: list[str]):
    gap = 0.18
    each_h = (h - gap * (len(paths) - 1)) / len(paths)
    for i, path in enumerate(paths):
        add_image_card(slide, x, y + i * (each_h + gap), w, each_h, path, captions[i], padding=0.08)


def add_flow(slide, x: float, y: float, labels: list[str], colors: list[RGBColor] | None = None, w: float = 2.1):
    colors = colors or [PALE_BLUE] * len(labels)
    for i, label in enumerate(labels):
        bx = x + i * (w + 0.42)
        shp = add_box(slide, bx, y, w, 0.75, fill=colors[i], line=LIGHT_BLUE, radius=True)
        add_text(slide, bx + 0.12, y + 0.20, w - 0.24, 0.32, label, 12.5, BLUE, True, PP_ALIGN.CENTER)
        if i < len(labels) - 1:
            conn = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, emu(bx + w + 0.05), emu(y + 0.37), emu(bx + w + 0.35), emu(y + 0.37))
            conn.line.color.rgb = MID_BLUE
            conn.line.width = Pt(1.2)
            tri = slide.shapes.add_shape(MSO_SHAPE.RIGHT_TRIANGLE, emu(bx + w + 0.30), emu(y + 0.30), emu(0.13), emu(0.14))
            tri.fill.solid()
            tri.fill.fore_color.rgb = MID_BLUE
            tri.line.color.rgb = MID_BLUE


def add_bar_chart(slide, x: float, y: float, w: float, h: float, data: list[tuple[str, int]], max_value: int):
    axis = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, emu(x), emu(y + h), emu(x + w), emu(y + h))
    axis.line.color.rgb = LINE_GRAY
    axis.line.width = Pt(1)
    gap = 0.18
    bar_w = (w - gap * (len(data) + 1)) / len(data)
    for i, (label, value) in enumerate(data):
        bx = x + gap + i * (bar_w + gap)
        bh = h * value / max_value
        bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, emu(bx), emu(y + h - bh), emu(bar_w), emu(bh))
        bar.fill.solid()
        bar.fill.fore_color.rgb = [MID_BLUE, BLUE, rgb("#6C8BD8"), rgb("#8AA5E6"), rgb("#3E67BD"), rgb("#6BA6A6"), rgb("#87B5D8")][i % 7]
        bar.line.color.rgb = WHITE
        add_text(slide, bx - 0.03, y + h - bh - 0.30, bar_w + 0.06, 0.22, str(value), 9, BLUE, True, PP_ALIGN.CENTER)
        add_text(slide, bx - 0.12, y + h + 0.10, bar_w + 0.24, 0.28, label, 8.5, MUTED, False, PP_ALIGN.CENTER)


def slide_cover(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_decor(slide, 0)
    add_text(slide, 1.42, 0.72, 1.6, 0.18, "Graduation thesis", 6.8, MID_BLUE, False, PP_ALIGN.LEFT)
    add_text(slide, 0, 2.15, 16, 0.35, "毕业答辩", 18, BLUE, True, PP_ALIGN.CENTER)
    add_text(slide, 2.25, 2.78, 11.5, 0.84, "中医妇科疾病诊疗知识图谱系统的设计与实现", 26, INK, True, PP_ALIGN.CENTER, TITLE_FONT)
    add_text(slide, 4.28, 4.12, 7.45, 0.34, "计算机科学与技术 · 本科毕业设计", 13, MUTED, False, PP_ALIGN.CENTER)
    add_info_pill(slide, 4.02, 4.85, 2.1, "学生", "李侭中")
    add_info_pill(slide, 6.42, 4.85, 2.72, "学号", "12207980704")
    add_info_pill(slide, 9.44, 4.85, 2.25, "导师", "谭暑秋")
    add_text(slide, 5.35, 6.02, 5.3, 0.34, "重庆理工大学  计算机科学与工程学院", 11.2, BLUE, False, PP_ALIGN.CENTER)
    add_text(slide, 6.82, 6.41, 2.35, 0.28, "2025年6月", 11, MUTED, False, PP_ALIGN.CENTER)
    add_footer(slide, 1)


def slide_toc(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_decor(slide, 1)
    add_text(slide, 1.15, 1.13, 1.7, 0.62, "目录", 30, BLUE, True, PP_ALIGN.LEFT, TITLE_FONT)
    add_text(slide, 3.0, 1.28, 8.0, 0.25, "答辩内容围绕问题、方案、实现、测试和总结展开", 12, MUTED, False, PP_ALIGN.LEFT)
    items = [
        ("01", "研究背景与意义", "知识分散问题与系统定位"),
        ("02", "研究现状与技术路线", "图谱、RAG与工程实现路线"),
        ("03", "系统设计与核心实现", "本体、架构、问答与功能模块"),
        ("04", "实验设计与结果分析", "测试用例、结果和局限"),
        ("05", "总结、展望与参考文献", "创新点、后续工作和支撑文献"),
    ]
    for i, (num, title, sub) in enumerate(items):
        row = i // 2
        col = i % 2
        x = 3.75 + col * 4.95
        y = 2.05 + row * 1.55
        if i == 4:
            x = 6.22
            y = 5.15
        add_text(slide, x - 0.78, y - 0.08, 0.52, 0.52, num, 16, BLUE, False, PP_ALIGN.CENTER)
        circ = slide.shapes.add_shape(MSO_SHAPE.OVAL, emu(x - 0.85), emu(y - 0.15), emu(0.68), emu(0.68))
        circ.fill.background()
        circ.line.color.rgb = MID_BLUE
        circ.line.width = Pt(1.2)
        add_text(slide, x, y, 3.0, 0.28, title, 16, INK, True, PP_ALIGN.LEFT)
        add_text(slide, x, y + 0.34, 3.3, 0.20, sub, 7.4, MUTED, False, PP_ALIGN.LEFT)
    add_footer(slide, 2)


def make_content_slides(prs: Presentation):
    slides = [
        {
            "section": "第一部分",
            "title": "中医妇科诊疗知识需要从文本条目转为可追溯关系链",
            "bullets": [
                "疾病、证型、症状、舌脉、治法、方剂和中药之间存在连续诊疗链。",
                "传统教材、方书和表格材料分散，学习者需要在多个知识源之间反复比对。",
                "知识图谱能把隐含关系转化为可检索、可展示、可解释的结构化网络。",
            ],
            "visual": ("placeholder", "请插入中医妇科诊疗链示意图"),
        },
        {
            "section": "第一部分",
            "title": "本课题把系统边界限定为知识学习和辅助辨证相似度分析",
            "bullets": [
                "系统不替代临床诊断，而是面向中医药学习者提供知识查询和关系理解。",
                "问答结果围绕本地诊疗记录组织证据链，降低凭空生成专业结论的风险。",
                "安全提示和非诊断声明作为输出边界，避免超出毕业设计系统能力范围。",
            ],
            "metrics": [("学习辅助", "系统定位"), ("可解释", "回答要求"), ("本地运行", "部署方式")],
        },
        {
            "section": "第一部分",
            "title": "国内外研究表明知识图谱与检索增强能提高专业问答可信度",
            "bullets": [
                "国外知识图谱研究强调实体边界、关系语义和结果可追溯性。",
                "国内中医药信息化研究已在本体设计、Neo4j图谱和智能辨证方向形成基础。",
                "GraphRAG思路把回答约束在实体、关系和路径范围内，更适合专业学习场景。",
            ],
            "visual": ("columns", ["知识组织", "图谱检索", "证据生成"]),
        },
        {
            "section": "第二部分",
            "title": "本文围绕“数据、图谱、问答、展示”完成一套本地系统",
            "bullets": [
                "资料层面：以结构化诊疗表为原始数据，抽取核心实体并生成关系。",
                "模型层面：设计疾病到中药的领域本体和关系类型。",
                "功能层面：提供数据看板、知识检索、诊疗问答、图谱浏览和总结收藏。",
            ],
            "flow": ["结构化数据", "实体关系", "图谱存储", "问答推理", "前端展示"],
        },
        {
            "section": "第二部分",
            "title": "技术路线以标准化数据为起点并把证据链贯穿到问答输出",
            "bullets": [
                "先清洗字段和拆分术语，再合并同名同类实体，减少重复节点。",
                "SQLite保存标准化知识库，Neo4j承载图谱浏览和局部路径查询。",
                "问答模块结合关键词命中、症状舌脉匹配和字符向量相似度排序候选证型。",
            ],
            "visual": ("placeholder", "请插入技术路线图"),
        },
        {
            "section": "第三部分",
            "title": "系统功能围绕学习查询、图谱理解和问答复盘形成闭环",
            "bullets": [
                "普通使用者完成关键词检索、症状辨证、查看图谱和收藏总结。",
                "系统维护者负责结构化数据、数据库重建、Neo4j同步和资源维护。",
                "五个前台模块共用后端实体详情和标准化知识数据。",
            ],
            "visual": ("placeholder", "请插入图4.1 系统功能结构图"),
        },
        {
            "section": "第三部分",
            "title": "分层架构让前端交互、业务推理和数据存储保持清晰边界",
            "bullets": [
                "表示层只负责页面交互和图谱渲染，不直接操作数据库。",
                "接口层统一返回JSON结构，便于错误提示和测试校验。",
                "业务层组织检索、问答、收藏和统计，数据访问层封装SQLite与Neo4j。",
            ],
            "architecture": True,
        },
        {
            "section": "第三部分",
            "title": "领域本体把疾病到中药的辨证论治链条稳定表达出来",
            "bullets": [
                "核心实体包括疾病、证型、症状、舌脉、治法、方剂和中药。",
                "关系类型覆盖属证型、有症状、见舌脉、宜治法、用方剂和含中药。",
                "该链条既服务图谱可视化，也服务问答证据路径展示。",
            ],
            "chain": True,
        },
        {
            "section": "第三部分",
            "title": "知识图谱构建流程把结构化表转换为可查询的实体和三元组",
            "bullets": [
                "导入阶段保留原始诊疗记录，便于追溯到数据来源。",
                "实体阶段按类型去重并补充说明、图片和来源等扩展属性。",
                "关系阶段按预定义谓词生成三元组，再同步到Neo4j用于浏览。",
            ],
            "flow": ["读取CSV", "清洗拆分", "实体去重", "生成三元组", "同步图谱"],
        },
        {
            "section": "第三部分",
            "title": "GraphRAG式问答通过多层召回和候选排序输出可解释结果",
            "bullets": [
                "用户描述、症状勾选和舌脉输入先合并为可检索线索。",
                "系统同时计算实体命中、症状命中、舌脉命中和字符向量相似度。",
                "最终结果包含候选证型、匹配依据、图谱路径、治法方药和安全提示。",
            ],
            "qa": True,
        },
        {
            "section": "第三部分",
            "title": "SQLite为主、Neo4j为辅的设计降低了本地部署和演示风险",
            "bullets": [
                "SQLite承担诊疗记录、实体、三元组、问答会话和收藏记录持久化。",
                "Neo4j用于图谱关系展示；未启动时不影响统计、检索和问答核心功能。",
                "接口层统一处理空输入、未命中、图数据库不可用和大模型失败等异常。",
            ],
            "visual": ("placeholder", "请插入数据库ER图或存储结构图"),
        },
        {
            "section": "第三部分",
            "title": "知识检索功能用精确与模糊匹配支撑多入口查询",
            "bullets": [
                "用户可按全库、疾病、证型、舌脉、治法、方剂和中药筛选检索范围。",
                "检索结果返回实体名称、类型、说明、图片路径和来源信息。",
                "同一实体详情被检索结果和图谱节点复用，保证展示口径一致。",
            ],
            "visual": ("placeholder", "请插入知识检索页面截图"),
        },
        {
            "section": "第三部分",
            "title": "诊疗问答功能能在本地规则下生成候选证型和证据链",
            "bullets": [
                "继续问诊模式优先生成追问，帮助补充关键症状和舌脉信息。",
                "最终推理模式输出候选证型、匹配百分比、图谱链路和非诊断声明。",
                "问答结果可关联会话编号，供后续收藏复盘模块使用。",
            ],
            "visual": ("placeholder", "请插入诊疗问答页面截图"),
        },
        {
            "section": "第三部分",
            "title": "图谱浏览和总结收藏让查询结果可以继续展开和沉淀",
            "bullets": [
                "图谱模块支持全图浏览、按实体过滤和三跳以内局部路径展开。",
                "节点点击后进入同一个实体详情接口，展示说明、来源和药物图片信息。",
                "收藏模块保存推理摘要、方药链路和追问建议，便于复盘学习。",
            ],
            "visual": ("placeholder", "请插入图谱浏览与总结收藏页面截图"),
        },
        {
            "section": "第三部分",
            "title": "实现难点通过术语标准化、组合评分和安全边界共同缓解",
            "bullets": [
                "术语拆分需避免把完整症状切成无意义短词，也要避免实体过度合并。",
                "候选排序结合直接命中、症状舌脉匹配和字符相似度，保证可调试。",
                "问答输出屏蔽“确诊、处方、疗效保证”等超出系统定位的表达。",
            ],
            "visual": ("columns", ["术语粒度", "候选排序", "安全边界"]),
        },
        {
            "section": "第四部分",
            "title": "测试设计重点覆盖数据一致性和核心业务流程是否可用",
            "bullets": [
                "测试范围包括数据库初始化、知识检索、问答推理、图谱浏览和收藏复盘。",
                "判断依据是接口结构、知识点命中、记录保存和错误提示是否符合预期。",
                "论文不编造临床准确率或高并发指标，只验证毕业设计场景下的功能稳定性。",
            ],
            "visual": ("placeholder", "请插入测试用例汇总表"),
        },
        {
            "section": "第四部分",
            "title": "论文定稿统计显示系统已形成可演示的领域知识网络",
            "bullets": [
                "系统由结构化诊疗样本构建实体与关系，并补充名词解释。",
                "实体类型分布覆盖中医妇科诊疗链的关键节点。",
                "统计接口可返回可核验数量，为测试章节提供数据依据。",
            ],
            "chart": True,
        },
        {
            "section": "第四部分",
            "title": "典型痛经输入能够召回寒凝血瘀证及少腹逐瘀汤链路",
            "bullets": [
                "测试输入包含小腹冷痛、得热痛减、色黯有块、畏寒肢冷、舌黯脉沉紧。",
                "系统返回痛经-寒凝血瘀证，并展示症状、舌脉、治法、方剂和中药链路。",
                "该结果说明本地图谱规则能够在典型样例中给出可解释候选。",
            ],
            "visual": ("placeholder", "请插入典型问答结果截图或证据链图"),
        },
        {
            "section": "第四部分",
            "title": "异常路径测试推动系统统一错误提示并强化非诊断边界",
            "bullets": [
                "Neo4j未启动时，图谱接口返回明确提示，不影响SQLite检索和问答。",
                "空输入、未命中和收藏编号不存在等路径由接口层统一处理。",
                "测试修正后，系统在演示流程中能保持稳定、可解释和有边界的行为。",
            ],
            "visual": ("columns", ["错误可读", "核心可用", "边界清楚"]),
        },
        {
            "section": "第五部分",
            "title": "本项目的价值在于把轻量图谱、可解释问答和本地部署结合起来",
            "bullets": [
                "完成了从结构化数据、领域本体、三元组存储到前端展示的完整工程闭环。",
                "问答模块不依赖大模型也能返回证据链，启用大模型时仍以图谱证据约束回答。",
                "系统边界与论文描述保持一致，适合本科毕业设计答辩展示和后续扩展。",
            ],
            "metrics": [("完整闭环", "数据到展示"), ("证据链", "问答解释"), ("可扩展", "后续维护")],
        },
        {
            "section": "第五部分",
            "title": "后续工作应继续扩充数据、规范术语并建立问答评测集",
            "bullets": [
                "数据层面增加更多疾病、证型、方剂和医案记录，并建立来源审核流程。",
                "知识模型层面引入更规范本体和同义术语映射，减少重复与歧义。",
                "工程层面增加用户登录、个人收藏、数据导入后台和回归测试记录。",
            ],
            "visual": ("columns", ["数据扩充", "术语标准", "问答评测"]),
        },
    ]

    image_by_slide = {
        3: ASSET_DIR / "tcm_diagnosis_chain.png",
        4: ASSET_DIR / "system_position.png",
        5: ASSET_DIR / "research_status.png",
        7: ASSET_DIR / "tech_route.png",
        8: FIG_DIR / "fig4_1_function.png",
        9: FIG_DIR / "fig4_2_architecture.png",
        10: ASSET_DIR / "ontology_graph.png",
        11: FIG_DIR / "fig4_3_kg_flow.png",
        12: FIG_DIR / "fig4_4_qa_sequence.png",
        13: FIG_DIR / "fig4_5_er.png",
        14: ASSET_DIR / "search_ui.png",
        15: ASSET_DIR / "qa_ui.png",
        17: ASSET_DIR / "challenge_solution.png",
        18: ASSET_DIR / "test_cases.png",
        20: ASSET_DIR / "qa_evidence_chain.png",
        21: ASSET_DIR / "exception_path.png",
        22: ASSET_DIR / "summary_loop.png",
        23: ASSET_DIR / "future_outlook.png",
    }
    caption_by_slide = {
        3: "诊疗关系链示意图",
        4: "系统定位与安全边界",
        5: "研究现状与本文取舍",
        7: "技术路线图",
        8: "图4.1 系统功能结构图",
        9: "图4.2 系统总体架构图",
        10: "领域本体与关系类型",
        11: "图4.3 知识图谱构建流程图",
        12: "图4.4 诊疗问答模块时序图",
        13: "图4.5 数据库ER图",
        14: "知识检索页面示意",
        15: "诊疗问答页面示意",
        17: "实现难点与解决路径",
        18: "测试用例汇总表",
        20: "典型问答证据链",
        21: "异常路径处理流程",
        22: "项目闭环与创新点",
        23: "后续优化方向",
    }
    stacked_images = {
        16: (
            [ASSET_DIR / "graph_ui.png", ASSET_DIR / "favorite_ui.png"],
            ["图谱浏览页面示意", "总结收藏页面示意"],
        )
    }

    for idx, item in enumerate(slides, start=3):
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        add_title(slide, item["title"], item["section"], idx, idx)
        add_bullets(slide, 1.15, 1.82, 5.48, 3.05, item["bullets"], 14.6)

        if "flow" in item:
            if idx in image_by_slide:
                add_image_card(slide, 6.9, 1.92, 6.7, 4.75, image_by_slide[idx], caption_by_slide[idx])
            else:
                add_flow(slide, 1.25, 5.45, item["flow"], w=2.15 if len(item["flow"]) == 5 else 2.4)
                add_text(slide, 1.25, 6.52, 12.6, 0.24, "流程中的每一步都对应项目代码中的数据导入、图谱构建、问答推理或前端展示逻辑。", 10, MUTED)
        elif item.get("architecture"):
            add_image_card(slide, 6.9, 1.88, 6.7, 4.95, image_by_slide[idx], caption_by_slide[idx])
        elif item.get("chain"):
            add_image_card(slide, 6.9, 1.88, 6.7, 4.95, image_by_slide[idx], caption_by_slide[idx])
        elif item.get("qa"):
            add_image_card(slide, 6.9, 1.88, 6.7, 4.95, image_by_slide[idx], caption_by_slide[idx])
        elif item.get("chart"):
            for j, (num, lab) in enumerate([("17", "诊疗样本"), ("239", "知识实体"), ("364", "三元组"), ("120", "名词解释")]):
                add_metric(slide, 6.95 + j * 1.65, 1.82, 1.38, 0.74, num, lab)
            data = [("疾病", 8), ("证型", 15), ("症状", 87), ("舌脉", 28), ("治法", 17), ("方剂", 17), ("中药", 67)]
            add_bar_chart(slide, 7.0, 3.05, 6.25, 2.65, data, max_value=90)
            add_text(slide, 7.1, 5.98, 6.0, 0.24, "数据来自论文定稿表4.1和系统实现章节统计。", 9.3, MUTED, False, PP_ALIGN.CENTER)
            add_box(slide, 7.18, 6.40, 5.85, 0.72, fill=PALE_BLUE, line=LIGHT_BLUE, radius=True)
            add_text(slide, 7.36, 6.58, 5.45, 0.18, "实体类型分布与系统统计结果共同说明知识库已可支撑演示", 9.5, BLUE, True, PP_ALIGN.CENTER)
        elif "metrics" in item:
            for j, (num, lab) in enumerate(item["metrics"]):
                add_metric(slide, 7.1 + j * 2.05, 2.38, 1.75, 1.0, num, lab)
            add_image_card(slide, 6.9, 3.65, 6.7, 2.95, image_by_slide[idx], caption_by_slide[idx])
        elif item.get("visual", ("", ""))[0] == "placeholder":
            if idx in stacked_images:
                paths, captions = stacked_images[idx]
                add_stacked_image_cards(slide, 6.9, 1.88, 6.7, 5.2, paths, captions)
            elif idx in image_by_slide:
                add_image_card(slide, 6.9, 1.88, 6.7, 4.95, image_by_slide[idx], caption_by_slide[idx])
            else:
                add_placeholder(slide, 7.0, 2.05, 6.35, 4.25, item["visual"][1])
        elif item.get("visual", ("", ""))[0] == "columns":
            if idx in image_by_slide:
                add_image_card(slide, 6.9, 1.88, 6.7, 4.95, image_by_slide[idx], caption_by_slide[idx])
            else:
                labels = item["visual"][1]
                for j, lab in enumerate(labels):
                    x = 7.05 + j * 2.15
                    add_box(slide, x, 2.28, 1.75, 2.85, fill=PALE_BLUE if j % 2 == 0 else WHITE, line=LIGHT_BLUE, radius=True)
                    add_text(slide, x + 0.18, 2.55, 1.39, 0.34, lab, 15, BLUE, True, PP_ALIGN.CENTER)
                    add_text(slide, x + 0.20, 3.18, 1.35, 0.82, ["明确概念边界", "约束检索范围", "展示依据来源"][j] if len(labels) == 3 else "持续优化", 10, MUTED, False, PP_ALIGN.CENTER)


def slide_thanks(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_decor(slide, 0)
    add_text(slide, 1.42, 0.72, 1.6, 0.18, "Graduation thesis", 6.8, MID_BLUE, False, PP_ALIGN.LEFT)
    add_text(slide, 0, 2.22, 16, 0.34, "感谢各位老师的指导与批评", 18, BLUE, True, PP_ALIGN.CENTER)
    add_text(slide, 1.8, 3.12, 12.4, 0.72, "本项目的完成离不开指导教师、学院老师、同学和家人的支持", 26, INK, True, PP_ALIGN.CENTER, TITLE_FONT)
    add_bullets(
        slide,
        4.65,
        4.55,
        6.7,
        1.35,
        ["感谢指导教师谭暑秋老师的悉心指导。", "感谢学校和学院提供的学习环境。", "感谢同学和家人在资料整理与调试过程中的帮助。"],
        13.5,
    )
    add_text(slide, 0, 6.48, 16, 0.42, "恳请各位老师批评指正", 26, INK, True, PP_ALIGN.CENTER, TITLE_FONT)
    add_footer(slide, 24)


def slide_refs(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_title(slide, "核心参考文献支撑知识图谱构建与GraphRAG问答方案", "第五部分", 25, 1)
    refs = [
        "[5] 蒲思彤, 马捷. 中医妇科古籍多维度本体构建及语义关系扩展研究.",
        "[6] 汤少梁等. 基于ChatGLM的中医妇科知识图谱自动化构建与临床决策支持研究.",
        "[7] 周涛, 常凯. 基于Neo4j的中医妇科知识图谱构建研究.",
        "[11] 陈哲等. 中医药“辨证论治”智能知识语义网络图谱的构建和应用.",
        "[20] 戴建光等. RAG驱动的自然资源与规划智能问答系统的构建.",
        "[22] Gao F, Xu S, Hao W, et al. KA-RAG: Integrating Knowledge Graphs and Agentic RAG.",
        "[23] Wu Q. Design of Intelligent Q&A System Based on Knowledge Graph Combined with LLM.",
        "[27] Kamalipour A A, Asadi S, Chimeh A M M. Modern retrieval-augmented generation architectures.",
    ]
    for i, ref in enumerate(refs):
        y = 1.88 + i * 0.56
        add_box(slide, 1.35, y, 13.0, 0.38, fill=WHITE if i % 2 else PALE_BLUE, line=LIGHT_BLUE, radius=False)
        add_text(slide, 1.55, y + 0.08, 12.55, 0.20, ref, 9.7, INK, False, PP_ALIGN.LEFT)
    add_text(slide, 1.35, 6.72, 12.8, 0.28, "完整参考文献以论文正稿为准，本页保留与答辩内容最相关的代表性文献。", 10.5, MUTED, False, PP_ALIGN.LEFT)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H
    slide_cover(prs)
    slide_toc(prs)
    make_content_slides(prs)
    slide_thanks(prs)
    slide_refs(prs)
    prs.save(PPTX_PATH)
    print(PPTX_PATH)


if __name__ == "__main__":
    main()
