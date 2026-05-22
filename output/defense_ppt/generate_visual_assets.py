from __future__ import annotations

import math
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


OUT = Path(r"D:\PythonProject\bishe\output\defense_ppt\assets")
OUT.mkdir(parents=True, exist_ok=True)

W, H = 1200, 720
BLUE = "#26397E"
MID = "#526FB8"
LIGHT = "#E8EEF9"
PALE = "#F6F8FD"
INK = "#1F2638"
MUTED = "#64708A"
GREEN = "#1E8771"
ORANGE = "#D88B4A"
RED = "#C62532"
WHITE = "#FFFFFF"


def font(size: int, bold: bool = False):
    candidates = [
        r"C:\Windows\Fonts\msyhbd.ttc" if bold else r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf" if bold else r"C:\Windows\Fonts\simsun.ttc",
        r"C:\Windows\Fonts\arial.ttf",
    ]
    for p in candidates:
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            pass
    return ImageFont.load_default()


F_TITLE = font(34, True)
F_SUB = font(22, False)
F_BODY = font(20, False)
F_SMALL = font(16, False)
F_NUM = font(42, True)
F_LABEL = font(18, True)


def canvas() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    for cx, cy, r in [(80, 640, 150), (1120, 80, 120)]:
        for i in range(9):
            rr = r - i * 13
            d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline="#C8D6F0", width=2)
    return img, d


def text_size(d: ImageDraw.ImageDraw, text: str, fnt) -> tuple[int, int]:
    box = d.textbbox((0, 0), text, font=fnt)
    return box[2] - box[0], box[3] - box[1]


def centered(d: ImageDraw.ImageDraw, box: tuple[int, int, int, int], text: str, fnt, fill=INK):
    x1, y1, x2, y2 = box
    tw, th = text_size(d, text, fnt)
    d.text((x1 + (x2 - x1 - tw) / 2, y1 + (y2 - y1 - th) / 2 - 2), text, font=fnt, fill=fill)


def multiline(
    d: ImageDraw.ImageDraw,
    xy: tuple[int, int],
    text: str,
    fnt,
    fill=INK,
    width: int = 22,
    line_gap: int = 8,
):
    x, y = xy
    lines = []
    for paragraph in text.split("\n"):
        lines.extend(textwrap.wrap(paragraph, width=width) or [""])
    for line in lines:
        d.text((x, y), line, font=fnt, fill=fill)
        y += fnt.size + line_gap


def rounded(d: ImageDraw.ImageDraw, box, fill=PALE, outline=LIGHT, radius=24, width=2):
    d.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def arrow(d: ImageDraw.ImageDraw, p1, p2, fill=MID, width=4):
    d.line((p1, p2), fill=fill, width=width)
    x1, y1 = p1
    x2, y2 = p2
    ang = math.atan2(y2 - y1, x2 - x1)
    for a in (ang + math.pi * 0.82, ang - math.pi * 0.82):
        d.line((x2, y2, x2 + 16 * math.cos(a), y2 + 16 * math.sin(a)), fill=fill, width=width)


def pill(d, x, y, w, h, label, fill=BLUE, text_fill=WHITE):
    rounded(d, (x, y, x + w, y + h), fill=fill, outline=fill, radius=h // 2, width=1)
    centered(d, (x, y, x + w, y + h), label, F_LABEL, text_fill)


def save(img: Image.Image, name: str):
    img.save(OUT / name, quality=95)


def make_chain():
    img, d = canvas()
    d.text((88, 58), "中医妇科诊疗链条被结构化为可追溯知识路径", font=F_TITLE, fill=BLUE)
    d.line((88, 112, 1110, 112), fill="#D8E1F3", width=3)
    nodes = [
        ("疾病", "痛经、闭经、带下病"),
        ("证型", "寒凝血瘀证等"),
        ("症状/舌脉", "小腹冷痛、舌黯脉紧"),
        ("治法", "温经散寒、化瘀止痛"),
        ("方剂", "少腹逐瘀汤"),
        ("中药", "当归、川芎、延胡索"),
    ]
    x0, y = 86, 270
    step = 180
    for i, (title, sub) in enumerate(nodes):
        x = x0 + i * step
        rounded(d, (x, y, x + 138, y + 96), fill=PALE, outline="#BFD0EE", radius=22, width=3)
        centered(d, (x + 10, y + 14, x + 128, y + 42), title, F_LABEL, BLUE)
        centered(d, (x + 10, y + 48, x + 128, y + 84), sub, F_SMALL, MUTED)
        if i < len(nodes) - 1:
            arrow(d, (x + 146, y + 48), (x + step - 14, y + 48), MID, 3)
    rounded(d, (190, 470, 1010, 565), fill="#FFFFFF", outline="#DDE6F4", radius=28, width=2)
    centered(d, (230, 488, 970, 520), "每个候选结果都能回到“实体 - 关系 - 原始诊疗记录”中核验", F_SUB, INK)
    centered(d, (230, 525, 970, 552), "适合用于知识学习、路径解释和答辩演示", F_SMALL, MUTED)
    save(img, "tcm_diagnosis_chain.png")


def make_position():
    img, d = canvas()
    d.text((88, 58), "系统定位：学习辅助，而不是临床诊断替代", font=F_TITLE, fill=BLUE)
    cards = [
        ("学习者", "疾病、证型、方药知识快速查询", GREEN),
        ("知识图谱", "把诊疗链条转化为节点和关系", BLUE),
        ("安全边界", "输出相似度分析与线下就医提示", ORANGE),
    ]
    for i, (title, body, color) in enumerate(cards):
        x = 128 + i * 330
        rounded(d, (x, 180, x + 270, 455), fill=PALE, outline="#C9D7F0", radius=28, width=2)
        d.ellipse((x + 95, 215, x + 175, 295), fill=color)
        centered(d, (x + 95, 215, x + 175, 295), str(i + 1), F_NUM, WHITE)
        centered(d, (x + 20, 320, x + 250, 354), title, F_SUB, BLUE)
        multiline(d, (x + 42, 374), body, F_BODY, MUTED, width=12, line_gap=7)
    arrow(d, (402, 315), (450, 315), MID, 4)
    arrow(d, (732, 315), (780, 315), MID, 4)
    pill(d, 395, 545, 410, 52, "非诊断声明 + 证据链输出 + 风险提示", fill=BLUE)
    save(img, "system_position.png")


def make_research():
    img, d = canvas()
    d.text((88, 58), "研究现状从知识组织走向图谱约束下的智能问答", font=F_TITLE, fill=BLUE)
    cols = [
        ("传统资料", "教材、方书和表格保存\n查询依赖人工比对", "#F7F9FE"),
        ("知识图谱", "实体、关系和本体建模\n支持路径展示", "#EEF3FC"),
        ("GraphRAG", "先检索图谱证据\n再组织问答结果", "#F7F9FE"),
    ]
    for i, (title, body, fill) in enumerate(cols):
        x = 105 + i * 345
        rounded(d, (x, 185, x + 280, 430), fill=fill, outline="#C8D6F0", radius=28, width=3)
        centered(d, (x, 212, x + 280, 252), title, F_SUB, BLUE)
        multiline(d, (x + 45, 292), body, F_BODY, INK, width=12, line_gap=12)
        if i < 2:
            arrow(d, (x + 295, 306), (x + 330, 306), MID, 4)
    rounded(d, (210, 510, 990, 585), fill="#FFFFFF", outline="#DDE6F4", radius=26, width=2)
    centered(d, (230, 525, 970, 558), "本文取舍：先保证小规模知识库结构正确，再开展可解释问答推理", F_SUB, INK)
    save(img, "research_status.png")


def make_tech_route():
    img, d = canvas()
    d.text((88, 58), "技术路线以标准化数据为起点，并把证据链贯穿到问答输出", font=F_TITLE, fill=BLUE)
    rows = [
        ("数据准备", ["结构化CSV", "字段校验", "术语拆分"]),
        ("图谱构建", ["实体去重", "关系三元组", "SQLite持久化"]),
        ("图谱展示", ["Neo4j同步", "全图浏览", "局部三跳"]),
        ("问答推理", ["症状舌脉命中", "字符向量召回", "候选排序"]),
        ("结果输出", ["证据链", "治法方药", "安全提示"]),
    ]
    y = 150
    for i, (stage, items) in enumerate(rows):
        x = 105 + i * 214
        rounded(d, (x, y, x + 168, y + 330), fill=PALE if i % 2 == 0 else WHITE, outline="#C8D6F0", radius=24, width=2)
        pill(d, x + 24, y + 26, 120, 38, stage, fill=BLUE if i < 3 else GREEN)
        for j, item in enumerate(items):
            rounded(d, (x + 22, y + 92 + j * 66, x + 146, y + 138 + j * 66), fill=WHITE, outline="#DDE6F4", radius=12, width=1)
            centered(d, (x + 24, y + 98 + j * 66, x + 144, y + 132 + j * 66), item, F_SMALL, INK)
        if i < len(rows) - 1:
            arrow(d, (x + 174, y + 165), (x + 205, y + 165), MID, 3)
    rounded(d, (230, 555, 970, 612), fill="#FFFFFF", outline="#DDE6F4", radius=22, width=2)
    centered(d, (245, 568, 955, 596), "核心原则：以本地知识库为事实来源，让回答沿已有证据展开", F_BODY, BLUE)
    save(img, "tech_route.png")


def make_ontology():
    img, d = canvas()
    d.text((88, 58), "领域本体围绕“疾病-证型-方药”组织辨证论治语义", font=F_TITLE, fill=BLUE)
    center = (600, 355)
    nodes = [
        ("疾病", 240, 190),
        ("证型", 600, 170),
        ("症状", 900, 235),
        ("舌脉", 930, 450),
        ("治法", 600, 555),
        ("方剂", 280, 480),
        ("中药", 230, 310),
    ]
    relations = [
        ("疾病", "证型", "属证型"),
        ("证型", "症状", "有症状"),
        ("证型", "舌脉", "见舌脉"),
        ("证型", "治法", "宜治法"),
        ("治法", "方剂", "用方剂"),
        ("方剂", "中药", "含中药"),
    ]
    pos = {name: (x, y) for name, x, y in nodes}
    for a, b, label in relations:
        x1, y1 = pos[a]
        x2, y2 = pos[b]
        arrow(d, (x1, y1), (x2, y2), "#9AB0DE", 3)
        lx, ly = (x1 + x2) // 2, (y1 + y2) // 2
        rounded(d, (lx - 45, ly - 15, lx + 45, ly + 15), fill=WHITE, outline="#DDE6F4", radius=12, width=1)
        centered(d, (lx - 43, ly - 12, lx + 43, ly + 12), label, F_SMALL, MID)
    for name, x, y in nodes:
        d.ellipse((x - 48, y - 48, x + 48, y + 48), fill=PALE, outline=MID, width=4)
        centered(d, (x - 46, y - 20, x + 46, y + 20), name, F_LABEL, BLUE)
    save(img, "ontology_graph.png")


def make_ui_mock(name: str, title: str, mode: str):
    img, d = canvas()
    d.text((88, 54), title, font=F_TITLE, fill=BLUE)
    rounded(d, (95, 125, 1105, 620), fill="#F5F8FC", outline="#DDE6F4", radius=26, width=2)
    rounded(d, (120, 155, 300, 590), fill=WHITE, outline="#E1E8F5", radius=18, width=1)
    nav = ["工作台", "智能问答", "知识图谱", "总结收藏"]
    for i, n in enumerate(nav):
        y = 195 + i * 70
        active = (mode == "qa" and n == "智能问答") or (mode == "search" and n == "智能问答") or (mode == "graph" and n == "知识图谱") or (mode == "fav" and n == "总结收藏")
        rounded(d, (142, y, 278, y + 42), fill=GREEN if active else WHITE, outline=GREEN if active else "#E1E8F5", radius=14, width=1)
        centered(d, (142, y, 278, y + 42), n, F_SMALL, WHITE if active else INK)
    rounded(d, (330, 155, 1075, 210), fill=WHITE, outline="#E1E8F5", radius=18, width=1)
    if mode == "search":
        centered(d, (355, 165, 515, 200), "知识检索", F_SUB, BLUE)
        rounded(d, (355, 235, 960, 285), fill=WHITE, outline="#C8D6F0", radius=18, width=2)
        d.text((380, 250), "痛经", font=F_BODY, fill=INK)
        pill(d, 980, 235, 70, 50, "搜索", fill=GREEN)
        for i, (name2, kind, body) in enumerate([("痛经", "疾病", "经期或行经前后小腹疼痛"), ("少腹逐瘀汤", "方剂", "温经活血、散寒止痛"), ("延胡索", "中药", "活血、行气、止痛")]):
            y = 320 + i * 78
            rounded(d, (360, y, 1035, y + 58), fill=WHITE, outline="#DDE6F4", radius=16, width=1)
            d.text((382, y + 12), name2, font=F_BODY, fill=BLUE)
            pill(d, 520, y + 12, 70, 28, kind, fill=MID)
            d.text((610, y + 16), body, font=F_SMALL, fill=MUTED)
    elif mode == "qa":
        centered(d, (355, 165, 525, 200), "诊疗问答", F_SUB, BLUE)
        rounded(d, (355, 235, 1035, 315), fill=WHITE, outline="#C8D6F0", radius=18, width=2)
        multiline(d, (380, 252), "经期小腹冷痛，得热痛减，色黯有块，舌黯，脉沉紧", F_BODY, INK, width=30)
        pill(d, 890, 335, 125, 42, "最终推理", fill=GREEN)
        rounded(d, (355, 405, 1035, 545), fill=WHITE, outline="#DDE6F4", radius=18, width=1)
        d.text((382, 430), "候选证型：痛经 - 寒凝血瘀证", font=F_BODY, fill=BLUE)
        multiline(d, (382, 468), "证据链：小腹冷痛 / 得热痛减 / 舌黯脉沉紧 → 温经散寒、化瘀止痛 → 少腹逐瘀汤", F_SMALL, MUTED, width=42)
    elif mode == "graph":
        centered(d, (355, 165, 525, 200), "知识图谱", F_SUB, BLUE)
        for x, y, label, color in [(560, 305, "证型", BLUE), (400, 250, "疾病", GREEN), (760, 245, "症状", MID), (825, 430, "舌脉", ORANGE), (600, 515, "方剂", RED), (420, 450, "中药", "#6BA6A6")]:
            arrow(d, (560, 305), (x, y), "#C7D5EE", 2)
        for x, y, label, color in [(560, 305, "证型", BLUE), (400, 250, "疾病", GREEN), (760, 245, "症状", MID), (825, 430, "舌脉", ORANGE), (600, 515, "方剂", RED), (420, 450, "中药", "#6BA6A6")]:
            d.ellipse((x - 45, y - 45, x + 45, y + 45), fill=color)
            centered(d, (x - 45, y - 22, x + 45, y + 20), label, F_LABEL, WHITE)
    elif mode == "fav":
        centered(d, (355, 165, 525, 200), "总结收藏", F_SUB, BLUE)
        for i, title2 in enumerate(["痛经寒凝血瘀证推理摘要", "少腹逐瘀汤方药链路", "后续追问信息"]):
            y = 245 + i * 105
            rounded(d, (365, y, 1025, y + 82), fill=WHITE, outline="#DDE6F4", radius=18, width=1)
            d.text((392, y + 18), title2, font=F_BODY, fill=BLUE)
            d.text((392, y + 50), "已保存候选证型、证据链、安全提示和复盘说明", font=F_SMALL, fill=MUTED)
    save(img, name)


def make_test_table():
    img, d = canvas()
    d.text((88, 58), "测试用例覆盖核心功能和异常路径", font=F_TITLE, fill=BLUE)
    headers = ["编号", "测试内容", "输入/操作", "预期结果", "结果"]
    rows = [
        ["T1", "数据初始化", "启动服务", "返回统计数量", "通过"],
        ["T3", "知识检索", "检索“痛经”", "返回疾病说明", "通过"],
        ["T6", "痛经辨证", "冷痛、舌黯脉紧", "召回寒凝血瘀证", "通过"],
        ["T10", "图谱异常", "Neo4j未启动", "返回明确提示", "通过"],
        ["T13", "收藏新增", "收藏一次问答", "favorites新增", "通过"],
    ]
    x0, y0 = 95, 150
    widths = [90, 180, 280, 260, 100]
    d.rounded_rectangle((x0, y0, x0 + sum(widths), y0 + 54), radius=16, fill=BLUE)
    x = x0
    for i, h in enumerate(headers):
        centered(d, (x, y0 + 8, x + widths[i], y0 + 44), h, F_LABEL, WHITE)
        x += widths[i]
    y = y0 + 62
    for r, row in enumerate(rows):
        fill = PALE if r % 2 == 0 else WHITE
        rounded(d, (x0, y, x0 + sum(widths), y + 58), fill=fill, outline="#DDE6F4", radius=10, width=1)
        x = x0
        for i, cell in enumerate(row):
            centered(d, (x + 4, y + 12, x + widths[i] - 4, y + 42), cell, F_SMALL if i else F_LABEL, GREEN if cell == "通过" else INK)
            x += widths[i]
        y += 66
    pill(d, 400, 610, 400, 48, "功能测试 + 场景测试 + 数据库统计校验", fill=GREEN)
    save(img, "test_cases.png")


def make_evidence():
    img, d = canvas()
    d.text((88, 58), "典型问答结果可以沿图谱路径解释候选证型", font=F_TITLE, fill=BLUE)
    chain = [
        ("输入", "小腹冷痛\n得热痛减\n舌黯脉沉紧"),
        ("候选证型", "痛经\n寒凝血瘀证"),
        ("治法", "温经散寒\n化瘀止痛"),
        ("方剂", "少腹逐瘀汤"),
        ("中药", "当归 川芎\n延胡索等"),
    ]
    for i, (title, body) in enumerate(chain):
        x = 95 + i * 215
        rounded(d, (x, 210, x + 160, 385), fill=PALE if i % 2 == 0 else WHITE, outline="#C8D6F0", radius=24, width=2)
        centered(d, (x + 10, 230, x + 150, 265), title, F_LABEL, BLUE)
        multiline(d, (x + 28, 292), body, F_BODY, INK, width=8, line_gap=6)
        if i < len(chain) - 1:
            arrow(d, (x + 168, 300), (x + 205, 300), MID, 4)
    rounded(d, (200, 480, 1000, 560), fill="#FFFFFF", outline="#DDE6F4", radius=26, width=2)
    centered(d, (230, 500, 970, 530), "输出不是单句判断，而是候选证型、依据、路径和安全提示的组合", F_BODY, BLUE)
    save(img, "qa_evidence_chain.png")


def make_exception():
    img, d = canvas()
    d.text((88, 58), "异常路径通过统一响应结构保证演示流程稳定", font=F_TITLE, fill=BLUE)
    blocks = [
        ("用户输入", "空输入 / 未命中 / 图数据库断开"),
        ("接口校验", "统一code、msg、data结构"),
        ("降级处理", "SQLite检索与问答继续可用"),
        ("前端提示", "中文错误提示与加载状态"),
    ]
    for i, (title, body) in enumerate(blocks):
        x = 110 + i * 260
        rounded(d, (x, 235, x + 205, 405), fill=PALE, outline="#C8D6F0", radius=24, width=2)
        centered(d, (x + 10, 260, x + 195, 292), title, F_LABEL, BLUE)
        multiline(d, (x + 30, 325), body, F_SMALL, MUTED, width=12, line_gap=7)
        if i < len(blocks) - 1:
            arrow(d, (x + 214, 320), (x + 250, 320), MID, 4)
    pill(d, 348, 505, 505, 48, "Neo4j不可用不影响本地统计、检索和问答", fill=GREEN)
    save(img, "exception_path.png")


def make_challenge():
    img, d = canvas()
    d.text((88, 58), "实现难点通过规则约束和可调试评分逐步化解", font=F_TITLE, fill=BLUE)
    items = [
        ("术语拆分", "分隔符统一\n保留完整短语\n剔除无效空串", BLUE),
        ("候选排序", "实体命中\n症状/舌脉命中\n字符向量相似度", GREEN),
        ("安全边界", "非诊断声明\n风险信号优先\n禁止疗效保证", ORANGE),
    ]
    for i, (title, body, color) in enumerate(items):
        x = 135 + i * 330
        rounded(d, (x, 170, x + 260, 455), fill=PALE if i != 1 else WHITE, outline="#C8D6F0", radius=28, width=2)
        d.ellipse((x + 95, 205, x + 165, 275), fill=color)
        centered(d, (x + 95, 205, x + 165, 275), str(i + 1), F_SUB, WHITE)
        centered(d, (x + 20, 305, x + 240, 338), title, F_SUB, BLUE)
        multiline(d, (x + 65, 370), body, F_BODY, MUTED, width=10, line_gap=8)
        if i < 2:
            arrow(d, (x + 270, 315), (x + 315, 315), MID, 4)
    rounded(d, (235, 530, 965, 592), fill="#FFFFFF", outline="#DDE6F4", radius=24, width=2)
    centered(d, (260, 545, 940, 575), "取舍原则：优先保证可解释、可复现和可答辩验证", F_BODY, BLUE)
    save(img, "challenge_solution.png")


def make_summary():
    img, d = canvas()
    d.text((88, 58), "系统形成“数据-图谱-问答-复盘”的完整闭环", font=F_TITLE, fill=BLUE)
    center = (600, 350)
    items = [
        ("结构化数据", 600, 160),
        ("实体关系", 850, 300),
        ("图谱问答", 760, 545),
        ("总结收藏", 440, 545),
        ("持续维护", 350, 300),
    ]
    for i in range(len(items)):
        _, x1, y1 = items[i]
        _, x2, y2 = items[(i + 1) % len(items)]
        arrow(d, (x1, y1), (x2, y2), "#9AB0DE", 4)
    for idx, (label, x, y) in enumerate(items, start=1):
        d.ellipse((x - 62, y - 62, x + 62, y + 62), fill=PALE, outline=MID, width=4)
        centered(d, (x - 55, y - 35, x + 55, y - 5), f"0{idx}", F_SUB, MID)
        centered(d, (x - 55, y + 4, x + 55, y + 35), label, F_LABEL, BLUE)
    rounded(d, (455, 292, 745, 408), fill=WHITE, outline="#DDE6F4", radius=30, width=2)
    centered(d, (470, 315, 730, 345), "本科毕设可演示系统", F_SUB, INK)
    centered(d, (470, 355, 730, 382), "轻量 · 可解释 · 可扩展", F_SMALL, MUTED)
    save(img, "summary_loop.png")


def make_outlook():
    img, d = canvas()
    d.text((88, 58), "后续优化围绕数据规模、术语规范和问答评测推进", font=F_TITLE, fill=BLUE)
    lanes = [
        ("数据扩充", "增加疾病、证型、方剂和医案记录\n建立来源审核与版本管理", GREEN),
        ("术语标准", "引入同义症状、同义方药映射\n减少重复节点与表达歧义", BLUE),
        ("问答评测", "构建标准输入与专家标注结果\n形成回归测试集", ORANGE),
    ]
    for i, (title, body, color) in enumerate(lanes):
        y = 175 + i * 145
        d.ellipse((118, y + 16, 188, y + 86), fill=color)
        centered(d, (118, y + 16, 188, y + 86), str(i + 1), F_SUB, WHITE)
        rounded(d, (225, y, 1050, y + 108), fill=PALE if i % 2 == 0 else WHITE, outline="#C8D6F0", radius=24, width=2)
        d.text((260, y + 23), title, font=F_SUB, fill=BLUE)
        multiline(d, (450, y + 21), body, F_BODY, MUTED, width=34, line_gap=8)
    save(img, "future_outlook.png")


def main():
    make_chain()
    make_position()
    make_research()
    make_tech_route()
    make_ontology()
    make_ui_mock("search_ui.png", "知识检索页面展示实体说明与来源信息", "search")
    make_ui_mock("qa_ui.png", "诊疗问答页面展示候选证型与证据链", "qa")
    make_ui_mock("graph_ui.png", "图谱浏览页面支持多类实体关系展开", "graph")
    make_ui_mock("favorite_ui.png", "总结收藏页面沉淀问答复盘记录", "fav")
    make_test_table()
    make_evidence()
    make_exception()
    make_challenge()
    make_summary()
    make_outlook()
    print(OUT)


if __name__ == "__main__":
    main()
