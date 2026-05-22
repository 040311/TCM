# -*- coding: utf-8 -*-
"""Import clinical case Excel rows into the local TCM gynecology graph store."""

from __future__ import annotations

import csv
import os
import re
from pathlib import Path
from typing import Any

try:
    from openpyxl import Workbook, load_workbook
except ImportError:  # pragma: no cover - handled at runtime with a clear error.
    Workbook = None  # type: ignore
    load_workbook = None  # type: ignore

from . import database
from .symptom_normalizer import (
    NOISE_PHRASES,
    SYMPTOM_MARKERS,
    clean_symptom,
    contains_noise,
    normalize_symptom_terms,
)


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CASE_EXCEL_PATHS = [
    Path("D:/毕业设计/cases_fields.xlsx"),
    Path("D:/cases_fields.xlsx"),
]
MERGED_OUTPUT_CSV = PROJECT_ROOT / "static" / "data" / "cases_fields_结构化诊疗数据.csv"
MERGED_OUTPUT_XLSX = PROJECT_ROOT / "static" / "data" / "cases_fields_结构化诊疗数据.xlsx"

SOURCE_TYPE = "case_excel"
RAW_FIELDS = ["主诉", "现病史", "查体", "诊断", "中医诊断", "处理", "建议"]
EXPORT_FIELDS = [
    "case_id",
    "就诊号",
    "就诊时间",
    "性别",
    "年龄",
    *RAW_FIELDS,
    "合并诊疗文本",
    "疾病",
    "证型",
    "症状",
    "舌脉",
    "治法",
    "方剂",
    "中药",
]

DISEASE_ALIASES = {
    "月经稀少": "月经过少",
    "月经稀发": "月经后期",
    "经行不畅": "月经过少",
    "月经量少": "月经过少",
    "宫腔粘连术后": "闭经",
}

DISEASE_KEYWORDS = [
    ("月经过少", ["月经过少", "月经稀少", "经量少", "量偏少", "量少"]),
    ("月经后期", ["月经后期", "月经周期延后", "周期延后", "月经稀发"]),
    ("闭经", ["闭经", "停经", "人流术后闭经"]),
    ("痛经", ["痛经", "经行腹痛", "经期腹痛"]),
    ("崩漏", ["崩漏", "阴道流血", "异常出血", "经量多"]),
    ("胎动不安", ["胎动不安", "腰酸腹痛", "妊娠", "保胎"]),
    ("带下病", ["带下", "白带"]),
    ("外阴瘙痒", ["外阴瘙痒", "阴痒"]),
    ("不孕症", ["不孕", "备孕"]),
    ("宫腔粘连", ["宫腔粘连", "子宫内粘连"]),
]

HERB_ALIASES = {
    "熟地黄": "熟地",
    "生地黄": "生地",
    "牡丹皮": "丹皮",
    "山萸肉": "山茱萸",
    "山茱萸肉": "山茱萸",
    "北柴胡": "柴胡",
    "柴胡北柴胡": "柴胡",
    "法半夏": "半夏",
    "姜半夏": "半夏",
    "甘草片": "甘草",
    "干益母草": "益母草",
}

HERB_PREFIXES = [
    "S",
    "盐",
    "酒",
    "醋",
    "炒",
    "麸炒",
    "炙",
    "蜜炙",
    "炮",
    "制",
    "煅",
    "焦",
]


def resolve_case_excel_path(path: str | Path | None = None) -> Path | None:
    candidates: list[Path] = []
    if path:
        candidates.append(Path(path))
    env_path = os.getenv("TCM_GYN_CASE_EXCEL_PATH")
    if env_path:
        candidates.append(Path(env_path))
    candidates.extend(DEFAULT_CASE_EXCEL_PATHS)

    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def import_case_excel(
    conn,
    excel_path: str | Path | None = None,
    *,
    replace_existing: bool = False,
    output_csv: Path = MERGED_OUTPUT_CSV,
    output_xlsx: Path = MERGED_OUTPUT_XLSX,
) -> int:
    if load_workbook is None:
        raise RuntimeError("openpyxl is required to import cases_fields.xlsx")

    path = resolve_case_excel_path(excel_path)
    if path is None:
        return 0

    path = path.resolve()
    if not replace_existing and source_already_imported(conn, path):
        return 0

    if replace_existing:
        remove_existing_source_data(conn, path)

    rows = read_case_rows(path)
    structured_rows = [structure_case_row(row) for row in rows]
    structured_rows = [row for row in structured_rows if row["疾病"] or row["症状"] or row["中药"]]

    write_structured_outputs(structured_rows, output_csv, output_xlsx)

    source_id = conn.execute(
        """
        INSERT INTO knowledge_sources(source_name, source_type, path, row_count, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (path.name, SOURCE_TYPE, str(path), len(structured_rows), database.utc_now()),
    ).lastrowid

    for index, row in enumerate(structured_rows, start=1):
        database.insert_structured_record(
            conn,
            source_id=source_id,
            row_index=index,
            disease=row["疾病"] or "妇科症状待查",
            syndrome=row["证型"] or "待辨证",
            symptoms_text=row["症状"],
            tongue_pulse_text=row["舌脉"],
            therapy=row["治法"],
            formula=row["方剂"],
            herbs_text=row["中药"],
            raw_payload=row,
        )

    conn.commit()
    return len(structured_rows)


def source_already_imported(conn, path: Path) -> bool:
    row = conn.execute(
        """
        SELECT ks.id, COUNT(dr.id) AS record_count
        FROM knowledge_sources ks
        LEFT JOIN diagnosis_records dr ON dr.source_id = ks.id
        WHERE ks.source_type = ? AND ks.path = ?
        GROUP BY ks.id
        ORDER BY ks.id DESC
        LIMIT 1
        """,
        (SOURCE_TYPE, str(path)),
    ).fetchone()
    return bool(row and int(row["record_count"]) > 0)


def remove_existing_source_data(conn, path: Path) -> None:
    source_rows = conn.execute(
        "SELECT id FROM knowledge_sources WHERE source_type = ? AND path = ?",
        (SOURCE_TYPE, str(path)),
    ).fetchall()
    source_ids = [int(row["id"]) for row in source_rows]
    if not source_ids:
        return

    placeholders = ",".join("?" for _ in source_ids)
    record_rows = conn.execute(
        f"SELECT id FROM diagnosis_records WHERE source_id IN ({placeholders})",
        source_ids,
    ).fetchall()
    record_ids = [int(row["id"]) for row in record_rows]
    if record_ids:
        record_placeholders = ",".join("?" for _ in record_ids)
        conn.execute(f"DELETE FROM triples WHERE source_record_id IN ({record_placeholders})", record_ids)
        conn.execute(f"DELETE FROM diagnosis_records WHERE id IN ({record_placeholders})", record_ids)
    conn.execute(f"DELETE FROM knowledge_sources WHERE id IN ({placeholders})", source_ids)
    conn.commit()


def read_case_rows(path: Path) -> list[dict[str, str]]:
    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]
    rows_iter = ws.iter_rows(values_only=True)
    try:
        raw_headers = next(rows_iter)
    except StopIteration:
        return []
    headers = [normalize_cell(value) for value in raw_headers]
    rows: list[dict[str, str]] = []
    for values in rows_iter:
        row = {
            headers[index]: normalize_cell(value)
            for index, value in enumerate(values)
            if index < len(headers) and headers[index]
        }
        if any(row.get(field) for field in RAW_FIELDS):
            rows.append(row)
    return rows


def normalize_cell(value: Any) -> str:
    text = database.normalize_text(value)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def structure_case_row(row: dict[str, str]) -> dict[str, str]:
    merged_text = merge_raw_fields(row)
    tcm_pairs = extract_tcm_diagnoses(row.get("中医诊断") or row.get("诊断") or "")
    disease = ""
    syndrome = ""
    if tcm_pairs:
        disease, syndrome = tcm_pairs[0]
    if not disease:
        disease = extract_western_or_inferred_disease(row, merged_text)
    disease = DISEASE_ALIASES.get(disease, disease)
    if not syndrome:
        syndrome = "待辨证"

    symptoms = extract_symptoms(row)
    tongue_pulse = extract_tongue_pulse(row.get("查体", ""))
    herbs = extract_herbs(row.get("处理", ""))
    therapy = infer_therapy(disease, syndrome, bool(herbs))
    formula = extract_formula(row.get("处理", ""), herbs, row.get("case_id", ""))

    structured = {field: row.get(field, "") for field in EXPORT_FIELDS if field in row}
    structured.update(
        {
            "合并诊疗文本": merged_text,
            "疾病": disease or "妇科症状待查",
            "证型": syndrome,
            "症状": "、".join(symptoms),
            "舌脉": "、".join(tongue_pulse),
            "治法": therapy,
            "方剂": formula,
            "中药": "、".join(herbs),
        }
    )
    for field in EXPORT_FIELDS:
        structured.setdefault(field, "")
    return structured


def merge_raw_fields(row: dict[str, str]) -> str:
    parts = []
    for field in RAW_FIELDS:
        value = row.get(field, "")
        if value:
            parts.append(f"{field}：{value}")
    return "\n".join(parts)


def extract_tcm_diagnoses(text: str) -> list[tuple[str, str]]:
    clean = normalize_cell(text)
    if not clean:
        return []
    if "中医诊断" in clean:
        clean = clean.split("中医诊断", 1)[1]
    if "西医诊断" in clean:
        clean = clean.split("西医诊断", 1)[0]
    clean = re.sub(r"^[：:\s]+", "", clean)

    pairs = []
    for match in re.finditer(r"(?:^|[;；\s])(?:\d+[、.．]\s*)?([^()（）;；]+?)\s*[（(]([^()（）]+)[)）]", clean):
        disease = re.sub(r"^\d+[、.．]\s*", "", match.group(1)).strip(" ，,。；;：:")
        syndrome = match.group(2).strip(" ，,。；;：:")
        if disease and syndrome:
            pairs.append((disease, normalize_syndrome(syndrome)))
    return unique_pairs(pairs)


def normalize_syndrome(value: str) -> str:
    text = value.strip()
    if text and not text.endswith("证"):
        text += "证"
    return text


def extract_western_or_inferred_disease(row: dict[str, str], merged_text: str) -> str:
    diagnosis = row.get("诊断", "")
    if "西医诊断" in diagnosis:
        west = diagnosis.split("西医诊断", 1)[1]
        west = re.sub(r"^[：:\s]+", "", west)
        match = re.search(r"(?:\d+[、.．]\s*)?([^,，、;；()（）\s]+)", west)
        if match:
            disease = match.group(1).strip(" ，,。；;：:")
            if disease:
                return DISEASE_ALIASES.get(disease, disease)

    compact = database.normalize_text(merged_text)
    for disease, keywords in DISEASE_KEYWORDS:
        if any(keyword in compact for keyword in keywords):
            return disease
    return "妇科症状待查"


def extract_symptoms(row: dict[str, str]) -> list[str]:
    text = "。".join(filter(None, [row.get("主诉", ""), row.get("现病史", ""), row.get("查体", "")]))
    text = re.sub(r"\b[LP]MP[:：]?\s*[0-9.\-/年月日]+", "", text, flags=re.I)
    tokens = re.split(r"[，,。；;\n\r]+", text)
    symptoms = []
    chief = row.get("主诉", "")
    if chief and len(chief) <= 24 and not contains_noise(chief):
        symptoms.extend(normalize_symptom_terms(chief))
    for token in tokens:
        term = clean_symptom(token)
        if not term or contains_noise(term):
            continue
        if any(marker in term for marker in SYMPTOM_MARKERS):
            symptoms.extend(normalize_symptom_terms(term))
    return unique_terms(symptoms, limit=8)


def contains_noise(text: str) -> bool:
    return any(noise in text for noise in NOISE_PHRASES)


def extract_tongue_pulse(exam_text: str) -> list[str]:
    text = normalize_cell(exam_text)
    results = []
    for prefix in ["舌", "舌质", "苔", "脉"]:
        for match in re.finditer(fr"{prefix}[^，,。；;\s]{{0,12}}", text):
            term = match.group(0).strip(" ，,。；;：:")
            if term and term not in {"舌", "苔", "脉", "舌质"}:
                results.append(term)
    return unique_terms(results, limit=8)


def extract_herbs(treatment_text: str) -> list[str]:
    text = normalize_cell(treatment_text)
    herbs = []
    for match in re.finditer(r"([A-Za-z]?[\u4e00-\u9fff（）()]{1,16}?)(?:先煎|包煎|后下|烊化|冲服)?\s*\d+(?:\.\d+)?\s*(?:g|G|克)", text):
        herb = normalize_herb_name(match.group(1))
        if is_valid_herb_name(herb):
            herbs.append(herb)
    return unique_terms(herbs, limit=40)


def normalize_herb_name(name: str) -> str:
    text = normalize_cell(name)
    text = re.sub(r"[（）()].*$", "", text)
    for prefix in sorted(HERB_PREFIXES, key=len, reverse=True):
        if text.startswith(prefix) and len(text) > len(prefix) + 1:
            text = text[len(prefix) :]
            break
    return HERB_ALIASES.get(text, text)


def is_valid_herb_name(name: str) -> bool:
    if not name or len(name) < 2 or len(name) > 8:
        return False
    if any(keyword in name for keyword in ["每次", "每日", "用法", "频次", "胶囊", "片", "检查", "治疗"]):
        return False
    return bool(re.fullmatch(r"[\u4e00-\u9fff]+", name))


def infer_therapy(disease: str, syndrome: str, has_herbs: bool) -> str:
    if not syndrome or syndrome == "待辨证":
        return "临床中药调治" if has_herbs else "待医师辨证拟定"

    methods = []
    if "肝郁" in syndrome:
        methods.append("疏肝解郁")
    if "肾虚" in syndrome or "肝肾" in syndrome:
        methods.append("补肾益精")
    if "血瘀" in syndrome or "瘀" in syndrome:
        methods.append("活血化瘀")
    if "血虚" in syndrome or "气血" in syndrome:
        methods.append("益气养血")
    if "湿" in syndrome:
        methods.append("健脾化湿")
    if "痰" in syndrome:
        methods.append("化痰散结")
    if "热" in syndrome:
        methods.append("清热凉血")
    if "寒" in syndrome:
        methods.append("温经散寒")

    if any(word in disease for word in ["月经", "闭经"]):
        methods.append("调经")
    elif "痛经" in disease:
        methods.append("止痛")
    elif "胎" in disease:
        methods.append("安胎")
    elif "带下" in disease:
        methods.append("止带")

    if not methods:
        return "辨证调治"
    return "，".join(unique_terms(methods, limit=6))


def extract_formula(treatment_text: str, herbs: list[str], case_id: str) -> str:
    text = normalize_cell(treatment_text)
    for match in re.finditer(r"([\u4e00-\u9fff]{2,12}(?:汤|丸|散|饮|煎|胶囊))", text):
        name = match.group(1)
        if not any(noise in name for noise in ["检查", "治疗", "报告"]):
            return name
    if herbs:
        suffix = case_id or "未编号"
        return f"临床处方-{suffix}"
    return ""


def write_structured_outputs(rows: list[dict[str, str]], csv_path: Path, xlsx_path: Path) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=EXPORT_FIELDS)
        writer.writeheader()
        writer.writerows([{field: row.get(field, "") for field in EXPORT_FIELDS} for row in rows])

    if Workbook is None:
        return
    wb = Workbook()
    ws = wb.active
    ws.title = "结构化诊疗数据"
    ws.append(EXPORT_FIELDS)
    for row in rows:
        ws.append([row.get(field, "") for field in EXPORT_FIELDS])
    xlsx_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(xlsx_path)


def unique_terms(items: list[str], limit: int | None = None) -> list[str]:
    seen = set()
    result = []
    for item in items:
        clean = normalize_cell(item)
        if not clean or clean in seen:
            continue
        seen.add(clean)
        result.append(clean)
        if limit and len(result) >= limit:
            break
    return result


def unique_pairs(items: list[tuple[str, str]]) -> list[tuple[str, str]]:
    seen = set()
    result = []
    for item in items:
        if item in seen:
            continue
        seen.add(item)
        result.append(item)
    return result
