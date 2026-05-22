from pathlib import Path

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import RGBColor


DOCX_PATH = Path("C:/Users/33676/Desktop/TCM_Gynecology_KG_Thesis_reference_revision.docx")


def set_run_font(run) -> None:
    run.font.name = "Times New Roman"
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "宋体")
    run.font.color.rgb = RGBColor(0, 0, 0)
    run.bold = False


def force_update_fields(doc: Document) -> None:
    settings = doc.settings.element
    update = settings.find(qn("w:updateFields"))
    if update is None:
        update = OxmlElement("w:updateFields")
        settings.append(update)
    update.set(qn("w:val"), "true")


doc = Document(str(DOCX_PATH))
for paragraph in doc.paragraphs:
    if paragraph.text.strip().startswith("5.12 代码结构与可维护性分析"):
        paragraph.clear()
        run = paragraph.add_run("5.12 模块结构与可维护性分析\t34")
        set_run_font(run)
force_update_fields(doc)
doc.save(str(DOCX_PATH))
print("updated toc cache")
