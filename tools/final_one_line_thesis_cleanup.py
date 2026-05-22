from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.shared import RGBColor


DOCX_PATH = Path("C:/Users/33676/Desktop/TCM_Gynecology_KG_Thesis_reference_revision.docx")


doc = Document(str(DOCX_PATH))
paragraph = doc.paragraphs[322]
paragraph.clear()
run = paragraph.add_run(
    "与初稿相比，本文定稿对系统边界进行了重新校准。未实现的MySQL、用户认证、角色权限、"
    "大规模性能指标等内容已删除或改写，数据库设计、接口设计、图谱构建流程、问答时序和"
    "测试用例均改为系统实际支持的内容。这样处理能够提高论文与项目的一致性，也降低答辩时"
    "被追问实现细节而无法对应系统功能的风险。"
)
run.font.name = "Times New Roman"
run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "宋体")
run.font.color.rgb = RGBColor(0, 0, 0)
run.bold = False
doc.save(str(DOCX_PATH))
print("updated paragraph 322")
