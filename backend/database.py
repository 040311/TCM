# -*- coding: utf-8 -*-
"""SQLite storage for the TCM gynecology knowledge system.

The project already uses Neo4j for graph visualization.  This module adds a
durable relational store for source rows, normalized entities, triples, QA
sessions, favorites, and operation logs so the app can keep working even when
Neo4j is not running locally.
"""

from __future__ import annotations

import csv
import json
import os
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from .graph_projection import canonical_syndrome, describe_node
from .symptom_normalizer import normalize_symptoms_text, split_symptom_text


BASE_DIR = Path(__file__).resolve().parent.parent
CSV_PATH = BASE_DIR / "static" / "data" / "中医妇科结构化诊疗知识.csv"
CASE_EXCEL_PATH = Path(os.getenv("TCM_GYN_CASE_EXCEL_PATH", "D:/毕业设计/cases_fields.xlsx"))
DB_PATH = Path(
    os.getenv("TCM_GYN_DB_PATH", str(BASE_DIR / "backend" / "data" / "tcm_gyn_system.db"))
)
MASTER_DB_PATH = Path(
    os.getenv("TCM_GYN_MASTER_DB_PATH", str(BASE_DIR / "backend" / "data" / "master.db"))
)

RELATION_TYPES = {
    "疾病属证型": "属证型",
    "证型有症状": "有症状",
    "证型见舌脉": "见舌脉",
    "证型宜治法": "宜治法",
    "治法用方剂": "用方剂",
    "方剂含中药": "含中药",
}

ENTITY_ORDER = ["疾病", "证型", "症状", "舌脉", "治法", "方剂", "中药", "名词"]

NORMALIZED_SYMPTOM_DESCRIPTIONS = {
    "月经停闭": "指月经逾期不至、停行或未按期来潮等表现；在图谱中作为症状表现节点，与“闭经”等疾病节点区分。",
    "月经周期延后": "指月经周期较平素明显推迟或间隔延长，常用于归并月经后期、周期推迟、月经稀发等相近表述。",
    "月经周期提前": "指月经周期提前来潮，常与气虚、血热等辨证线索结合分析。",
    "月经周期紊乱": "指月经来潮时间不规律，归并周期不定、先后无定等相近描述。",
    "行经时间延长": "指行经天数延长、淋漓不净或点滴不止等表现；在图谱中作为经期表现而非疾病病名。",
    "经期缩短": "指行经天数较短，是月经异常的时间维度表现。",
    "经量减少": "指经量偏少、月经量减少或月经稀少等表现。",
    "经量增多": "指经量偏多、明显增多或崩漏样出血等表现。",
    "经色异常": "指经血颜色偏暗、偏淡、鲜红等异常变化，用于提示寒热虚实或血瘀等线索。",
    "经血有块": "指经血夹有血块、瘀块等表现，常作为血瘀辨证线索。",
    "经行腹痛": "指经前、经期或经后出现小腹疼痛、冷痛或胀痛等表现；在图谱中作为疼痛表现，与“痛经”疾病节点区分。",
    "阴道出血": "指非正常经期或妊娠相关阴道流血、少量流血、异常出血等表现。",
    "阴道褐色分泌物": "指阴道出现褐色、血性或陈旧性分泌物表现。",
    "带下异常": "指白带或阴道分泌物量、色、质、气味异常等表现。",
    "外阴瘙痒不适": "指外阴或阴道局部瘙痒、干涩等不适表现，常与湿热、感染或带下异常等信息联动。",
    "下腹疼痛": "指下腹、小腹、少腹隐痛或疼痛等表现。",
    "下腹胀坠": "指下腹胀满、坠胀、肛门坠胀等不适表现。",
    "腰酸腰痛": "指腰酸、腰痛、腰膝酸软等表现，常作为肾虚或冲任失调的参考症状。",
    "乳房胀痛": "指经前或平素乳房胀痛、乳胀等表现，常与肝郁气滞相关。",
    "胸胁胀满": "指胸胁胀满、胸闷、嗳气叹息等气机不畅相关表现，常与肝郁辨证线索联动。",
    "乏力疲倦": "指神疲乏力、体倦等全身症状。",
    "头晕": "指头晕、头昏或眩晕样表现。",
    "睡眠欠佳": "指睡眠差、失眠、多梦、早醒等表现。",
    "纳差": "指食欲不佳、纳呆、食少等表现。",
    "恶心呕吐": "指恶心、呕吐、干呕等胃气上逆表现。",
    "大便异常": "指便溏、便秘、大便干稀异常等表现。",
    "小便异常": "指尿频、尿急、尿痛、小便不利等表现。",
    "妊娠腹痛下坠": "指妊娠期腹痛、腰酸、下坠感、少量阴道流血等先兆性表现；疾病节点仍使用“胎动不安”等病名。",
    "求孕未孕": "指备孕未孕、有生育要求或求孕困难等患者主诉线索；疾病节点仍使用“不孕症”。",
    "宫腔形态异常线索": "指宫腔形态异常、子宫内膜薄、疑似粘连等检查或病史线索；疾病节点仍使用“宫腔粘连”。",
    "宫腔残留影像线索": "指宫腔或妊娠组织残留相关影像和病史信息；用于症状/体征层级，不作为疾病病名。",
    "潮热盗汗": "指潮热、盗汗、烘热汗出等阴虚或围绝经相关表现。",
    "口干口苦": "指口干、口苦、咽干等津液或郁热相关表现。",
    "情志不舒": "指烦躁、易怒、焦虑、抑郁等情志相关表现。",
    "畏寒肢冷": "指畏寒、肢冷、小腹冷感等寒象表现，常用于提示阳虚、寒凝等辨证方向。",
    "面色异常": "指面色萎黄、苍白或晦黯等外观表现，常与气血亏虚、血瘀或肾虚等证候联动。",
    "月经异常": "用于归并未能细分但与月经周期、经期、经量或经行相关的异常描述。",
    "阴道异常": "用于归并未能细分但与阴道出血、分泌物或局部不适相关的异常描述。",
    "腹部不适": "用于归并未能细分的腹痛、腹胀或下腹不适描述。",
    "腰部不适": "用于归并未能细分的腰酸、腰痛或腰部不适描述。",
    "宫腔异常": "用于归并未能细分的宫腔、内膜或术后复查异常描述。",
}


def utc_now() -> str:
    return datetime.utcnow().isoformat(timespec="seconds")


def normalize_text(value: Any) -> str:
    return str(value or "").strip()


def split_terms(text: Any) -> list[str]:
    """Split Chinese medical term lists while preserving useful symptom phrases."""
    value = normalize_text(text)
    if not value:
        return []
    parts = re.split(r"[，,、；;]", value)
    return [part.strip() for part in parts if part.strip()]


def _json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _json_loads(value: str | None) -> dict[str, Any]:
    if not value:
        return {}
    try:
        data = json.loads(value)
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        return {}


def _resolve_db_path(db_path: str | Path | None = None) -> Path:
    if db_path is not None:
        return Path(db_path)
    try:
        from flask import g, has_request_context

        if has_request_context() and getattr(g, "user_db_path", None):
            return Path(g.user_db_path)
    except Exception:
        pass
    return DB_PATH


def _same_path(left: Path, right: Path) -> bool:
    try:
        return left.resolve() == right.resolve()
    except OSError:
        return left.absolute() == right.absolute()


def get_connection(
    db_path: str | Path | None = None,
    *,
    read_only: bool = False,
    allow_master_write: bool = False,
) -> sqlite3.Connection:
    path = _resolve_db_path(db_path)
    if _same_path(path, MASTER_DB_PATH) and not read_only and not allow_master_write:
        raise RuntimeError(f"禁止写入原始数据库：{MASTER_DB_PATH}")

    path.parent.mkdir(parents=True, exist_ok=True)
    if read_only:
        uri = f"file:{path.resolve().as_posix()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True)
    else:
        conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    if not read_only:
        conn.execute("PRAGMA journal_mode = WAL")
    return conn


@contextmanager
def connection_scope(
    conn: sqlite3.Connection | None = None,
    *,
    db_path: str | Path | None = None,
    read_only: bool = False,
    allow_master_write: bool = False,
):
    if conn is not None:
        yield conn
        return
    owned = get_connection(db_path, read_only=read_only, allow_master_write=allow_master_write)
    try:
        yield owned
    finally:
        owned.close()


def create_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS knowledge_sources (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_name TEXT NOT NULL,
            source_type TEXT NOT NULL,
            path TEXT,
            row_count INTEGER DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS diagnosis_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_id INTEGER,
            row_index INTEGER NOT NULL,
            disease TEXT NOT NULL,
            syndrome TEXT NOT NULL,
            symptoms_text TEXT NOT NULL,
            tongue_pulse_text TEXT,
            therapy TEXT,
            formula TEXT,
            herbs_text TEXT,
            raw_payload TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(source_id, row_index),
            FOREIGN KEY(source_id) REFERENCES knowledge_sources(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS entities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            entity_type TEXT NOT NULL,
            description TEXT,
            properties_json TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE(name, entity_type)
        );

        CREATE TABLE IF NOT EXISTS triples (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_id INTEGER NOT NULL,
            predicate TEXT NOT NULL,
            object_id INTEGER NOT NULL,
            source_record_id INTEGER,
            confidence REAL DEFAULT 1.0,
            created_at TEXT NOT NULL,
            UNIQUE(subject_id, predicate, object_id, source_record_id),
            FOREIGN KEY(subject_id) REFERENCES entities(id) ON DELETE CASCADE,
            FOREIGN KEY(object_id) REFERENCES entities(id) ON DELETE CASCADE,
            FOREIGN KEY(source_record_id) REFERENCES diagnosis_records(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS term_explanations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            term TEXT NOT NULL UNIQUE,
            explanation TEXT NOT NULL,
            source TEXT DEFAULT 'api.py',
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS qa_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_description TEXT NOT NULL,
            symptoms_json TEXT NOT NULL,
            tongue_pulse TEXT,
            llm_used INTEGER DEFAULT 0,
            answer_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS favorites (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            qa_session_id INTEGER,
            user_description TEXT NOT NULL,
            reasoning_result TEXT NOT NULL,
            medication_advice TEXT NOT NULL,
            lifestyle_advice TEXT NOT NULL,
            summary_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(qa_session_id) REFERENCES qa_sessions(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS operation_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            action TEXT NOT NULL,
            detail_json TEXT,
            created_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_entities_name ON entities(name);
        CREATE INDEX IF NOT EXISTS idx_entities_type ON entities(entity_type);
        CREATE INDEX IF NOT EXISTS idx_triples_subject ON triples(subject_id);
        CREATE INDEX IF NOT EXISTS idx_triples_object ON triples(object_id);
        CREATE INDEX IF NOT EXISTS idx_records_disease ON diagnosis_records(disease);
        CREATE INDEX IF NOT EXISTS idx_records_syndrome ON diagnosis_records(syndrome);
        """
    )
    conn.commit()


def reset_database(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        DELETE FROM favorites;
        DELETE FROM qa_sessions;
        DELETE FROM operation_logs;
        DELETE FROM triples;
        DELETE FROM entities;
        DELETE FROM diagnosis_records;
        DELETE FROM knowledge_sources;
        DELETE FROM term_explanations;
        """
    )
    conn.commit()


def reset_knowledge_graph_store(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        DELETE FROM triples;
        DELETE FROM entities;
        DELETE FROM diagnosis_records;
        DELETE FROM knowledge_sources;
        DELETE FROM term_explanations;
        """
    )
    conn.commit()


def prune_orphan_entities(conn: sqlite3.Connection) -> int:
    """Remove entities that are no longer connected to any diagnosis triple."""
    deleted = conn.execute(
        """
        DELETE FROM entities
        WHERE NOT EXISTS (
            SELECT 1 FROM triples
            WHERE triples.subject_id = entities.id OR triples.object_id = entities.id
        )
        """
    ).rowcount
    conn.commit()
    return int(deleted or 0)


def upsert_entity(
    conn: sqlite3.Connection,
    name: str,
    entity_type: str,
    description: str = "",
    properties: dict[str, Any] | None = None,
) -> int:
    clean_name = normalize_text(name)
    clean_type = normalize_text(entity_type) or "名词"
    if not clean_name:
        raise ValueError("entity name cannot be empty")

    now = utc_now()
    properties_json = _json_dumps(properties or {})
    conn.execute(
        """
        INSERT INTO entities(name, entity_type, description, properties_json, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(name, entity_type) DO UPDATE SET
            description = CASE
                WHEN excluded.description != '' THEN excluded.description
                ELSE COALESCE(entities.description, '')
            END,
            properties_json = excluded.properties_json,
            updated_at = excluded.updated_at
        """,
        (clean_name, clean_type, description or "", properties_json, now, now),
    )
    row = conn.execute(
        "SELECT id FROM entities WHERE name = ? AND entity_type = ?",
        (clean_name, clean_type),
    ).fetchone()
    return int(row["id"])


def insert_triple(
    conn: sqlite3.Connection,
    subject_id: int,
    predicate: str,
    object_id: int,
    source_record_id: int | None,
    confidence: float = 1.0,
) -> None:
    conn.execute(
        """
        INSERT OR IGNORE INTO triples(subject_id, predicate, object_id, source_record_id, confidence, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (subject_id, predicate, object_id, source_record_id, confidence, utc_now()),
    )


def insert_structured_record(
    conn: sqlite3.Connection,
    *,
    source_id: int,
    row_index: int,
    disease: str,
    syndrome: str,
    symptoms_text: str = "",
    tongue_pulse_text: str = "",
    therapy: str = "",
    formula: str = "",
    herbs_text: str = "",
    raw_payload: dict[str, Any] | None = None,
) -> int:
    disease = normalize_text(disease) or "妇科症状待查"
    syndrome = normalize_text(syndrome) or "待辨证"
    symptoms_text = normalize_text(symptoms_text)
    symptoms_text = normalize_symptoms_text(symptoms_text, limit=12)
    tongue_pulse_text = normalize_text(tongue_pulse_text)
    therapy = normalize_text(therapy)
    formula = normalize_text(formula)
    herbs_text = normalize_text(herbs_text)

    record_id = conn.execute(
        """
        INSERT INTO diagnosis_records(
            source_id, row_index, disease, syndrome, symptoms_text, tongue_pulse_text,
            therapy, formula, herbs_text, raw_payload, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            source_id,
            row_index,
            disease,
            syndrome,
            symptoms_text,
            tongue_pulse_text,
            therapy,
            formula,
            herbs_text,
            _json_dumps(raw_payload or {}),
            utc_now(),
        ),
    ).lastrowid

    disease_id = upsert_entity(conn, disease, "疾病")
    syndrome_id = upsert_entity(conn, syndrome, "证型")
    insert_triple(conn, disease_id, RELATION_TYPES["疾病属证型"], syndrome_id, record_id)

    for symptom in split_terms(symptoms_text):
        symptom_id = upsert_entity(conn, symptom, "症状")
        insert_triple(conn, syndrome_id, RELATION_TYPES["证型有症状"], symptom_id, record_id)

    for tongue_pulse in split_terms(tongue_pulse_text):
        tongue_pulse_id = upsert_entity(conn, tongue_pulse, "舌脉")
        insert_triple(conn, syndrome_id, RELATION_TYPES["证型见舌脉"], tongue_pulse_id, record_id)

    therapy_id = None
    if therapy:
        therapy_id = upsert_entity(conn, therapy, "治法")
        insert_triple(conn, syndrome_id, RELATION_TYPES["证型宜治法"], therapy_id, record_id)

    if formula:
        formula_id = upsert_entity(conn, formula, "方剂")
        if therapy_id:
            insert_triple(conn, therapy_id, RELATION_TYPES["治法用方剂"], formula_id, record_id)

        for herb in split_terms(herbs_text):
            herb_id = upsert_entity(conn, herb, "中药")
            insert_triple(conn, formula_id, RELATION_TYPES["方剂含中药"], herb_id, record_id)

    return int(record_id)


def import_csv_data(conn: sqlite3.Connection, csv_path: Path = CSV_PATH) -> None:
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    source_id = conn.execute(
        """
        INSERT INTO knowledge_sources(source_name, source_type, path, row_count, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (csv_path.name, "csv", str(csv_path), len(rows), utc_now()),
    ).lastrowid

    for index, row in enumerate(rows, start=1):
        disease = normalize_text(row.get("疾病"))
        syndrome = normalize_text(row.get("证型"))
        symptoms_text = normalize_text(row.get("症状"))
        tongue_pulse_text = normalize_text(row.get("舌脉"))
        therapy = normalize_text(row.get("治法"))
        formula = normalize_text(row.get("方剂"))
        herbs_text = normalize_text(row.get("中药"))

        insert_structured_record(
            conn,
            source_id=source_id,
            row_index=index,
            disease=disease,
            syndrome=syndrome,
            symptoms_text=symptoms_text,
            tongue_pulse_text=tongue_pulse_text,
            therapy=therapy,
            formula=formula,
            herbs_text=herbs_text,
            raw_payload=row,
        )

    conn.commit()


def upsert_term_explanations(conn: sqlite3.Connection, explanations: dict[str, str]) -> None:
    now = utc_now()
    for term, explanation in explanations.items():
        clean_term = normalize_text(term)
        clean_explanation = normalize_text(explanation)
        if not clean_term or not clean_explanation:
            continue

        conn.execute(
            """
            INSERT INTO term_explanations(term, explanation, source, updated_at)
            VALUES (?, ?, 'api.py', ?)
            ON CONFLICT(term) DO UPDATE SET
                explanation = excluded.explanation,
                updated_at = excluded.updated_at
            """,
            (clean_term, clean_explanation, now),
        )

        existing = conn.execute(
            "SELECT id, entity_type FROM entities WHERE name = ? ORDER BY id LIMIT 1",
            (clean_term,),
        ).fetchone()
        if existing:
            conn.execute(
                """
                UPDATE entities
                SET description = ?, updated_at = ?
                WHERE name = ?
                """,
                (clean_explanation, now, clean_term),
            )
        else:
            upsert_entity(conn, clean_term, guess_entity_type(clean_term), clean_explanation)

    conn.commit()


def guess_entity_type(name: str) -> str:
    if name.endswith("证"):
        return "证型"
    if name.endswith(("汤", "丸", "散", "煎", "饮")):
        return "方剂"
    return "名词"


def init_database(
    rebuild: bool = False,
    explanations: dict[str, str] | None = None,
    import_case_excel_data: bool = True,
    conn: sqlite3.Connection | None = None,
    db_path: str | Path | None = None,
    allow_master_write: bool = False,
) -> Path:
    target_path = _resolve_db_path(db_path)
    with connection_scope(conn, db_path=target_path, allow_master_write=allow_master_write) as db:
        create_schema(db)
        if rebuild:
            reset_database(db)

        count = db.execute("SELECT COUNT(*) AS c FROM diagnosis_records").fetchone()["c"]
        if count == 0:
            import_csv_data(db)
            log_operation(db, "database.import_csv", {"path": str(CSV_PATH)})

        if import_case_excel_data:
            from .case_excel_importer import import_case_excel

            imported = import_case_excel(db, CASE_EXCEL_PATH, replace_existing=rebuild)
            if imported:
                log_operation(db, "database.import_case_excel", {"path": str(CASE_EXCEL_PATH), "count": imported})

        card_count = ensure_entity_card_descriptions(db)
        if card_count:
            log_operation(db, "database.ensure_entity_cards", {"count": card_count})

        if explanations:
            upsert_term_explanations(db, explanations)
            log_operation(db, "database.import_explanations", {"count": len(explanations)})

    return target_path


def search_entities(
    keyword: str,
    entity_type: str = "all",
    match_mode: str = "fuzzy",
    limit: int = 20,
    conn: sqlite3.Connection | None = None,
) -> list[dict[str, Any]]:
    clean_keyword = normalize_text(keyword)
    if not clean_keyword:
        return []

    canonical_symptoms = split_terms(normalize_symptoms_text(clean_keyword, limit=5))
    search_terms = []
    for term in [clean_keyword, *canonical_symptoms]:
        if term and term not in search_terms:
            search_terms.append(term)

    params: list[Any] = []
    where_parts = []
    if entity_type and entity_type != "all":
        where_parts.append("entity_type = ?")
        params.append(entity_type)

    alias_clause = ""
    alias_params: list[Any] = []
    if canonical_symptoms and (entity_type in ("all", "", None, "症状")):
        placeholders = ",".join("?" for _ in canonical_symptoms)
        alias_clause = f" OR (entity_type = '症状' AND name IN ({placeholders}))"
        alias_params.extend(canonical_symptoms)

    if match_mode == "exact":
        placeholders = ",".join("?" for _ in search_terms)
        where_parts.append(f"(name IN ({placeholders}){alias_clause})")
        params.extend(search_terms)
        params.extend(alias_params)
    else:
        where_parts.append(f"(name LIKE ? OR COALESCE(description, '') LIKE ?{alias_clause})")
        like = f"%{clean_keyword}%"
        params.extend([like, like])
        params.extend(alias_params)

    sql = f"""
        SELECT id, name, entity_type AS type, COALESCE(description, '') AS description
        FROM entities
        WHERE {' AND '.join(where_parts)}
        ORDER BY
            CASE
                WHEN name = ? THEN 0
                WHEN entity_type = '症状' AND name IN ({",".join("?" for _ in canonical_symptoms) or "NULL"}) THEN 1
                WHEN name LIKE ? THEN 2
                ELSE 3
            END,
            entity_type,
            name
        LIMIT ?
    """
    params.extend([clean_keyword, *canonical_symptoms, f"{clean_keyword}%", limit])

    with connection_scope(conn) as db:
        # // SCOPED: user isolation enforced
        rows = db.execute(sql, params).fetchall()
        results = []
        for row in rows:
            item = dict(row)
            detail = get_entity_detail(item["name"], conn=db)
            if detail:
                item["image_url"] = detail.get("image_url", "")
                item["image_source"] = detail.get("image_source", "")
            results.append(item)
        return results


def get_explanation(term: str, conn: sqlite3.Connection | None = None) -> str | None:
    with connection_scope(conn) as db:
        # // SCOPED: user isolation enforced
        row = db.execute(
            """
            SELECT explanation FROM term_explanations WHERE term = ?
            UNION ALL
            SELECT description FROM entities WHERE name = ? AND COALESCE(description, '') != ''
            LIMIT 1
            """,
            (term, term),
        ).fetchone()
    return row[0] if row else None


def get_entity_detail(name: str, conn: sqlite3.Connection | None = None) -> dict[str, Any] | None:
    clean_name = normalize_text(name)
    if not clean_name:
        return None
    canonical_symptoms = split_terms(normalize_symptoms_text(clean_name, limit=3))
    canonical_syndrome_name = canonical_syndrome(clean_name)
    candidate_names = [clean_name, *canonical_symptoms]
    if canonical_syndrome_name and canonical_syndrome_name != "待辨证":
        candidate_names.append(canonical_syndrome_name)
    candidate_names = list(dict.fromkeys(candidate_names))

    with connection_scope(conn) as db:
        placeholders = ",".join("?" for _ in candidate_names)
        # // SCOPED: user isolation enforced
        row = db.execute(
            f"""
            SELECT e.id, e.name, e.entity_type, COALESCE(e.description, '') AS description,
                   COALESCE(e.properties_json, '{{}}') AS properties_json,
                   COALESCE(te.explanation, '') AS term_explanation
            FROM entities e
            LEFT JOIN term_explanations te ON te.term = e.name
            WHERE e.name IN ({placeholders})
            ORDER BY
                CASE WHEN e.name = ? THEN 0 WHEN e.entity_type = '症状' THEN 1 ELSE 2 END,
                CASE e.entity_type
                    WHEN '疾病' THEN 1
                    WHEN '证型' THEN 2
                    WHEN '治法' THEN 3
                    WHEN '方剂' THEN 4
                    WHEN '中药' THEN 5
                    ELSE 9
                END
            LIMIT 1
            """,
            (*candidate_names, clean_name),
        ).fetchone()

        if not row:
            projected_detail = get_projected_entity_detail(clean_name, conn=db)
            if projected_detail:
                return projected_detail
            return None

        description = row["term_explanation"] or row["description"]
        if not description:
            description = build_entity_card_description(
                db,
                int(row["id"]),
                row["name"],
                row["entity_type"],
            )

    props = _json_loads(row["properties_json"])
    description = description or "暂无详细介绍。"
    return {
        "id": int(row["id"]),
        "name": row["name"],
        "type": row["entity_type"],
        "description": description,
        "image_url": props.get("image_url", ""),
        "image_source": props.get("image_source", ""),
        "image_page": props.get("image_page", ""),
        "source": props.get("source", "本地知识库"),
    }


def get_projected_entity_detail(name: str, conn: sqlite3.Connection | None = None) -> dict[str, Any] | None:
    from .graph_projection import build_projection

    clean_name = normalize_text(name)
    if not clean_name:
        return None
    projected_nodes, _ = build_projection(get_all_diagnosis_records(conn=conn))
    projected_syndrome = canonical_syndrome(clean_name)
    candidates = [clean_name, *split_terms(normalize_symptoms_text(clean_name, limit=3))]
    if projected_syndrome != "待辨证" or clean_name == "待辨证":
        candidates.append(projected_syndrome)
    candidates = [item for item in dict.fromkeys(candidates) if item]
    for key, node in projected_nodes.items():
        if node.name in candidates or clean_name in node.name:
            return {
                "id": 0,
                "name": node.name,
                "type": node.entity_type,
                "description": node.description or describe_node(node.entity_type, node.name),
                "image_url": "",
                "image_source": "",
                "image_page": "",
                "source": "证型中心聚合图谱",
            }
    return None


def ensure_entity_card_descriptions(conn: sqlite3.Connection) -> int:
    rows = conn.execute(
        """
        SELECT id, name, entity_type, properties_json
        FROM entities
        WHERE entity_type != '名词'
          AND (COALESCE(description, '') = '' OR entity_type = '症状')
        ORDER BY id
        """
    ).fetchall()

    updated = 0
    for row in rows:
        description = build_entity_card_description(conn, int(row["id"]), row["name"], row["entity_type"])
        if not description:
            continue
        props = _json_loads(row["properties_json"])
        props.setdefault("source", "本地结构化诊疗知识图谱")
        conn.execute(
            """
            UPDATE entities
            SET description = ?, properties_json = ?, updated_at = ?
            WHERE id = ?
            """,
            (description, _json_dumps(props), utc_now(), row["id"]),
        )
        updated += 1
    conn.commit()
    return updated


def build_entity_card_description(
    conn: sqlite3.Connection,
    entity_id: int,
    name: str,
    entity_type: str,
) -> str:
    record_ids = [
        int(row["source_record_id"])
        for row in conn.execute(
            """
            SELECT DISTINCT source_record_id
            FROM triples
            WHERE (subject_id = ? OR object_id = ?) AND source_record_id IS NOT NULL
            LIMIT 80
            """,
            (entity_id, entity_id),
        ).fetchall()
    ]
    relation_rows = conn.execute(
        """
        SELECT t.predicate, s.name AS subject_name, s.entity_type AS subject_type,
               o.name AS object_name, o.entity_type AS object_type
        FROM triples t
        JOIN entities s ON s.id = t.subject_id
        JOIN entities o ON o.id = t.object_id
        WHERE t.subject_id = ? OR t.object_id = ?
        LIMIT 80
        """,
        (entity_id, entity_id),
    ).fetchall()

    records: list[sqlite3.Row] = []
    if record_ids:
        placeholders = ",".join("?" for _ in record_ids)
        records = conn.execute(
            f"""
            SELECT disease, syndrome, symptoms_text, tongue_pulse_text, therapy, formula, herbs_text
            FROM diagnosis_records
            WHERE id IN ({placeholders})
            LIMIT 20
            """,
            record_ids,
        ).fetchall()

    context = {
        "疾病": top_values([row["disease"] for row in records], 4),
        "证型": top_values([row["syndrome"] for row in records], 4),
        "症状": top_values([item for row in records for item in split_terms(row["symptoms_text"])], 8),
        "舌脉": top_values([item for row in records for item in split_terms(row["tongue_pulse_text"])], 6),
        "治法": top_values([row["therapy"] for row in records], 4),
        "方剂": top_values([row["formula"] for row in records], 5),
        "中药": top_values([item for row in records for item in split_terms(row["herbs_text"])], 10),
    }

    relation_terms = top_values(
        [
            row["object_name"] if row["subject_name"] == name else row["subject_name"]
            for row in relation_rows
        ],
        8,
    )
    record_count = len(record_ids)

    if entity_type == "疾病":
        return join_card_sentences(
            f"“{name}”是本系统诊疗知识图谱中的疾病节点，来源于本地结构化诊疗数据。",
            describe_count(record_count),
            describe_terms("关联证型", context["证型"]),
            describe_terms("常见症状", context["症状"]),
            describe_terms("相关治法/方剂", context["治法"] + context["方剂"]),
        )
    if entity_type == "证型":
        return join_card_sentences(
            f"“{name}”是本系统诊疗知识图谱中的证型节点，用于连接疾病、症状、舌脉和治疗方案。",
            describe_count(record_count),
            describe_terms("关联疾病", context["疾病"]),
            describe_terms("症状表现", context["症状"]),
            describe_terms("舌脉特征", context["舌脉"]),
            describe_terms("治法和方剂", context["治法"] + context["方剂"]),
        )
    if entity_type == "症状":
        base_description = NORMALIZED_SYMPTOM_DESCRIPTIONS.get(
            name,
            f"“{name}”是从结构化病例中抽取并归并后的症状节点。",
        )
        return join_card_sentences(
            base_description,
            describe_count(record_count),
            describe_terms("常见关联疾病", context["疾病"]),
            describe_terms("常见关联证型", context["证型"]),
            describe_terms("相关方剂", context["方剂"]),
        )
    if entity_type == "舌脉":
        return join_card_sentences(
            f"“{name}”是从病例查体信息中抽取的舌脉节点。",
            describe_count(record_count),
            describe_terms("常见关联证型", context["证型"]),
            describe_terms("关联疾病", context["疾病"]),
            describe_terms("相关治法", context["治法"]),
        )
    if entity_type == "治法":
        return join_card_sentences(
            f"“{name}”是本系统诊疗知识图谱中的治法节点。",
            describe_count(record_count),
            describe_terms("常用于证型", context["证型"]),
            describe_terms("关联疾病", context["疾病"]),
            describe_terms("对应方剂", context["方剂"]),
        )
    if entity_type == "方剂":
        return join_card_sentences(
            f"“{name}”是本系统诊疗知识图谱中的方剂/临床处方节点。",
            describe_count(record_count),
            describe_terms("关联疾病", context["疾病"]),
            describe_terms("关联证型", context["证型"]),
            describe_terms("组成中药", context["中药"]),
        )
    if entity_type == "中药":
        return join_card_sentences(
            f"“{name}”是本系统诊疗知识图谱中的中药节点。",
            describe_count(record_count),
            describe_terms("出现于方剂/处方", context["方剂"]),
            describe_terms("关联疾病", context["疾病"]),
            describe_terms("关联证型", context["证型"]),
        )

    return join_card_sentences(
        f"“{name}”是本地知识图谱中的{entity_type}节点。",
        describe_count(record_count),
        describe_terms("关联节点", relation_terms),
    )


def top_values(values: Iterable[str], limit: int) -> list[str]:
    seen = set()
    result = []
    for value in values:
        clean = normalize_text(value)
        if not clean or clean in seen:
            continue
        seen.add(clean)
        result.append(clean)
        if len(result) >= limit:
            break
    return result


def describe_count(count: int) -> str:
    return f"当前关联 {count} 条诊疗记录。" if count else ""


def describe_terms(label: str, values: list[str]) -> str:
    if not values:
        return ""
    return f"{label}包括：{'、'.join(values)}。"


def join_card_sentences(*sentences: str) -> str:
    return "".join(sentence for sentence in sentences if sentence)


def update_entity_description(
    conn: sqlite3.Connection,
    name: str,
    entity_type: str,
    description: str,
    source: str = "本地知识增强",
) -> None:
    entity_id = upsert_entity(conn, name, entity_type, description, {"source": source})
    now = utc_now()
    conn.execute(
        """
        INSERT INTO term_explanations(term, explanation, source, updated_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(term) DO UPDATE SET
            explanation = excluded.explanation,
            source = excluded.source,
            updated_at = excluded.updated_at
        """,
        (name, description, source, now),
    )
    conn.execute(
        "UPDATE entities SET description = ?, updated_at = ? WHERE id = ?",
        (description, now, entity_id),
    )


def merge_entity_properties(
    conn: sqlite3.Connection,
    name: str,
    entity_type: str,
    properties: dict[str, Any],
) -> None:
    entity_id = upsert_entity(conn, name, entity_type)
    row = conn.execute(
        "SELECT properties_json FROM entities WHERE id = ?",
        (entity_id,),
    ).fetchone()
    merged = _json_loads(row["properties_json"] if row else "{}")
    merged.update({k: v for k, v in properties.items() if v})
    conn.execute(
        "UPDATE entities SET properties_json = ?, updated_at = ? WHERE id = ?",
        (_json_dumps(merged), utc_now(), entity_id),
    )


def apply_knowledge_enrichment(
    treatment_explanations: dict[str, str] | None = None,
    herb_images: dict[str, dict[str, Any]] | None = None,
    conn: sqlite3.Connection | None = None,
    db_path: str | Path | None = None,
    allow_master_write: bool = False,
) -> None:
    with connection_scope(conn, db_path=db_path, allow_master_write=allow_master_write) as db:
        for name, description in (treatment_explanations or {}).items():
            update_entity_description(db, name, "治法", description, "中医治法知识整理")

        if herb_images is not None:
            rows = db.execute(
                "SELECT id, properties_json FROM entities WHERE entity_type = ?",
                ("中药",),
            ).fetchall()
            for row in rows:
                props = _json_loads(row["properties_json"])
                for key in ("image_url", "image_source", "image_page"):
                    props.pop(key, None)
                db.execute(
                    "UPDATE entities SET properties_json = ?, updated_at = ? WHERE id = ?",
                    (_json_dumps(props), utc_now(), row["id"]),
                )

        for herb, info in (herb_images or {}).items():
            image_url = info.get("image_url") or info.get("path") or ""
            if not image_url:
                continue
            merge_entity_properties(
                db,
                herb,
                "中药",
                {
                    "image_url": image_url,
                    "image_source": info.get("source_url", ""),
                    "image_page": info.get("page_title", ""),
                    "source": "Wikimedia Commons / Wikipedia",
                },
            )

        log_operation(
            db,
            "database.apply_knowledge_enrichment",
            {
                "treatments": len(treatment_explanations or {}),
                "herb_images": len(herb_images or {}),
            },
            commit=False,
        )
        db.commit()


def get_all_diagnosis_records(conn: sqlite3.Connection | None = None) -> list[dict[str, Any]]:
    with connection_scope(conn) as db:
        # // SCOPED: user isolation enforced
        rows = db.execute(
            """
            SELECT dr.id, dr.disease, dr.syndrome, dr.symptoms_text, dr.tongue_pulse_text,
                   dr.therapy, dr.formula, dr.herbs_text,
                   COALESCE(ks.source_type, '') AS source_type
            FROM diagnosis_records dr
            LEFT JOIN knowledge_sources ks ON ks.id = dr.source_id
            ORDER BY dr.disease, dr.syndrome, dr.id
            """
        ).fetchall()
    return [dict(row) for row in rows]


def list_symptoms(limit: int = 300, conn: sqlite3.Connection | None = None) -> list[str]:
    with connection_scope(conn) as db:
        # // SCOPED: user isolation enforced
        rows = db.execute(
            """
            SELECT name FROM entities
            WHERE entity_type = '症状'
            ORDER BY length(name), name
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [row["name"] for row in rows]


def get_database_stats(conn: sqlite3.Connection | None = None) -> dict[str, int]:
    with connection_scope(conn) as db:
        # // SCOPED: user isolation enforced
        entity_count = db.execute("SELECT COUNT(*) AS c FROM entities").fetchone()["c"]
        triple_count = db.execute("SELECT COUNT(*) AS c FROM triples").fetchone()["c"]
        record_count = db.execute("SELECT COUNT(*) AS c FROM diagnosis_records").fetchone()["c"]
        favorite_count = db.execute("SELECT COUNT(*) AS c FROM favorites").fetchone()["c"]
    return {
        "entities": int(entity_count),
        "triples": int(triple_count),
        "records": int(record_count),
        "favorites": int(favorite_count),
    }


def get_graph_data(
    limit: int | None = None,
    conn: sqlite3.Connection | None = None,
) -> dict[str, list[dict[str, Any]]]:
    return get_compact_graph_data(limit=limit, conn=conn)


def get_compact_graph_data(
    limit: int | None = None,
    focus_name: str | None = None,
    depth: int = 2,
    conn: sqlite3.Connection | None = None,
) -> dict[str, list[dict[str, Any]]]:
    from .graph_projection import build_projection

    records = get_all_diagnosis_records(conn=conn)
    projected_nodes, projected_edges = build_projection(records)
    node_keys = set(projected_nodes)

    clean_focus = normalize_text(focus_name)
    if clean_focus:
        matches = {
            key
            for key, node in projected_nodes.items()
            if node.name == clean_focus or clean_focus in node.name
        }
        if not matches:
            detail = get_entity_detail(clean_focus, conn=conn)
            if detail:
                mapped_name = normalize_text(detail.get("name"))
                matches = {
                    key
                    for key, node in projected_nodes.items()
                    if node.name == mapped_name or mapped_name in node.name
                }
        if not matches:
            return {"nodes": [], "links": []}

        node_keys = set(matches)
        frontier = set(matches)
        for _ in range(max(depth, 1)):
            next_keys = set()
            for edge in projected_edges:
                if edge.source in frontier:
                    next_keys.add(edge.target)
                if edge.target in frontier:
                    next_keys.add(edge.source)
            frontier = next_keys - node_keys
            node_keys.update(next_keys)
            if not frontier:
                break

    ordered_keys = sorted(node_keys, key=lambda key: (ENTITY_ORDER.index(key[0]) if key[0] in ENTITY_ORDER else 99, key[1]))
    if limit is not None:
        ordered_keys = ordered_keys[:limit]
        node_keys = set(ordered_keys)

    node_id = {key: index + 1 for index, key in enumerate(ordered_keys)}
    nodes = [
        {
            "id": node_id[key],
            "name": projected_nodes[key].name,
            "category": projected_nodes[key].entity_type,
            "label": projected_nodes[key].entity_type,
            "description": projected_nodes[key].description,
        }
        for key in ordered_keys
    ]
    links = [
        {
            "source": node_id[edge.source],
            "target": node_id[edge.target],
            "name": edge.predicate,
            "value": edge.weight,
        }
        for edge in projected_edges
        if edge.source in node_keys and edge.target in node_keys
    ]
    return {"nodes": nodes, "links": links}


def filter_graph_by_name(
    name: str,
    depth: int = 3,
    conn: sqlite3.Connection | None = None,
) -> dict[str, list[dict[str, Any]]]:
    return get_compact_graph_data(focus_name=name, depth=depth, conn=conn)


def save_qa_session(
    user_description: str,
    symptoms: Iterable[str],
    tongue_pulse: str,
    answer: dict[str, Any],
    llm_used: bool,
    conn: sqlite3.Connection | None = None,
) -> int:
    with connection_scope(conn) as db:
        # // SCOPED: user isolation enforced
        session_id = db.execute(
            """
            INSERT INTO qa_sessions(user_description, symptoms_json, tongue_pulse, llm_used, answer_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                normalize_text(user_description),
                _json_dumps(list(symptoms)),
                normalize_text(tongue_pulse),
                1 if llm_used else 0,
                _json_dumps(answer),
                utc_now(),
            ),
        ).lastrowid
        log_operation(db, "qa.create", {"session_id": session_id}, commit=False)
        db.commit()
    return int(session_id)


def get_qa_session(session_id: int, conn: sqlite3.Connection | None = None) -> dict[str, Any] | None:
    with connection_scope(conn) as db:
        # // SCOPED: user isolation enforced
        row = db.execute("SELECT * FROM qa_sessions WHERE id = ?", (session_id,)).fetchone()
    if not row:
        return None
    data = dict(row)
    data["symptoms"] = json.loads(data.pop("symptoms_json") or "[]")
    data["answer"] = json.loads(data.pop("answer_json") or "{}")
    return data


def add_favorite_from_summary(
    user_description: str,
    reasoning_result: str,
    medication_advice: str,
    lifestyle_advice: str,
    summary: dict[str, Any],
    qa_session_id: int | None = None,
    conn: sqlite3.Connection | None = None,
) -> int:
    with connection_scope(conn) as db:
        # // SCOPED: user isolation enforced
        favorite_id = db.execute(
            """
            INSERT INTO favorites(
                qa_session_id, user_description, reasoning_result, medication_advice,
                lifestyle_advice, summary_json, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                qa_session_id,
                normalize_text(user_description),
                normalize_text(reasoning_result),
                normalize_text(medication_advice),
                normalize_text(lifestyle_advice),
                _json_dumps(summary),
                utc_now(),
            ),
        ).lastrowid
        log_operation(db, "favorite.create", {"favorite_id": favorite_id}, commit=False)
        db.commit()
    return int(favorite_id)


def list_favorites(conn: sqlite3.Connection | None = None) -> list[dict[str, Any]]:
    with connection_scope(conn) as db:
        # // SCOPED: user isolation enforced
        rows = db.execute(
            """
            SELECT id, qa_session_id, user_description, reasoning_result,
                   medication_advice, lifestyle_advice, summary_json, created_at
            FROM favorites
            ORDER BY id DESC
            """
        ).fetchall()
    favorites = []
    for row in rows:
        item = dict(row)
        item["summary"] = json.loads(item.pop("summary_json") or "{}")
        favorites.append(item)
    return favorites


def delete_favorite(favorite_id: int, conn: sqlite3.Connection | None = None) -> bool:
    with connection_scope(conn) as db:
        # // SCOPED: user isolation enforced
        cur = db.execute("DELETE FROM favorites WHERE id = ?", (favorite_id,))
        deleted = cur.rowcount > 0
        if deleted:
            log_operation(db, "favorite.delete", {"favorite_id": favorite_id}, commit=False)
        db.commit()
    return deleted


def log_operation(
    conn: sqlite3.Connection,
    action: str,
    detail: dict[str, Any] | None = None,
    commit: bool = True,
) -> None:
    conn.execute(
        "INSERT INTO operation_logs(action, detail_json, created_at) VALUES (?, ?, ?)",
        (action, _json_dumps(detail or {}), utc_now()),
    )
    if commit:
        conn.commit()
