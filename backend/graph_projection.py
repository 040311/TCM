# -*- coding: utf-8 -*-
"""Build a compact syndrome-centered graph projection for visualization."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Iterable, Mapping

from .symptom_normalizer import normalize_symptoms_text

UNKNOWN_DISEASE = "妇科症状待查"


@dataclass(frozen=True)
class GraphNode:
    name: str
    entity_type: str
    description: str


@dataclass(frozen=True)
class GraphEdge:
    source: tuple[str, str]
    predicate: str
    target: tuple[str, str]
    weight: int


DISEASE_KEYWORDS = [
    ("月经不调", ["月经不调", "月经先后无定", "月经紊乱"]),
    ("月经过少", ["月经过少", "月经稀少", "经量少", "月经量少"]),
    ("月经后期", ["月经后期", "周期延后", "月经稀发"]),
    ("月经先期", ["月经先期", "月经提前"]),
    ("经期延长", ["经期延长"]),
    ("闭经", ["闭经", "停经"]),
    ("痛经", ["痛经"]),
    ("崩漏", ["崩漏", "异常出血"]),
    ("胎动不安", ["胎动不安"]),
    ("胎漏", ["胎漏"]),
    ("带下病", ["带下病", "带下", "白带异常", "白带增多"]),
    ("外阴瘙痒", ["外阴瘙痒", "阴痒"]),
    ("不孕症", ["不孕", "备孕"]),
    ("宫腔粘连", ["宫腔粘连", "子宫内粘连"]),
    ("盆腔炎", ["盆腔炎"]),
    ("妊娠恶阻", ["妊娠恶阻", "恶阻"]),
    ("多囊卵巢综合征", ["多囊卵巢"]),
    ("子宫内膜息肉", ["内膜息肉"]),
    ("异位妊娠", ["异位妊娠"]),
    ("卵巢囊肿", ["卵巢囊肿"]),
    ("宫颈HPV感染", ["宫颈HPV感染", "HPV感染"]),
    ("高泌乳素血症", ["高泌乳素血症", "泌乳素血症"]),
]

HERB_ALIASES = {
    "盐丝子": "菟丝子",
    "丝子": "菟丝子",
    "菀丝子": "菟丝子",
    "次口服盐丝子": "菟丝子",
    "积壳": "枳壳",
    "酒川芎": "川芎",
    "酒女贞子": "女贞子",
    "麸炒白术": "白术",
    "炙甘草": "甘草",
    "炙黄芪": "黄芪",
    "盐杜仲": "杜仲",
    "盐巴戟天": "巴戟天",
    "盐泽泻": "泽泻",
    "干益母草益母草": "益母草",
    "寄生": "桑寄生",
    "粉葛": "葛根",
    "炒藜": "蒺藜",
    "荒蔚子": "茺蔚子",
    "净山楂": "山楂",
    "醋香附": "香附",
    "炒栀子": "栀子",
}

HERB_PREFIXES = ["麸炒", "蜜炙", "盐", "酒", "醋", "炒", "炙", "制", "煅", "焦", "干", "净"]

FORMULA_ALIASES = {
    "血府逐胶囊": "血府逐瘀方",
    "血府遂瘀胶囊": "血府逐瘀方",
    "血府逐瘀胶囊": "血府逐瘀方",
    "血府逐瘀丸": "血府逐瘀方",
    "丹栀逍遥胶囊": "丹栀逍遥方",
    "调经活血胶囊": "调经活血方",
    "坤泰胶囊": "坤泰方",
    "还少胶囊": "还少方",
}

FORMULA_NOISE = [
    "黄体酮",
    "盐酸",
    "多西环素",
    "耳穴",
    "泡腾",
    "硝呋太尔",
    "高蛋白",
    "清淡",
    "忌生冷",
    "检查",
    "三维成像",
    "先煎",
]

THERAPY_RULES = [
    ("补肾益精", ["补肾", "益肾", "滋肾", "固肾", "温肾", "肾"]),
    ("滋补肝肾", ["肝肾", "滋补肝肾"]),
    ("疏肝解郁", ["疏肝", "解郁", "肝郁", "理气"]),
    ("活血化瘀", ["活血", "化瘀", "血瘀", "瘀"]),
    ("益气养血", ["益气", "养血", "补气", "气血"]),
    ("健脾化湿", ["健脾", "化湿", "脾", "湿"]),
    ("清热凉血", ["清热", "凉血", "血热", "热"]),
    ("温经散寒", ["温经", "散寒", "寒"]),
    ("化痰散结", ["化痰", "痰"]),
    ("安胎", ["安胎", "胎"]),
    ("止带", ["止带", "带下"]),
    ("止痛", ["止痛", "痛"]),
    ("调经", ["调经", "月经", "经"]),
]


def build_projection(records: Iterable[Mapping[str, str]]) -> tuple[dict[tuple[str, str], GraphNode], list[GraphEdge]]:
    disease_syndrome: Counter[tuple[str, str]] = Counter()
    syndrome_symptom: Counter[tuple[str, str]] = Counter()
    syndrome_tongue_pulse: Counter[tuple[str, str]] = Counter()
    syndrome_therapy: Counter[tuple[str, str]] = Counter()
    therapy_formula: Counter[tuple[str, str]] = Counter()
    formula_herb: Counter[tuple[str, str]] = Counter()
    exact_formula_herb: Counter[tuple[str, str]] = Counter()

    for record in records:
        if is_user_manage_record(record):
            add_exact_manage_record(
                record,
                disease_syndrome,
                syndrome_symptom,
                syndrome_tongue_pulse,
                syndrome_therapy,
                therapy_formula,
                exact_formula_herb,
            )
            continue

        disease = canonical_disease(record.get("disease", ""))
        syndrome = canonical_syndrome(record.get("syndrome", ""))
        if not disease or not syndrome or syndrome == "待辨证":
            continue

        if disease != UNKNOWN_DISEASE:
            disease_syndrome[(disease, syndrome)] += 1

        for symptom in split_terms(normalize_symptoms_text(record.get("symptoms_text", ""), limit=8)):
            syndrome_symptom[(syndrome, symptom)] += 1

        for item in normalize_tongue_pulse(record.get("tongue_pulse_text", "")):
            syndrome_tongue_pulse[(syndrome, item)] += 1

        therapies = normalize_therapies(record.get("therapy", ""), disease, syndrome)
        for therapy in therapies:
            syndrome_therapy[(syndrome, therapy)] += 1

        herbs = [herb for herb in (canonical_herb(item) for item in split_terms(record.get("herbs_text", ""))) if herb]
        formula = canonical_formula(record.get("formula", ""))
        if herbs and not formula:
            formula = "临床加减方"

        if formula:
            for therapy in therapies or ["辨证调治"]:
                therapy_formula[(therapy, formula)] += 1
            for herb in herbs:
                formula_herb[(formula, herb)] += 1

    edges = []
    edges.extend(counter_to_edges(disease_syndrome, "疾病", "属证型", "证型", per_source=8))
    edges.extend(counter_to_edges(syndrome_symptom, "证型", "有症状", "症状", per_source=5))
    edges.extend(counter_to_edges(syndrome_tongue_pulse, "证型", "见舌脉", "舌脉", per_source=5))
    edges.extend(counter_to_edges(syndrome_therapy, "证型", "宜治法", "治法", per_source=4))
    edges.extend(counter_to_edges(therapy_formula, "治法", "用方剂", "方剂", per_source=8, min_weight=1))
    edges.extend(counter_to_edges(formula_herb, "方剂", "含中药", "中药", per_source=80, min_weight=2))
    edges.extend(counter_to_edges(exact_formula_herb, "方剂", "含中药", "中药", per_source=80, min_weight=1))

    nodes: dict[tuple[str, str], GraphNode] = {}
    for edge in edges:
        for key in [edge.source, edge.target]:
            nodes.setdefault(key, GraphNode(key[1], key[0], describe_node(key[0], key[1])))

    return nodes, deduplicate_edges(edges)


def is_user_manage_record(record: Mapping[str, str]) -> bool:
    return str(record.get("source_type") or "").strip() == "user_manage"


def add_exact_manage_record(
    record: Mapping[str, str],
    disease_syndrome: Counter[tuple[str, str]],
    syndrome_symptom: Counter[tuple[str, str]],
    syndrome_tongue_pulse: Counter[tuple[str, str]],
    syndrome_therapy: Counter[tuple[str, str]],
    therapy_formula: Counter[tuple[str, str]],
    formula_herb: Counter[tuple[str, str]],
) -> None:
    """Preserve user-managed diagnostic chains exactly in the graph projection."""

    disease = clean_text(record.get("disease", ""))
    syndrome = clean_text(record.get("syndrome", ""))
    therapy = clean_text(record.get("therapy", ""))
    formula = clean_text(record.get("formula", ""))
    if not disease or not syndrome:
        return

    disease_syndrome[(disease, syndrome)] += 1
    for symptom in split_terms(record.get("symptoms_text", "")):
        syndrome_symptom[(syndrome, symptom)] += 1
    for item in split_terms(record.get("tongue_pulse_text", "")):
        syndrome_tongue_pulse[(syndrome, item)] += 1
    if therapy:
        syndrome_therapy[(syndrome, therapy)] += 1
    if therapy and formula:
        therapy_formula[(therapy, formula)] += 1
    if formula:
        for herb in split_terms(record.get("herbs_text", "")):
            formula_herb[(formula, herb)] += 1


def counter_to_edges(
    counter: Counter[tuple[str, str]],
    source_type: str,
    predicate: str,
    target_type: str,
    *,
    per_source: int,
    min_weight: int = 1,
) -> list[GraphEdge]:
    grouped: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for (source, target), weight in counter.items():
        if weight >= min_weight:
            grouped[source].append((target, weight))

    edges = []
    for source, items in grouped.items():
        selected = sorted(items, key=lambda item: (-item[1], item[0]))[:per_source]
        for target, weight in selected:
            edges.append(GraphEdge((source_type, source), predicate, (target_type, target), int(weight)))
    return edges


def deduplicate_edges(edges: Iterable[GraphEdge]) -> list[GraphEdge]:
    merged: dict[tuple[tuple[str, str], str, tuple[str, str]], int] = Counter()
    for edge in edges:
        merged[(edge.source, edge.predicate, edge.target)] += edge.weight
    return [
        GraphEdge(source, predicate, target, weight)
        for (source, predicate, target), weight in sorted(
            merged.items(),
            key=lambda item: (item[0][0][0], item[0][0][1], item[0][1], item[0][2][0], item[0][2][1]),
        )
    ]


def canonical_disease(value: str) -> str:
    text = clean_text(value)
    compact = compact_text(text)
    if not compact:
        return UNKNOWN_DISEASE
    for disease, keywords in DISEASE_KEYWORDS:
        if any(keyword in compact for keyword in keywords):
            return disease
    if len(text) <= 10 and not re.search(r"[0-9A-Za-z]|检查|提示|未见|HCG|FSH|AMH|PRL|mIU|ng", text):
        return text
    return UNKNOWN_DISEASE


def canonical_syndrome(value: str) -> str:
    text = clean_text(value)
    compact = compact_text(text)
    if not compact or compact in {"待辨证", "证", "±证"}:
        return "待辨证"
    if re.search(r"[0-9A-Za-z]|HCG|AMH|afs|评分|经阴道|周末|节假日|山东|中度|尿|阴性|阳性", compact):
        return "待辨证"

    has_liver = "肝郁" in compact
    has_liver_kidney = "肝肾不足" in compact or "肝肾" in compact
    has_kidney = has_liver_kidney or any(word in compact for word in ["肾虚", "肾不足", "肾阳虚", "肾阴虚"])
    has_spleen = any(word in compact for word in ["脾虚", "脾肾", "脾不足", "心脾"])
    has_qi_blood = any(word in compact for word in ["气血不足", "气血两虚", "气血虚弱", "血虚"])
    has_qi_stag = "气滞" in compact
    has_stasis = "血瘀" in compact or "瘀" in compact
    has_damp_heat = "湿热" in compact
    has_damp = "湿" in compact
    has_heat = "血热" in compact or ("热" in compact and not has_damp_heat)
    has_cold = "寒" in compact
    has_phlegm = "痰" in compact
    has_yin = "阴虚" in compact
    has_yang = "阳虚" in compact

    if has_liver and has_kidney and has_stasis and has_damp:
        return "肝郁肾虚血瘀夹湿证"
    if has_liver and has_spleen and has_stasis and has_damp:
        return "肝郁脾虚血瘀夹湿证"
    if has_liver and has_kidney and has_stasis:
        return "肝郁肾虚血瘀证"
    if has_liver and has_spleen and has_stasis:
        return "肝郁脾虚血瘀证"
    if has_kidney and has_stasis and has_damp_heat:
        return "肾虚血瘀湿热证"
    if has_kidney and has_stasis:
        return "肾虚血瘀证"
    if has_liver and has_kidney:
        return "肝郁肾虚证"
    if has_liver and has_stasis:
        return "肝郁血瘀证"
    if has_qi_blood and has_stasis:
        return "气血不足血瘀证"
    if has_qi_stag and has_stasis:
        return "气滞血瘀证"
    if has_liver_kidney:
        return "肝肾不足证"
    if has_spleen and has_kidney:
        return "脾肾两虚证"
    if has_spleen and has_damp:
        return "脾虚湿盛证"
    if has_qi_blood:
        return "气血两虚证"
    if has_damp_heat:
        return "湿热下注证"
    if has_cold and has_stasis:
        return "寒凝血瘀证"
    if has_heat and has_stasis:
        return "瘀热互结证"
    if has_heat:
        return "血热证"
    if has_phlegm and has_damp:
        return "痰湿阻滞证"
    if has_yang:
        return "肾阳虚证"
    if has_yin:
        return "肝肾阴虚证" if "肝" in compact else "肾阴虚证"
    if "冲任" in compact:
        return "冲任失调证"
    if has_liver or "肝" in compact:
        return "肝郁气滞证"
    if has_kidney:
        return "肾虚证"
    if has_stasis:
        return "血瘀证"
    if "气虚" in compact:
        return "气虚证"
    return "待辨证"


def normalize_tongue_pulse(text: str) -> list[str]:
    compact = compact_text(text)
    if not compact:
        return []
    items = []
    if any(word in compact for word in ["舌淡", "舌质淡", "淡红"]):
        items.append("舌淡或淡红")
    if any(word in compact for word in ["舌红", "尖红", "略红"]):
        items.append("舌红或尖红")
    if any(word in compact for word in ["舌暗", "暗红", "紫暗", "紫黯", "瘀点", "点刺", "脉络迁曲", "黯"]):
        items.append("舌暗瘀象")
    if any(word in compact for word in ["胖", "齿痕", "齿印"]):
        items.append("舌胖齿痕")
    if any(word in compact for word in ["苔薄白", "苔白", "薄白", "苔薄"]):
        items.append("苔薄白")
    if any(word in compact for word in ["白腻", "苔腻", "白稍腻", "白微腻"]):
        items.append("苔白腻")
    if any(word in compact for word in ["苔黄", "薄黄", "淡黄"]):
        items.append("苔黄")
    if any(word in compact for word in ["黄腻", "厚腻", "腻黄"]):
        items.append("苔黄腻")
    if any(word in compact for word in ["少苔", "苔少"]):
        items.append("少苔")
    if "脉细" in compact:
        items.append("脉细")
    if "脉弦" in compact:
        items.append("脉弦")
    if "脉滑" in compact:
        items.append("脉滑")
    if "脉沉" in compact:
        items.append("脉沉")
    if any(word in compact for word in ["脉数", "滑数"]):
        items.append("脉数")
    if any(word in compact for word in ["脉弱", "无力", "缓弱"]):
        items.append("脉弱")
    return unique(items, limit=5)


def normalize_therapies(therapy: str, disease: str, syndrome: str) -> list[str]:
    compact = compact_text("，".join([therapy, disease, syndrome]))
    if not compact or "待医师辨证拟定" in compact:
        return ["辨证调治"]
    items = []
    for canonical, keywords in THERAPY_RULES:
        if any(keyword in compact for keyword in keywords):
            items.append(canonical)
    return unique(items or ["辨证调治"], limit=4)


def canonical_formula(value: str) -> str:
    text = clean_text(value)
    if not text:
        return ""
    if text.startswith("临床处方-"):
        return "临床加减方"
    if text in FORMULA_ALIASES:
        return FORMULA_ALIASES[text]
    if any(noise in text for noise in FORMULA_NOISE):
        return ""
    if len(text) > 14:
        return ""
    if text.endswith(("汤", "丸", "散", "饮", "煎", "胶囊")):
        return text
    return ""


def canonical_herb(value: str) -> str:
    text = clean_text(value)
    if not text or len(text) < 2 or len(text) > 6:
        return ""
    if text in HERB_ALIASES:
        return HERB_ALIASES[text]
    for prefix in HERB_PREFIXES:
        if text.startswith(prefix) and len(text) > len(prefix) + 1:
            text = text[len(prefix) :]
            break
    return HERB_ALIASES.get(text, text)


def describe_node(entity_type: str, name: str) -> str:
    if entity_type == "疾病":
        return f"“{name}”是聚合诊疗图谱中的疾病节点，只保留与常见证型的核心关联。"
    if entity_type == "证型":
        return f"“{name}”是聚合诊疗图谱的中心证型节点，向外连接疾病、症状/舌脉、治法、方剂和中药。"
    if entity_type == "症状":
        return f"“{name}”是由相近症状表述聚类合并后的症状节点。"
    if entity_type == "舌脉":
        return f"“{name}”是由相近舌象或脉象聚类合并后的舌脉节点。"
    if entity_type == "治法":
        return f"“{name}”是按辨证治疗方向归并后的治法节点。"
    if entity_type == "方剂":
        return f"“{name}”是聚合后的方剂节点，临床个案处方已统一归入“临床加减方”。"
    if entity_type == "中药":
        return f"“{name}”是聚合诊疗图谱保留的高频中药节点。"
    return f"“{name}”是聚合诊疗图谱中的{entity_type}节点。"


def split_terms(text: str) -> list[str]:
    value = clean_text(text)
    if not value:
        return []
    return [item.strip() for item in re.split(r"[，,、；;]", value) if item.strip()]


def compact_text(value: str) -> str:
    return re.sub(r"[\s:：，,。；;、（）()]", "", clean_text(value))


def clean_text(value: object) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def unique(items: Iterable[str], limit: int | None = None) -> list[str]:
    seen = set()
    result = []
    for item in items:
        clean = clean_text(item)
        if not clean or clean in seen:
            continue
        seen.add(clean)
        result.append(clean)
        if limit and len(result) >= limit:
            break
    return result
