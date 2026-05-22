from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor


DOCX_PATH = Path("C:/Users/33676/Desktop/TCM_Gynecology_KG_Thesis_reference_revision.docx")
REPORT_PATH = Path("D:/PythonProject/bishe/output/doc/TCM_Gynecology_KG_Thesis_no_code_cleanup_report.txt")


def set_run_font(run, *, size_pt: float | None = None, bold: bool | None = None) -> None:
    run.font.name = "Times New Roman"
    if run._element.rPr is None:
        run._element.get_or_add_rPr()
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    if size_pt is not None:
        run.font.size = Pt(size_pt)
    if bold is not None:
        run.bold = bold
        run.font.bold = bold
    run.font.color.rgb = RGBColor(0, 0, 0)


def set_paragraph_text(paragraph, text: str, *, size_pt: float | None = None, bold: bool | None = None) -> None:
    paragraph.clear()
    run = paragraph.add_run(text)
    set_run_font(run, size_pt=size_pt, bold=bold)


def set_cell_text(cell, text: str) -> None:
    paragraph = cell.paragraphs[0]
    set_paragraph_text(paragraph, text, size_pt=10.5, bold=False)
    for extra in cell.paragraphs[1:]:
        extra.clear()


def normalize_all_visible_runs(doc: Document) -> None:
    for paragraph in doc.paragraphs:
        for run in paragraph.runs:
            set_run_font(run)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        set_run_font(run, size_pt=10.5, bold=False)


def remove_heading_bold(doc: Document) -> int:
    touched = 0
    for level in range(1, 10):
        name = f"Heading {level}"
        if name in doc.styles:
            style = doc.styles[name]
            style.font.bold = False
            touched += 1
    for style_name in ("TOC Heading", "Caption"):
        if style_name in doc.styles:
            style = doc.styles[style_name]
            style.font.bold = False
            touched += 1

    for paragraph in doc.paragraphs:
        if paragraph.style.name.startswith("Heading"):
            for run in paragraph.runs:
                set_run_font(run, bold=False)
            touched += 1
    return touched


CAPTION_RE = re.compile(r"^[图表]\d+(?:\.\d+)?\s+")


def format_captions(doc: Document) -> int:
    count = 0
    if "Caption" in doc.styles:
        caption_style = doc.styles["Caption"]
        caption_style.font.size = Pt(10.5)
        caption_style.font.bold = False
    for paragraph in doc.paragraphs:
        if CAPTION_RE.match(paragraph.text.strip()):
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for run in paragraph.runs:
                set_run_font(run, size_pt=10.5, bold=False)
            count += 1
    return count


def replace_paragraphs(doc: Document) -> int:
    replacements = {
        7: "本文围绕中医妇科常见疾病的辅助学习和知识检索需求，设计并实现了中医妇科疾病诊疗知识图谱系统。系统以结构化诊疗数据为基础，抽取疾病、证型、症状、舌脉、治法、方剂和中药等核心实体，构建“疾病—证型—症状/舌脉—治法—方剂—中药”的诊疗关系链。后端提供数据持久化、图谱同步和问答推理服务，前端以浏览器页面形式实现数据看板、知识检索、诊疗问答、图谱浏览和总结收藏等功能，图谱展示部分支持节点与关系的交互式呈现。",
        9: "关键词：知识图谱；中医妇科；辅助查询；证据链；可视化",
        14: "The system builds a structured diagnosis chain from local diagnosis data and normalizes the core entities and relations. The back end provides persistence, graph synchronization and question-answering services, while the browser-based front end supports a data dashboard, knowledge retrieval, auxiliary reasoning, graph browsing and review collection.",
        16: "Keywords：knowledge graph；TCM gynecology；auxiliary inquiry；evidence chain；visualization",
        126: "系统前端采用浏览器端基础技术实现，没有引入复杂的前端工程化框架。页面结构、样式资源和交互逻辑按职责分开，主要服务于模块切换、问答提交、检索结果展示和图谱浏览。该技术选择与项目规模相匹配，可以减少构建配置复杂度，使开发重点放在知识检索、问答交互和图谱可视化上。",
        127: "图谱可视化部分通过浏览器端可视化组件完成力导向图展示，支持节点、边、提示信息、拖拽和缩放等交互能力，适合呈现中医妇科知识图谱中的多类实体和多跳关系。系统按疾病、证型、症状、舌脉、治法、方剂和中药等类别区分节点样式，并在用户点击节点时展示对应的名词解释和药物图片信息。",
        170: "该流程强调查询结果的可解释性。系统返回的不是单纯字符串，而是由实体名称、实体类型、文字说明、图片信息和来源信息组成的结构化结果，前端可以将其展示为检索结果卡片，也可以进一步打开知识详情弹窗。对于未命中的关键词，系统返回明确的中文提示，用户能够知道当前知识库中没有相关知识点，而不是看到空白页面。由于中医妇科术语存在同义表达和症状描述差异，系统默认提供模糊匹配，同时保留精确匹配用于验证特定实体。",
        175: "图谱浏览业务要求前后端协同。用户进入图谱模块后，前端先检查图谱展示区域是否已经初始化，随后向后端请求图谱数据。后端尝试连接图数据库并查询节点和关系，查询成功时返回可供展示的图谱结构；查询失败时返回可读的中文提示，告知用户需要先准备图数据库服务和图谱数据。前端获得图谱数据后，按实体类别生成图例，并将节点和关系渲染到浏览器画布中。",
        181: "数据质量直接影响系统输出。若疾病或证型名称不统一，图谱中会出现重复节点；若症状拆分不合理，问答模块可能无法正确命中；若方剂组成缺失，中药关系链就会中断；若名词解释来源不清，知识卡片的可信度会下降。因此系统在数据导入阶段保留原始记录内容，同时把结构化实体和三元组分表保存，既能支持查询，也能在发现问题时追溯到原始数据行。",
        196: "知识图谱构建模块的输入是本地结构化诊疗数据，数据项包括疾病、证型、症状、舌脉、治法、方剂和中药。系统读取每一行记录后，先保存原始诊疗记录，再将疾病、证型、症状、舌脉、治法、方剂和中药分别整理为知识实体。对于同名同类型实体，系统通过唯一性校验和更新合并策略避免重复节点。随后系统按预定义关系类型生成三元组，例如疾病属证型、证型有症状、证型见舌脉、证型宜治法、治法用方剂和方剂含中药。",
        205: "检索模块的设计重点是简单、稳定、可解释。系统没有使用复杂的搜索引擎，而是利用本地数据库的关键词匹配能力和实体索引完成小规模知识库检索。由于当前知识库实体数量为239个，该方式已经能够满足毕业设计演示和学习查询需求。对于方剂、中药等实体，系统会进一步读取说明、图片路径和来源信息，用于知识卡片展示。",
        212: "图谱可视化模块用于直观展示实体和关系。后端在图数据库可用时查询所有节点和关系，返回可供前端展示的图谱结构。前端图谱渲染逻辑接收数据后初始化图表，根据实体类别设置节点大小、颜色和图例，并支持拖拽、缩放、节点点击和关键词过滤。用户点击节点时，系统展示对应实体说明，实现图谱浏览与知识卡片的联动。",
        226: "表4.4 诊疗记录数据项表",
        228: "表4.5 知识实体数据项表",
        230: "表4.6 知识关系数据项表",
        232: "表4.7 问答会话数据项表",
        234: "表4.8 收藏记录数据项表",
        240: "问答接口是接口设计的重点。前端提交的信息包括用户问题、症状选择、舌脉描述、历史上下文、回答模式和可选模型配置等。后端不会把用户临时输入的密钥保存到问答结果中，而是只在本次请求中用于可选模型调用。接口返回内容包括回答模式、意图判断、候选证型、结果摘要、追问问题、会话状态、检索轨迹、安全提示、模型调用状态和工作流程等，前端据此渲染对话历史、候选证型、证据链和追问按钮。",
        241: "图谱接口需要处理外部服务不可用的情况。由于图数据库是独立服务，开发环境中可能没有启动图数据库或没有导入图谱数据。后端会先尝试连接并执行轻量检测，连接失败时返回空结果标识。全图和过滤接口在检测到无数据时会返回错误提示，前端显示相应说明。该处理方式比直接暴露底层异常更适合演示系统，也能让测试章节说明异常路径。",
        244: "异常处理主要体现在输入校验、数据库查询和外部服务调用三个方面。输入校验包括关键词不能为空、问答输入不能全部为空、收藏数据不能为空等。数据库查询若未命中结果，会返回中文提示。图数据库连接失败时，系统不会影响首页统计和问答功能，而是在图谱接口中提示需要先启动图数据库并同步图谱数据。大模型调用失败时，系统会回退到本地图谱规则，并保留可供排查的错误说明。",
        247: "知识检索模块和图谱浏览模块共享实体详情服务。检索结果中的实体可以打开知识卡片，图谱节点点击后也可以打开同一个知识卡片。这样不仅减少重复实现，还保证用户从不同入口看到的实体说明一致。问答模块和收藏模块也存在协作关系：问答模块生成完整会话，收藏模块根据会话编号复用相关内容，避免前端重复拼装摘要。",
        251: "系统后端运行环境为Python，核心依赖包括轻量级后端框架、图数据库访问组件和数据处理组件。项目按职责划分为后端服务入口、数据访问层、问答推理模块、图谱同步模块、知识增强模块、前端页面和静态资源等部分。后端负责接口路由、数据持久化、图谱同步和问答逻辑，前端负责页面展示、模块切换、结果渲染和图谱交互。论文只描述这些职责边界和实现逻辑。",
        290: "5.12 模块结构与可维护性分析",
        291: "项目规模不大，但已经按职责划分为多个部分。后端服务入口负责页面访问和接口路由，数据访问层负责建表、导入、查询和收藏，问答推理模块负责候选证型召回和证据链组织，图谱操作模块封装图数据库访问，图谱同步模块负责把本地三元组写入图数据库，知识增强模块负责治法说明和图片资源加载。前端部分则分别承担页面交互、问答渲染、图谱渲染和样式展示。",
        292: "这种结构便于后续维护。例如需要增加新的关系类型时，可以优先调整关系类型配置和导入逻辑；需要调整追问问题时，可以修改本体和安全信号配置；需要优化图谱样式时，可以调整前端图谱渲染逻辑；需要新增服务功能时，可以在后端路由层扩展。论文按照这些真实职责描述系统实现，能够让章节内容和项目功能相互对应。",
        311: "测试过程中发现的主要问题集中在数据一致性、接口错误提示和问答边界表达上。数据一致性方面，如果结构化数据存在空值或分隔符不统一，实体拆分结果可能出现空实体或重复短语，因此导入流程需要对每个数据项进行标准化处理，并剔除无效空字符串。接口错误提示方面，图谱接口在图数据库未启动时不能直接暴露底层异常，而应返回用户能理解的提示信息。问答边界方面，回答中必须避免出现“确诊”“处方”“疗效保证”等超出系统定位的表述。",
        312: "针对上述问题，系统采用了几项修正措施。数据库层通过唯一性约束、重复写入控制和外键约束减少重复关系；接口层统一响应结构，保证正常结果和错误提示具有一致格式；问答层通过免责声明和安全信号配置限制输出边界；前端层在空结果、接口失败和加载状态下提供相应提示。修正后，系统在典型演示流程中能够保持较稳定的行为。",
    }
    count = 0
    for idx, text in replacements.items():
        if idx < len(doc.paragraphs):
            set_paragraph_text(doc.paragraphs[idx], text, bold=False)
            count += 1
    return count


def replace_tables(doc: Document) -> int:
    changed = 0
    table_rows = {
        5: [
            ["数据表", "用途", "主要数据项"],
            ["知识来源表", "记录结构化数据来源", "来源名称、来源类型、文件位置、记录数量"],
            ["诊疗记录表", "保存结构化诊疗样本", "疾病、证型、症状、方剂"],
            ["知识实体表", "保存知识实体", "实体名称、实体类型、实体说明、扩展属性"],
            ["知识关系表", "保存知识三元组", "主语实体、关系名称、宾语实体、来源记录"],
            ["名词解释表", "保存名词解释和知识增强文本", "术语名称、解释内容、来源说明"],
            ["问答会话表", "保存问答会话", "用户描述、症状选择、问答结果"],
            ["收藏记录表", "保存收藏总结", "关联会话、推理摘要、收藏内容"],
            ["操作日志表", "保存操作日志", "操作类型、操作详情、创建时间"],
        ],
        6: [
            ["数据项名称", "数据类型", "是否必填", "数据项说明"],
            ["编号", "整数型", "是", "记录唯一标识"],
            ["知识来源编号", "整数型", "否", "对应知识来源记录"],
            ["原始记录序号", "整数型", "是", "原始数据中的行序号"],
            ["疾病名称", "文本型", "是", "妇科疾病名称"],
            ["证型名称", "文本型", "是", "中医辨证类型"],
            ["症状描述", "文本型", "是", "症状原文内容"],
            ["舌脉描述", "文本型", "否", "舌象与脉象内容"],
            ["治法", "文本型", "否", "治疗原则"],
            ["方剂", "文本型", "否", "方剂名称"],
            ["中药组成", "文本型", "否", "方剂中的中药内容"],
        ],
        7: [
            ["数据项名称", "数据类型", "是否必填", "数据项说明"],
            ["编号", "整数型", "是", "实体唯一标识"],
            ["实体名称", "文本型", "是", "疾病、证型、症状等名称"],
            ["实体类型", "文本型", "是", "实体所属类别"],
            ["实体说明", "文本型", "否", "实体解释或补充说明"],
            ["扩展属性", "文本型", "否", "图片、来源等扩展信息"],
            ["创建时间", "文本型", "是", "记录创建时间"],
            ["更新时间", "文本型", "是", "记录更新时间"],
        ],
        8: [
            ["数据项名称", "数据类型", "是否必填", "数据项说明"],
            ["编号", "整数型", "是", "关系记录唯一标识"],
            ["主语实体编号", "整数型", "是", "关系起点实体"],
            ["关系名称", "文本型", "是", "实体之间的语义关系"],
            ["宾语实体编号", "整数型", "是", "关系终点实体"],
            ["来源记录编号", "整数型", "否", "对应诊疗记录来源"],
            ["关系置信度", "小数型", "否", "关系可信程度"],
            ["创建时间", "文本型", "是", "关系创建时间"],
        ],
        9: [
            ["数据项名称", "数据类型", "是否必填", "数据项说明"],
            ["编号", "整数型", "是", "问答会话唯一标识"],
            ["用户描述", "文本型", "是", "用户输入的病情描述"],
            ["症状选择", "文本型", "是", "用户选择的症状集合"],
            ["舌脉输入", "文本型", "否", "用户补充的舌脉信息"],
            ["模型调用标记", "整数型", "否", "记录是否启用外部模型"],
            ["问答结果内容", "文本型", "是", "问答返回的完整内容"],
            ["创建时间", "文本型", "是", "会话创建时间"],
        ],
        10: [
            ["数据项名称", "数据类型", "是否必填", "数据项说明"],
            ["编号", "整数型", "是", "收藏记录唯一标识"],
            ["关联会话编号", "整数型", "否", "对应问答会话"],
            ["用户描述", "文本型", "是", "用户输入内容摘要"],
            ["推理结果摘要", "文本型", "是", "候选证型和推理结果"],
            ["方药链路提示", "文本型", "是", "图谱中的治法与方药关系"],
            ["追问或生活提示", "文本型", "是", "后续追问与非诊断提示"],
            ["收藏摘要内容", "文本型", "是", "收藏页面展示的完整摘要"],
        ],
        11: [
            ["接口类别", "交互方式", "功能说明", "主要返回内容"],
            ["统计信息接口", "读取", "获取数据库统计信息", "诊疗样本、实体、关系和收藏数量"],
            ["症状选项接口", "读取", "获取可选症状信息", "症状名称集合"],
            ["问答选项接口", "读取", "获取问答表单选项", "症状分组、舌脉分组"],
            ["推荐问题接口", "读取", "获取推荐问题", "疾病查询、方剂查询、辨证对比等问题组"],
            ["知识检索接口", "提交查询", "按关键词检索知识点", "实体名称、类型、说明、图片来源"],
            ["问答推理接口", "提交查询", "执行图谱增强问答推理", "候选证型、摘要、追问、检索轨迹"],
            ["实体详情接口", "读取", "获取实体详情", "实体描述、图片、来源"],
            ["全图数据接口", "读取", "加载完整知识图谱", "图谱节点和关系"],
            ["局部图谱接口", "读取", "加载指定实体的局部图谱", "局部节点和关系"],
            ["收藏新增接口", "提交内容", "新增收藏总结", "收藏记录编号"],
            ["收藏列表接口", "读取", "获取收藏列表", "收藏记录集合"],
            ["收藏删除接口", "提交操作", "删除收藏记录", "删除结果"],
        ],
        14: [
            ["编号", "测试内容", "操作描述", "预期结果", "测试结果"],
            ["T1", "数据库统计", "打开统计信息页面或触发统计查询", "返回诊疗样本、实体、三元组和收藏数量", "通过，返回17条样本、239个实体、364条三元组"],
            ["T2", "症状选项", "打开症状选择区域", "返回可选症状列表", "通过，返回本地症状实体集合"],
            ["T3", "疾病检索", "以痛经为关键词进行全库精确检索", "返回痛经疾病实体及说明", "通过，返回痛经实体"],
            ["T4", "方剂检索", "以少腹逐瘀汤为关键词检索", "返回方剂出处、组成、功效和主治", "通过，返回少腹逐瘀汤详情"],
            ["T5", "空关键词", "提交空关键词", "返回错误提示", "通过，接口提示关键词不能为空"],
        ],
        15: [
            ["编号", "测试内容", "操作描述", "预期结果", "测试结果"],
            ["T6", "痛经辨证", "输入小腹冷痛、得热痛减、色黯有块、畏寒肢冷、舌黯脉沉紧", "候选结果包含痛经寒凝血瘀证", "通过，返回痛经—寒凝血瘀证及少腹逐瘀汤链路"],
            ["T7", "最终推理", "选择最终推理模式并关闭外部模型调用", "返回本地图谱规则结果", "通过，返回本地规则推理结果"],
            ["T8", "安全提示", "输入妊娠期出血相关描述", "回答包含线下就医提示", "通过，安全信号可命中妊娠期出血"],
            ["T9", "追问生成", "输入信息不完整的症状描述", "返回3到5个追问", "通过，返回缺失症状和舌脉相关追问"],
        ],
    }
    for table_idx, rows in table_rows.items():
        if table_idx >= len(doc.tables):
            continue
        table = doc.tables[table_idx]
        for r_idx, values in enumerate(rows):
            if r_idx >= len(table.rows):
                continue
            for c_idx, text in enumerate(values):
                if c_idx >= len(table.rows[r_idx].cells):
                    continue
                set_cell_text(table.rows[r_idx].cells[c_idx], text)
                changed += 1
    return changed


def collect_leftovers(doc: Document) -> list[str]:
    patterns = [
        r"/api/",
        r"\b(GET|POST|DELETE|PUT)\b",
        r"\b(answerMode|qaMode|useLLM|apiKey|baseUrl|llm_error|api_ok|api_error|default_disclaimer)\b",
        r"\b(normalize_text|split_terms|INSERTORIGNORE|upsert|UNIQUE|LIKE)\b",
        r"\b\w+_\w+\b",
        r"\b\w+\.(?:py|js|css|html|json|db|csv)\b",
    ]
    regex = re.compile("|".join(patterns), re.IGNORECASE)
    leftovers: list[str] = []
    for i, paragraph in enumerate(doc.paragraphs):
        text = paragraph.text.strip()
        if regex.search(text):
            leftovers.append(f"P{i}: {text}")
    for ti, table in enumerate(doc.tables):
        for ri, row in enumerate(table.rows):
            text = " | ".join(" ".join(p.text for p in cell.paragraphs).strip() for cell in row.cells)
            if regex.search(text):
                leftovers.append(f"T{ti}R{ri}: {text}")
    return leftovers


def main() -> None:
    doc = Document(str(DOCX_PATH))
    normalize_all_visible_runs(doc)
    heading_changes = remove_heading_bold(doc)
    paragraph_changes = replace_paragraphs(doc)
    table_changes = replace_tables(doc)
    caption_count = format_captions(doc)
    doc.save(str(DOCX_PATH))

    check_doc = Document(str(DOCX_PATH))
    leftovers = collect_leftovers(check_doc)
    report = [
        "中医妇科知识图谱论文格式与代码痕迹清理报告",
        "",
        f"工作稿：{DOCX_PATH}",
        "备份：C:/Users/33676/Desktop/TCM_Gynecology_KG_Thesis_reference_revision_backup_20260511_222606.docx",
        "",
        "已完成修改：",
        f"1. 取消正文各级标题样式加粗，并清理标题段落直接加粗：{heading_changes}处。",
        f"2. 图题、表题统一设置为五号宋体、居中、非加粗：{caption_count}处。",
        f"3. 正文中程序标识、接口字段、函数名式表达改写为论文表述：{paragraph_changes}段。",
        f"4. 数据库表、接口表和测试表中的代码式字段/路径改写为中文数据项或业务说明：{table_changes}个单元格。",
        "",
        f"自动扫描残留代码式标识：{len(leftovers)}处。",
    ]
    report.extend(leftovers[:80])
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text("\n".join(report), encoding="utf-8")
    print("\n".join(report))


if __name__ == "__main__":
    main()
