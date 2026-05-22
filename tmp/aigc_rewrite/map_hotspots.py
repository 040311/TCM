import json
import re
from difflib import SequenceMatcher
from pathlib import Path

from docx import Document


ROOT = Path(r"D:\PythonProject\bishe\tmp\aigc_rewrite")
REPORT = ROOT / "report_pdftotext.txt"
DOCX = ROOT / "source.docx"


def normalize(text: str) -> str:
    text = text.replace("\u3000", "")
    text = re.sub(r"\s+", "", text)
    text = text.replace("—", "-").replace("－", "-")
    text = text.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    return text


def parse_page(line: str, current: int | None) -> int | None:
    m = re.search(r"AIGC检测\((\d+)/\d+\)", line)
    return int(m.group(1)) if m else current


def is_boundary(line: str) -> bool:
    s = line.strip()
    if not s:
        return False
    if re.search(r"AIGC检测\(\d+/\d+\)", s):
        return False
    if re.match(r"AI\s+\d+%", s):
        return True
    if re.match(r"\d+(\.\d+){0,2}\s+", s):
        return True
    if re.match(r"(表|图)\s*\d+(\.\d+)?", s):
        return True
    if s in {"摘   要", "摘    要", "Abstract", "关键词：知识图谱；中医妇科；辅助查询；证据链；可视化"}:
        return True
    return False


def extract_hotspots() -> list[dict]:
    lines = REPORT.read_text(encoding="utf-8", errors="replace").splitlines()
    page = None
    hotspots: list[dict] = []
    i = 0
    while i < len(lines):
        page = parse_page(lines[i], page)
        marker = re.match(r"\s*AI\s+(\d+)%\s*$", lines[i])
        if not marker:
            i += 1
            continue
        score = int(marker.group(1))
        start_page = page
        j = i + 1
        collected: list[str] = []
        while j < len(lines):
            page = parse_page(lines[j], page)
            if is_boundary(lines[j]):
                break
            s = lines[j].strip()
            if s and not re.fullmatch(r"[\[\]\d]+", s):
                collected.append(s)
            j += 1
        text = re.sub(r"\s+", " ", "".join(collected)).strip()
        if text:
            hotspots.append(
                {
                    "score": score,
                    "page": start_page,
                    "line": i + 1,
                    "report_text": text,
                    "report_norm": normalize(text),
                }
            )
        i = max(j, i + 1)
    return hotspots


def doc_paragraphs() -> list[dict]:
    doc = Document(str(DOCX))
    rows = []
    for idx, para in enumerate(doc.paragraphs):
        text = para.text.strip()
        if not text:
            continue
        style = para.style.name if para.style is not None else ""
        rows.append({"idx": idx, "style": style, "text": text, "norm": normalize(text)})
    return rows


def score_match(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    if a in b or b in a:
        return min(len(a), len(b)) / max(len(a), len(b))
    # Faster than comparing every long string in detail when starts are unrelated.
    return SequenceMatcher(None, a, b, autojunk=False).ratio()


def main() -> None:
    hotspots = extract_hotspots()
    paragraphs = doc_paragraphs()
    used: set[int] = set()
    mapped = []
    for hs in hotspots:
        hn = hs["report_norm"]
        candidates = []
        for p in paragraphs:
            # Skip title and TOC styles when possible.
            if p["style"].lower().startswith("toc"):
                continue
            pn = p["norm"]
            if not pn:
                continue
            ratio = score_match(hn, pn)
            if ratio > 0.35:
                candidates.append((ratio, p))
        candidates.sort(key=lambda x: x[0], reverse=True)
        best_ratio, best = candidates[0] if candidates else (0.0, None)
        record = {
            "score": hs["score"],
            "page": hs["page"],
            "line": hs["line"],
            "report_text": hs["report_text"],
            "match_ratio": round(best_ratio, 4),
            "doc_idx": best["idx"] if best else None,
            "doc_style": best["style"] if best else None,
            "doc_text": best["text"] if best else None,
            "duplicate_doc_idx": best["idx"] in used if best else False,
        }
        if best:
            used.add(best["idx"])
        mapped.append(record)

    (ROOT / "hotspot_mapping.json").write_text(
        json.dumps(mapped, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    lines = []
    for m in mapped:
        lines.append(
            f"page={m['page']} score={m['score']} line={m['line']} "
            f"idx={m['doc_idx']} ratio={m['match_ratio']} style={m['doc_style']}"
        )
        lines.append(f"REPORT: {m['report_text']}")
        lines.append(f"DOC:    {m['doc_text']}")
        lines.append("")
    (ROOT / "hotspot_mapping.txt").write_text("\n".join(lines), encoding="utf-8")
    print("hotspots", len(mapped))
    print("mapped", sum(1 for m in mapped if m["doc_idx"] is not None))
    print(ROOT / "hotspot_mapping.txt")


if __name__ == "__main__":
    main()
