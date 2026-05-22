from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.shared import RGBColor


DOCX_PATH = Path("C:/Users/33676/Desktop/TCM_Gynecology_KG_Thesis_reference_revision.docx")
REPORT_PATH = Path("D:/PythonProject/bishe/output/doc/TCM_Gynecology_KG_Thesis_final_check_report.txt")


def set_run_font(run, bold: bool | None = None) -> None:
    run.font.name = "Times New Roman"
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "宋体")
    run.font.color.rgb = RGBColor(0, 0, 0)
    if bold is not None:
        run.bold = bold
        run.font.bold = bold


def set_paragraph_text(paragraph, text: str) -> None:
    paragraph.clear()
    run = paragraph.add_run(text)
    set_run_font(run, bold=False)


def set_cell_text(cell, text: str) -> None:
    paragraph = cell.paragraphs[0]
    set_paragraph_text(paragraph, text)
    for extra in cell.paragraphs[1:]:
        extra.clear()


def repair_paragraphs(doc: Document) -> int:
    replacements = {
        142: "本系统开发主要依赖Python、Flask、SQLite、Neo4j社区版、ECharts、Bootstrap等开源或免费可用工具，不需要采购商业数据库和专用硬件。项目数据来源为本地结构化诊疗表和已整理的名词解释、治法说明、药物图片索引，能够在普通个人计算机上完成开发、运行和测试。从毕业设计实施角度看，系统开发成本主要体现在资料整理、功能实现、测试验证和论文撰写上，经济投入较低，具备可行性。",
        149: "结合系统当前实现边界，系统并未实现账号登录、角色权限和后台管理，因此本文将用户角色划分为普通使用者和系统维护者两类。普通使用者通过浏览器访问系统，完成知识检索、辅助问答、图谱浏览和收藏复盘；系统维护者负责维护结构化诊疗数据、重建SQLite数据库、同步Neo4j图谱、检查药物图片资源和运行服务。该划分能够真实反映项目当前边界，避免引入未实现的权限管理模块。",
        178: "数据维护业务主要由系统维护者完成。维护者修改结构化诊疗数据或药物图片清单后，可以通过系统维护流程触发数据库重建。数据库重建时系统会清空与知识图谱相关的数据，再重新导入诊疗记录、实体、三元组和名词解释。若需要更新Neo4j图谱，维护者执行图谱同步流程，将SQLite中的标准化三元组写入Neo4j。这样可以保证数据维护流程以SQLite为单一事实来源，减少多处手工修改带来的不一致。",
        246: "系统模块之间通过统一的数据对象协作。前端提交查询条件和用户输入，后端返回状态信息、提示信息和业务数据；数据库层向业务层提供标准化诊疗记录、实体集合和关系集合；图谱同步流程读取本地知识关系并写入图数据库。统一的数据表达降低了模块之间的耦合度，也便于测试阶段核对接口结果的一致性。",
        251: "系统后端运行环境为Python，核心依赖包括轻量级后端框架、图数据库访问组件和数据处理组件。项目按职责划分为后端服务入口、数据访问层、问答推理模块、图谱同步模块、知识增强模块、前端页面和静态资源等部分。后端负责接口路由、数据持久化、图谱同步和问答逻辑，前端负责页面展示、模块切换、结果渲染和图谱交互。论文只描述这些职责边界和实现逻辑。",
        252: "系统启动时会执行数据库初始化和知识增强流程，保证本地数据库存在并写入名词解释、治法说明和药物图片索引。服务默认在本地浏览器端口运行，便于毕业设计演示。与初稿中泛化描述不同，本文定稿将系统实现限定在当前项目实际支持的范围内，不写未实现的用户登录、角色权限、加密存储和后台管理功能。",
        260: "这种同步方式避免了直接从原始数据生成图谱数据导致的重复逻辑。SQLite始终是本地标准化知识库，Neo4j只是图谱展示层的数据承载。当原始诊疗数据或名词解释发生变化时，维护者先重建SQLite，再执行图谱同步流程，即可保证两个数据层的一致性。",
        287: "系统本地运行流程较为直接。维护者先安装项目依赖，再启动后端服务。服务启动后会自动初始化SQLite数据库，并加载知识增强数据。用户通过浏览器访问本地服务地址即可进入系统首页。若只测试检索和问答功能，不需要启动Neo4j；若需要测试图谱浏览功能，则需要提前启动Neo4j服务并执行图谱同步流程。",
        288: "部署时需要关注数据库位置、Neo4j连接信息和大模型接口配置。数据库位置用于指定SQLite数据文件；Neo4j连接信息包括服务地址、用户和密码；大模型配置包括模型名称、接口地址和临时密钥。论文中不展示任何真实密钥，只说明系统支持兼容接口调用，并且在不可用时回退到本地规则。",
        308: "从测试结果看，系统能够完成毕业设计要求的核心功能。数据层面，系统可以从本地结构化数据构建诊疗记录、实体和三元组，并通过统计接口返回可验证数量。检索层面，疾病和方剂等关键词能够返回对应实体说明。问答层面，本地GraphRAG规则能够根据典型痛经寒凝血瘀证输入召回正确候选，并展示症状、舌脉、治法、方剂和中药链路。图谱层面，Neo4j可用时能够展示全图和局部子图，未连接时接口能够返回清晰错误。",
        316: "后续补测可以从数据规模、问答质量和异常路径三个方向展开。数据规模测试可通过扩充结构化诊疗记录，观察导入时间、实体去重和图谱渲染情况；问答质量测试可设计覆盖8类疾病和15类证型的标准输入，比较候选证型排序是否符合预期；异常路径测试可模拟空数据库、Neo4j断开、大模型超时、收藏编号不存在等情况，检查接口是否返回稳定错误结构。",
        320: "本文基于真实毕业设计项目，完成了中医妇科疾病诊疗知识图谱系统的设计与实现。系统以结构化诊疗数据为来源，围绕疾病、证型、症状、舌脉、治法、方剂和中药构建知识实体和关系三元组，形成可检索、可展示、可用于问答推理的本地知识库。后端采用Flask提供服务接口，SQLite负责数据持久化，Neo4j负责图谱关系展示，前端通过浏览器页面实现交互式功能。",
        327: "行文至此，本次毕业设计和论文写作工作也接近尾声。回顾整个过程，从最初确定题目、整理中医妇科诊疗资料，到设计数据库、实现后端服务、调试问答模块和完善论文结构，每一步都让我对软件工程实践和专业知识整理有了更加具体的认识。",
    }
    count = 0
    for index, text in replacements.items():
        if index < len(doc.paragraphs):
            set_paragraph_text(doc.paragraphs[index], text)
            count += 1
    return count


def repair_table_cells(doc: Document) -> int:
    replacements = [
        (13, 7, 1, "后端服务测试、浏览器人工验证、数据库统计校验"),
    ]
    count = 0
    for table_index, row_index, cell_index, text in replacements:
        if table_index < len(doc.tables) and row_index < len(doc.tables[table_index].rows):
            row = doc.tables[table_index].rows[row_index]
            if cell_index < len(row.cells):
                set_cell_text(row.cells[cell_index], text)
                count += 1
    return count


def collect_text(doc: Document) -> list[tuple[str, str]]:
    texts: list[tuple[str, str]] = []
    for i, paragraph in enumerate(doc.paragraphs):
        text = paragraph.text.strip()
        if text:
            texts.append((f"P{i}", text))
    for ti, table in enumerate(doc.tables):
        for ri, row in enumerate(table.rows):
            row_text = " | ".join(" ".join(p.text for p in cell.paragraphs).strip() for cell in row.cells)
            if row_text.strip():
                texts.append((f"T{ti}R{ri}", row_text))
    return texts


def check_doc(doc: Document) -> list[str]:
    texts = collect_text(doc)
    problems: list[str] = []
    code_like = re.compile(
        r"/api/|"
        r"\b(GET|POST|DELETE|PUT)\b|"
        r"\b(answerMode|qaMode|useLLM|apiKey|baseUrl|llm_error|api_ok|api_error|default_disclaimer|normalize_text|split_terms|INSERTORIGNORE|upsert|UNIQUE|LIKE)\b|"
        r"\b\w+_\w+\b|"
        r"\b\w+\.(?:py|js|css|html|json|db|csv)\b",
        re.IGNORECASE,
    )
    disallowed_words = re.compile(r"函数名|项目代码|代码文件|源代码|源码")
    for loc, text in texts:
        if "???" in text:
            problems.append(f"{loc}: encoding placeholder remains: {text}")
        if code_like.search(text):
            problems.append(f"{loc}: code-like token remains: {text}")
        if disallowed_words.search(text):
            problems.append(f"{loc}: code wording remains: {text}")

    for name in ("Heading 1", "Heading 2", "Heading 3"):
        if doc.styles[name].font.bold is not False:
            problems.append(f"{name} style bold is {doc.styles[name].font.bold}")
    for i, paragraph in enumerate(doc.paragraphs):
        if paragraph.style.name.startswith("Heading"):
            for run in paragraph.runs:
                if run.text and run.bold is True:
                    problems.append(f"P{i}: heading run remains bold: {paragraph.text}")
        if re.match(r"^[图表]\d+(?:\.\d+)?\s+", paragraph.text.strip()):
            for run in paragraph.runs:
                if run.text:
                    size = run.font.size.pt if run.font.size else None
                    if size != 10.5 or run.bold is True:
                        problems.append(
                            f"P{i}: caption format wrong size={size} bold={run.bold}: {paragraph.text}"
                        )
    return problems


def main() -> None:
    doc = Document(str(DOCX_PATH))
    paragraph_count = repair_paragraphs(doc)
    cell_count = repair_table_cells(doc)
    doc.save(str(DOCX_PATH))

    check_docx = Document(str(DOCX_PATH))
    problems = check_doc(check_docx)
    report = [
        "中医妇科知识图谱论文最终检查报告",
        f"工作稿：{DOCX_PATH}",
        f"修复编码受影响段落：{paragraph_count}段",
        f"修复编码受影响表格单元格：{cell_count}个",
        f"最终自动检查问题数：{len(problems)}",
    ]
    report.extend(problems[:100])
    REPORT_PATH.write_text("\n".join(report), encoding="utf-8")
    print("\n".join(report))


if __name__ == "__main__":
    main()
