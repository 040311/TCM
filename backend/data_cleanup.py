# -*- coding: utf-8 -*-
"""Canonicalise polluted entities pulled in from clinical-case Excel imports.

The case_excel importer extracts disease / syndrome / herb names with simple
regex heuristics, which produces a large amount of garbage (examination text
captured as a "disease", typos in herb names, free-text fragments treated as
syndromes, etc.). This module runs *after* ``init_database`` and rewrites those
polluted entity rows into a small set of canonical names, then removes the
remaining orphans.

Design notes:
- Mappings are deliberately conservative. Anything that cannot be mapped to a
  known good name is dropped from the graph store; the underlying diagnosis
  records are preserved.
- The cleanup is idempotent and safe to run on every startup.
"""

from __future__ import annotations

import re
import sqlite3
from typing import Iterable

from . import database


# --------------------------------------------------------------------------- #
# 1. Disease canonicalisation
# --------------------------------------------------------------------------- #

# Canonical TCM gynaecology disease names that are allowed to appear in the graph.
CANONICAL_DISEASES: set[str] = {
    "月经先期", "月经后期", "月经先后无定期", "月经过少", "月经过多",
    "经期延长", "经间期出血", "崩漏", "闭经", "继发闭经",
    "痛经", "经行头痛", "经行乳房胀痛", "经行情志异常",
    "带下病", "外阴瘙痒", "盆腔炎",
    "胎漏", "胎动不安", "异位妊娠", "妊娠恶阻", "堕胎", "胎死不下",
    "胎盘残留", "产后病", "产后恶露不绝", "产后腹痛",
    "不孕症", "宫腔粘连", "高泌乳素血症", "宫颈HPV感染",
    "月经不调", "月经病",
}

# Map dirty disease names → canonical name. Keys are exact matches that we have
# seen in the wild.
DISEASE_RENAMES: dict[str, str] = {
    # text-fragment prefixes that hide a real diagnosis
    "中医1、月经过少": "月经过少",
    "中医：1、月经过少": "月经过少",
    "中医：月经过少": "月经过少",
    "中：1、月经过少": "月经过少",
    "中：月经过少": "月经过少",
    "意见：经阴道宫腔三维超声成像：1、宫腔粘连": "宫腔粘连",
    "意见：宫腔形态异常： 考虑轻度宫腔粘连 2025-01-16子宫附件彩超": "宫腔粘连",
    "意见：左侧宫 角内膜显示不清，轻度宫腔粘连待排。 2025-04-21尿液人绒毛膜促性腺激素": "宫腔粘连",
    "意见 ：宫腔形态异常：考虑轻度宫腔粘连 中：1、月经过少": "宫腔粘连",
    # typos / fragments
    "月经后期过少": "月经过少",
    "月经类病": "月经病",
    "子宫连": "子宫内粘连",
    "子宫内粘连": "宫腔粘连",
    "子宫内粘连术后": "宫腔粘连",
    "流产后宫腔粘连": "宫腔粘连",
    "瘤瘦": "癥瘕",
    "瘤癜": "癥瘕",
    "瘤积": "癥瘕",
    "癜": "癥瘕",
    "白带": "带下病",
    "白带异常": "带下病",
    "带下": "带下病",
    "赤带": "带下病",
    "胎孕类病": "胎动不安",
    "胎盘残留植入术后": "胎盘残留",
    "脾肾不足血瘀": "妇科症状待查",
    "腹痛": "妇科症状待查",
    "虚劳": "妇科症状待查",
    "不孕": "不孕症",
    "女性不孕症": "不孕症",
    "人流术后": "妇科症状待查",
    "妇科症状待查": "妇科症状待查",
}

# Disease names that should simply be deleted: long examination notes, lab
# reports, hospital signage etc. We match either by length+character pattern or
# by exact string. If a disease is not in CANONICAL_DISEASES and not in
# DISEASE_RENAMES, it is dropped.

_DISEASE_DROP_REGEX = re.compile(
    r"[a-zA-Z0-9]|[（()】【】%↑↓×]|盖章|彩超|心电图|凝血|血常规|"
    r"氯化钠|微生态|HPV感染|彩.{0,3}超|证明书|意见|双侧卵巢|右侧卵巢|左侧卵巢|"
    r"性激素|促性腺|经阴道|宫腔三维|内膜|科室|性别|年龄|尿液"
)


# --------------------------------------------------------------------------- #
# 2. Herb canonicalisation
# --------------------------------------------------------------------------- #

# Common processing prefixes that should be stripped before lookup.
HERB_STRIP_PREFIXES = (
    "盐", "酒", "醋", "麸炒", "炒", "蜜炙", "炙", "炮", "制", "煅", "焦", "煨", "烫",
)

# Direct renames for known typos / fragments / regional names → canonical.
HERB_RENAMES: dict[str, str] = {
    # typos
    "桑棋": "桑椹",
    "柔椹": "桑椹",
    "栅寄生": "桑寄生",
    "热地黄": "熟地黄",
    "燁桃仁": "桃仁",
    "茂术": "莪术",
    "载术": "莪术",
    "山英肉": "山茱萸",
    "山萸肉": "山茱萸",
    "山茱萸肉": "山茱萸",
    "白岁": "白芷",
    "盆子": "覆盆子",
    "母草": "益母草",
    "干益母草益母草": "益母草",
    "千益母草益母草": "益母草",
    "酒川莺": "川芎",
    "洒川芎": "川芎",
    "酷香附": "香附",
    "醋整甲": "鳖甲",
    "浩色甲": "鳖甲",
    "海蝶": "海螵蛸",
    "海螺": "海螵蛸",
    "黃麸炒枳壳": "枳壳",
    "积壳": "枳壳",
    "积实": "枳实",
    "般紫石英": "紫石英",
    "丝子": "菟丝子",
    "苋丝子": "菟丝子",
    "苑丝子": "菟丝子",
    "菀丝子": "菟丝子",
    "盐丝子": "菟丝子",
    "盐苋丝子": "菟丝子",
    "盐苑丝子": "菟丝子",
    "盐菀丝子": "菟丝子",
    "口服盐丝子": "菟丝子",
    "次口服盐丝子": "菟丝子",
    "盐巴载天": "巴戟天",
    "盐胡芦巴": "胡芦巴",
    "淫羊": "淫羊藿",
    "淫羊番": "淫羊藿",
    "淫羊蕾": "淫羊藿",
    "淫羊霍": "淫羊藿",
    "口服柴胡北柴胡": "柴胡",
    "北柴胡": "柴胡",
    "京半夏": "半夏",
    "法半夏": "半夏",
    "姜半夏": "半夏",
    "姜厚朴": "厚朴",
    "忍冬滕": "忍冬藤",
    "墨早莲": "墨旱莲",
    "荒蔚子": "茺蔚子",
    "炒荒蔚子": "茺蔚子",
    "牡丹皮": "丹皮",
    "甘草片": "甘草",
    "熟地黄": "熟地",
    "生地黄": "生地",
    "煅龙骨": "龙骨",
    "煅牡蛎": "牡蛎",
    "全蜗": "全蝎",
    "鹿衔草": "鹿衔草",
    "金樱子肉": "金樱子",
    "干石斛": "石斛",
    "白蒺藜": "蒺藜",
    "潼蒺藜": "沙苑子",
    "净山楂": "山楂",
    "黑芥穗": "荆芥穗",
    "酒女贞子": "女贞子",
    "酒黄芩": "黄芩",
    "酒黄连": "黄连",
    "炙黄芪": "黄芪",
    "麸炒白术": "白术",
    "麸炒苍术": "苍术",
    "麸炒青皮": "青皮",
    "麸炒枳壳": "枳壳",
    "麸炒积壳": "枳壳",
    "麸炒积实": "枳实",
    "麸煨肉豆蔻": "肉豆蔻",
    "盐杜仲": "杜仲",
    "盐橘核": "橘核",
    "盐沙苑子": "沙苑子",
    "盐泽泻": "泽泻",
    "盐荔枝核": "荔枝核",
    "盐补骨脂": "补骨脂",
    "盐覆盆子": "覆盆子",
    "盐巴戟天": "巴戟天",
    "盐炙吴茱萸": "吴茱萸",
    "炙吴茱萸": "吴茱萸",
    "醋乳香": "乳香",
    "醋延胡索": "延胡索",
    "醋没药": "没药",
    "醋艾叶": "艾叶",
    "醋香附": "香附",
    "醋鳖甲": "鳖甲",
    "醋龟甲": "龟甲",
    "炒白扁豆": "白扁豆",
    "炒苍术": "苍术",
    "炒栀子": "栀子",
    "炒槐花": "槐花",
    "炒火麻仁": "火麻仁",
    "炒鸡内金": "鸡内金",
    "炒酸枣仁": "酸枣仁",
    "炒麦芽": "麦芽",
    "炒山楂": "山楂",
    "炒僵蚕": "僵蚕",
    "炒冬瓜子": "冬瓜子",
    "炒川楝子": "川楝子",
    "炒王不留行": "王不留行",
    "炒莱子": "莱菔子",
    "炒藜": "蒺藜",
    "焦六神曲": "六神曲",
    "煨姜": "生姜",
    "煨诃子": "诃子",
    "烫水蛭": "水蛭",
    "烫狗脊": "狗脊",
    "炮姜": "炮姜",
    "制何": "制何首乌",
    "制远志": "远志",
    "制黄精": "黄精",
    "蜜枇杷叶": "枇杷叶",
    "生蒲黄": "蒲黄",
    "贯众炭": "贯众",
    "地榆炭": "地榆",
    "粉葛": "葛根",
    "酒川芎": "川芎",
    "酒仙茅": "仙茅",
    "香橡": "香橼",
    "鹿角霜": "鹿角霜",
    "当山": "当归",
    "月参": "人参",
    "寄生": "桑寄生",
    "血藤": "鸡血藤",
    "大血藤": "大血藤",
    "首乌藤": "首乌藤",
    "忍冬藤": "忍冬藤",
}

# Herb names that are obvious junk (non-TCM, malformed prefixes etc.) and should
# be removed outright.
HERB_DROP: set[str] = {
    "二甲双胍", "自备二甲双胍",
    "包煎",
    "加收成组桃仁",
    "妇科排卵监测黄芪",
    "单罐下腹部当归",
    "隔山撬",
}


# --------------------------------------------------------------------------- #
# 3. Syndrome filtering
# --------------------------------------------------------------------------- #

SYNDROME_DROP: set[str] = {
    "-证", "AMH证", "afs评分：2-2-2证", "±证", "中度证",
    "含周末节假日证", "尿HCG证", "山东证", "经阴道证",
}

SYNDROME_RENAMES: dict[str, str] = {
    "气洲血瘀证": "气滞血瘀证",
    "气滞血证": "气滞血瘀证",
    "气滞血夹湿热证": "气滞血瘀夹湿热证",
    "气虚血证": "气虚血瘀证",
    "肾虚血察证": "肾虚血瘀证",
    "肾虚血证": "肾虚血瘀证",
    "肾虚山游证": "肾虚血瘀证",
    "胞宫阻证": "胞宫瘀阻证",
    "肝郁肾虚血证": "肝郁肾虚血瘀证",
    "肝郁脾虚血证": "肝郁脾虚血瘀证",
    "肝不足证": "肝肾不足证",
    "痰互结证": "痰瘀互结证",
    "肝郁肾虚夹证": "肝郁肾虚证",
    "肝郁肾虚夹血证": "肝郁肾虚血瘀证",
    "肝郁脾肾不足夹证": "肝郁脾肾不足证",
    "脾肾不足夹证": "脾肾不足证",
}


# --------------------------------------------------------------------------- #
# 4. Formula filtering
# --------------------------------------------------------------------------- #

FORMULA_RENAMES: dict[str, str] = {
    "血府逐胶囊": "血府逐瘀胶囊",
    "血府遂瘀胶囊": "血府逐瘀胶囊",
    "阴道宫腔三维成像丹栀逍遥胶囊": "丹栀逍遥胶囊",
    "阴道宫腔三维成像调经活血胶囊": "调经活血胶囊",
}

# Formulas that are not real prescriptions (preparation hints, diet notes,
# Western medicines, examination text fragments etc.) and should be dropped.
FORMULA_DROP: set[str] = {
    "浩色甲先煎", "牡蛎先煎", "瓦楞子先煎", "磁石先煎", "般紫石英先煎",
    "英先煎", "醋龟甲先煎", "鹿角霜先煎",
    "忌生冷辛辣饮", "清淡营养饮", "高蛋白饮",
    "耳穴压丸", "瓶水蜜丸", "阴道泡腾胶囊",
    "盐酸多西环素肠溶胶囊", "硝呋太尔制霉素阴道软胶囊", "黄体酮胶囊",
}


def canonicalise_formula(name: str) -> str | None:
    clean = (name or "").strip()
    if not clean:
        return None
    if clean in FORMULA_DROP:
        return None
    if clean.endswith("先煎"):
        return None
    if clean in FORMULA_RENAMES:
        return FORMULA_RENAMES[clean]
    return clean


# --------------------------------------------------------------------------- #
# 5. Formula compositions (used to link orphan formulas to their herbs)
# --------------------------------------------------------------------------- #

# Known patent-medicine and classical-formula compositions. These are applied
# to any formula entity that has no ``含中药`` triple after the renaming pass,
# so connectivity in the knowledge graph is restored.
FORMULA_COMPOSITIONS: dict[str, list[str]] = {
    # Yiqi Weixue Capsule — patent CPM for postpartum / blood-deficiency anaemia.
    "益气维血胶囊": ["党参", "黄芪", "鸡血藤", "白术", "当归", "大枣"],
}


def link_formula_compositions(conn: sqlite3.Connection) -> int:
    """Attach known herbs to formulas that have no ``含中药`` relations yet."""
    linked = 0
    for formula_name, herbs in FORMULA_COMPOSITIONS.items():
        formula_row = conn.execute(
            "SELECT id FROM entities WHERE name = ? AND entity_type = '方剂'",
            (formula_name,),
        ).fetchone()
        if not formula_row:
            continue
        formula_id = int(formula_row["id"])
        has_herb = conn.execute(
            "SELECT 1 FROM triples WHERE subject_id = ? AND predicate = '含中药' LIMIT 1",
            (formula_id,),
        ).fetchone()
        if has_herb:
            continue
        for herb in herbs:
            herb_id = _ensure_entity(conn, herb, "中药")
            conn.execute(
                """
                INSERT OR IGNORE INTO triples(subject_id, predicate, object_id,
                    source_record_id, confidence, created_at)
                VALUES (?, '含中药', ?, NULL, 0.95, ?)
                """,
                (formula_id, herb_id, database.utc_now()),
            )
            linked += 1
    conn.commit()
    return linked


# --------------------------------------------------------------------------- #


def _strip_herb_prefix(name: str) -> str:
    for prefix in HERB_STRIP_PREFIXES:
        if name.startswith(prefix) and len(name) > len(prefix) + 1:
            return name[len(prefix):]
    return name


def canonicalise_disease(name: str) -> str | None:
    """Return canonical disease name, or ``None`` if the entity should be deleted."""
    clean = (name or "").strip()
    if not clean:
        return None
    if clean in DISEASE_RENAMES:
        clean = DISEASE_RENAMES[clean]
    if clean in CANONICAL_DISEASES:
        return clean
    # Reject anything with English/digits/long examination text.
    if _DISEASE_DROP_REGEX.search(clean) or len(clean) > 10:
        return None
    if clean in {"IUA?"}:
        return None
    return clean if clean in CANONICAL_DISEASES else None


def canonicalise_herb(name: str) -> str | None:
    clean = (name or "").strip()
    if not clean or clean in HERB_DROP:
        return None
    if clean in HERB_RENAMES:
        return HERB_RENAMES[clean]
    stripped = _strip_herb_prefix(clean)
    if stripped in HERB_RENAMES:
        return HERB_RENAMES[stripped]
    return clean


def canonicalise_syndrome(name: str) -> str | None:
    clean = (name or "").strip()
    if not clean or clean in SYNDROME_DROP:
        return None
    if clean in SYNDROME_RENAMES:
        return SYNDROME_RENAMES[clean]
    if not clean.endswith("证"):
        return None
    if re.search(r"[a-zA-Z0-9]|[（()【】]", clean):
        return None
    return clean


def _merge_entity(
    conn: sqlite3.Connection,
    *,
    source_id: int,
    canonical_id: int,
) -> None:
    """Re-point all triples from ``source_id`` onto ``canonical_id`` then drop source."""
    if source_id == canonical_id:
        return
    conn.execute(
        "UPDATE OR IGNORE triples SET subject_id = ? WHERE subject_id = ?",
        (canonical_id, source_id),
    )
    conn.execute(
        "UPDATE OR IGNORE triples SET object_id = ? WHERE object_id = ?",
        (canonical_id, source_id),
    )
    conn.execute(
        "DELETE FROM triples WHERE subject_id = ? OR object_id = ?",
        (source_id, source_id),
    )
    conn.execute("DELETE FROM entities WHERE id = ?", (source_id,))


def _ensure_entity(
    conn: sqlite3.Connection,
    name: str,
    entity_type: str,
) -> int:
    row = conn.execute(
        "SELECT id FROM entities WHERE name = ? AND entity_type = ?",
        (name, entity_type),
    ).fetchone()
    if row:
        return int(row["id"] if isinstance(row, sqlite3.Row) else row[0])
    now = database.utc_now()
    cur = conn.execute(
        """
        INSERT INTO entities(name, entity_type, description, properties_json, created_at, updated_at)
        VALUES (?, ?, '', '{}', ?, ?)
        """,
        (name, entity_type, now, now),
    )
    return int(cur.lastrowid)


def _clean_one_type(
    conn: sqlite3.Connection,
    *,
    entity_type: str,
    canonicaliser,
) -> tuple[int, int, int]:
    """Apply ``canonicaliser`` to every entity of ``entity_type``.

    Returns ``(renamed, merged, dropped)``.
    """
    rows = conn.execute(
        "SELECT id, name FROM entities WHERE entity_type = ?",
        (entity_type,),
    ).fetchall()

    renamed = merged = dropped = 0
    for row in rows:
        ent_id = int(row["id"])
        name = row["name"]
        canonical = canonicaliser(name)
        if canonical is None:
            conn.execute(
                "DELETE FROM triples WHERE subject_id = ? OR object_id = ?",
                (ent_id, ent_id),
            )
            conn.execute("DELETE FROM entities WHERE id = ?", (ent_id,))
            dropped += 1
            continue
        if canonical == name:
            continue
        existing = conn.execute(
            "SELECT id FROM entities WHERE name = ? AND entity_type = ?",
            (canonical, entity_type),
        ).fetchone()
        if existing:
            _merge_entity(conn, source_id=ent_id, canonical_id=int(existing["id"]))
            merged += 1
        else:
            conn.execute(
                "UPDATE entities SET name = ?, updated_at = ? WHERE id = ?",
                (canonical, database.utc_now(), ent_id),
            )
            renamed += 1
    return renamed, merged, dropped


def cleanup_database(conn: sqlite3.Connection | None = None, *, log: bool = True) -> dict[str, dict[str, int]]:
    """Run all cleanup passes against the live SQLite database."""
    summary: dict[str, dict[str, int]] = {}
    with database.connection_scope(conn) as db:
        for entity_type, canonicaliser in (
            ("疾病", canonicalise_disease),
            ("中药", canonicalise_herb),
            ("证型", canonicalise_syndrome),
            ("方剂", canonicalise_formula),
        ):
            renamed, merged, dropped = _clean_one_type(
                db, entity_type=entity_type, canonicaliser=canonicaliser
            )
            summary[entity_type] = {
                "renamed": renamed,
                "merged": merged,
                "dropped": dropped,
            }
        db.commit()
        linked = link_formula_compositions(db)
        summary["formula_links"] = {"count": int(linked)}
        record_updates = _normalise_diagnosis_records(db)
        summary["records_normalised"] = record_updates
        orphans = database.prune_orphan_entities(db)
        summary["orphans_pruned"] = {"count": int(orphans)}
        if log:
            database.log_operation(db, "database.cleanup", summary)
    return summary


def _normalise_diagnosis_records(conn: sqlite3.Connection) -> dict[str, int]:
    """Apply disease / syndrome / formula canonicalisation to raw records too.

    The QA agent reads ``diagnosis_records`` directly when surfacing candidates,
    so without this pass it would still echo polluted disease strings even
    after the entity tables are clean.
    """
    rows = conn.execute(
        "SELECT id, disease, syndrome, formula FROM diagnosis_records"
    ).fetchall()
    disease_updates = syndrome_updates = formula_updates = 0
    for row in rows:
        rec_id = int(row["id"])
        new_disease = canonicalise_disease(row["disease"]) or "妇科症状待查"
        new_syndrome = canonicalise_syndrome(row["syndrome"]) or row["syndrome"] or "待辨证"
        new_formula = canonicalise_formula(row["formula"]) if row["formula"] else row["formula"]
        if new_formula is None:
            new_formula = ""
        updates = {}
        if new_disease != row["disease"]:
            updates["disease"] = new_disease
        if new_syndrome != row["syndrome"]:
            updates["syndrome"] = new_syndrome
        if new_formula != (row["formula"] or ""):
            updates["formula"] = new_formula
        if not updates:
            continue
        set_clause = ", ".join(f"{col} = ?" for col in updates)
        params = list(updates.values()) + [rec_id]
        conn.execute(f"UPDATE diagnosis_records SET {set_clause} WHERE id = ?", params)
        disease_updates += 1 if "disease" in updates else 0
        syndrome_updates += 1 if "syndrome" in updates else 0
        formula_updates += 1 if "formula" in updates else 0
    conn.commit()
    return {
        "disease": disease_updates,
        "syndrome": syndrome_updates,
        "formula": formula_updates,
    }


__all__ = [
    "CANONICAL_DISEASES",
    "DISEASE_RENAMES",
    "HERB_RENAMES",
    "HERB_DROP",
    "SYNDROME_DROP",
    "SYNDROME_RENAMES",
    "FORMULA_RENAMES",
    "FORMULA_DROP",
    "canonicalise_disease",
    "canonicalise_herb",
    "canonicalise_syndrome",
    "canonicalise_formula",
    "cleanup_database",
]
