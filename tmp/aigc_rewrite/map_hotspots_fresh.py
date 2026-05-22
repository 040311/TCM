import json
import re
from difflib import SequenceMatcher
from pathlib import Path
from docx import Document

ROOT = Path(r'D:\PythonProject\bishe\tmp\aigc_rewrite')
REPORT = ROOT / 'report_pdftotext_fresh.txt'
DOCX = ROOT / 'working_snapshot.docx'
OUT_JSON = ROOT / 'hotspot_mapping_fresh.json'
OUT_TXT = ROOT / 'hotspot_mapping_fresh.txt'


def normalize(text: str) -> str:
    text = text.replace('\u3000', '')
    text = re.sub(r'\s+', '', text)
    text = text.replace('—', '-').replace('－', '-').replace('–', '-')
    text = text.replace('“', '"').replace('”', '"').replace('‘', "'").replace('’', "'")
    return text


def page_from_line(line: str, current):
    m = re.search(r'AIGC检测\((\d+)/(\d+)\)', line)
    return int(m.group(1)) if m else current


def is_boundary(line: str) -> bool:
    s = line.strip()
    if not s:
        return False
    if re.search(r'AIGC检测\(\d+/\d+\)', s):
        return False
    if re.match(r'AI\s+\d+%$', s):
        return True
    if re.match(r'\d+(\.\d+){0,2}\s+', s):
        return True
    if re.match(r'(图|表)\s*\d+(\.\d+)?', s):
        return True
    if s in {'摘   要', 'Abstract', '目    录'}:
        return True
    if s.startswith('关键词：') or s.startswith('Keywords'):
        return True
    if s.startswith('Design and Implementation'):
        return True
    return False


def extract_hotspots():
    raw = REPORT.read_text(encoding='utf-8', errors='replace').splitlines()
    page = None
    hotspots=[]
    i=0
    while i < len(raw):
        page = page_from_line(raw[i], page)
        m = re.match(r'\s*AI\s+(\d+)%\s*$', raw[i])
        if not m:
            i += 1
            continue
        score = int(m.group(1))
        start_page = page
        j = i+1
        collected=[]
        while j < len(raw):
            page = page_from_line(raw[j], page)
            if is_boundary(raw[j]):
                break
            s = raw[j].strip()
            if s and not re.fullmatch(r'[\[\]\d]+', s):
                collected.append(s)
            j += 1
        text = re.sub(r'\s+', ' ', ''.join(collected)).strip()
        # remove accidental page markers embedded by pdftotext
        text = re.sub(r'AIGC检测\(\d+/\d+\)', '', text).strip()
        if text:
            hotspots.append({'score': score, 'page': start_page, 'line': i+1, 'report_text': text, 'report_norm': normalize(text)})
        i = max(j, i+1)
    return hotspots


def iter_doc_paragraphs():
    doc = Document(str(DOCX))
    for idx,p in enumerate(doc.paragraphs):
        text = p.text.strip()
        if text:
            yield idx, text, p.style.name if p.style is not None else ''

paragraphs = list(iter_doc_paragraphs())
hotspots = extract_hotspots()

for hs in hotspots:
    hn=hs['report_norm']
    best=None
    for idx,text,style in paragraphs:
        tn=normalize(text)
        if not tn:
            continue
        # Prefer containment when report chunk is clipped by page boundaries.
        if hn in tn or tn in hn:
            ratio = min(len(hn), len(tn)) / max(len(hn), len(tn))
            score = 0.82 + ratio * 0.18
        else:
            # compare windows around length if the paragraph is much longer
            if len(tn) > len(hn) * 1.6 and len(hn) > 80:
                # quick sliding by sentence-like chunks is expensive; use SequenceMatcher for now
                score = SequenceMatcher(None, hn, tn).ratio()
            else:
                score = SequenceMatcher(None, hn, tn).ratio()
        if best is None or score > best[0]:
            best=(score, idx, text, style)
    hs['match_ratio']=round(best[0],4) if best else 0
    hs['doc_idx']=best[1] if best else None
    hs['doc_text']=best[2] if best else ''
    hs['style']=best[3] if best else ''

OUT_JSON.write_text(json.dumps(hotspots, ensure_ascii=False, indent=2), encoding='utf-8')
with OUT_TXT.open('w', encoding='utf-8') as f:
    for hs in hotspots:
        f.write(f"page={hs['page']} score={hs['score']} line={hs['line']} idx={hs['doc_idx']} ratio={hs['match_ratio']} style={hs['style']}\n")
        f.write('REPORT: '+hs['report_text'][:1000]+'\n')
        f.write('DOC:    '+hs['doc_text'][:1000]+'\n\n')
print('hotspots', len(hotspots))
print('mapped>=0.90', sum(1 for h in hotspots if h['match_ratio']>=0.90))
print('mapped>=0.75', sum(1 for h in hotspots if h['match_ratio']>=0.75))
print('low')
for h in hotspots:
    if h['match_ratio']<0.75:
        print(h['page'], h['score'], h['doc_idx'], h['match_ratio'], h['report_text'][:80])
