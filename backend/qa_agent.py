# -*- coding: utf-8 -*-
"""GraphRAG-style QA agent for the TCM gynecology knowledge module.

The agent stays deliberately narrow: it only reasons over the 17 structured
diagnosis records in the local CSV/SQLite graph and optionally asks an
OpenAI-compatible model to polish the evidence-grounded answer.
"""

from __future__ import annotations

import json
import math
import os
import re
import urllib.error
import urllib.request
import sqlite3
from collections import Counter, defaultdict
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path
from typing import Any

try:
    from . import database
except ImportError:  # pragma: no cover - keeps direct script execution friendly.
    import database  # type: ignore


ONTOLOGY_PATH = Path(__file__).resolve().parent / "data" / "qa_agent_ontology.json"
LLM_LOCAL_CONFIG_PATH = Path(__file__).resolve().parent / "data" / "llm_local_config.json"
DEFAULT_MODEL = "mimo-v2.5-pro"
DEFAULT_BASE_URL = "https://api.xiaomimimo.com/v1"
MAX_CONTEXT_TOKENS = 200_000

SYSTEM_INSTRUCTIONS = """你是中医妇科知识图谱辅助诊疗问答 Agent。
必须只基于系统提供的知识图谱候选证据回答，不编造不存在的疾病、证型、症状、舌脉、治法、方剂或中药。
回答定位为中医妇科知识问答和辅助辨证相似度分析，不替代医生面诊；不要给出剂量、煎服法、处方执行建议或疗效承诺。
如果存在妊娠期出血、剧烈腹痛、大量出血、感染表现等风险信号，安全提示必须放在显眼位置。
每次回答后都要给出3到5个贴合上文和候选证型的追问，用于补齐缺失信息、区分候选证型或发现风险信号。
输出必须是 JSON，字段为：reasoning_result、medication_advice、lifestyle_advice、disclaimer、follow_up_questions。"""


FALLBACK_ONTOLOGY: dict[str, Any] = {
    "workflow": [
        "安全分诊",
        "意图识别",
        "关键词检索",
        "向量RAG",
        "知识图谱推理",
        "大模型生成",
        "安全输出",
    ],
    "safety_signals": [],
    "follow_up_questions": {"通用": ["请补充症状、舌象和脉象。"]},
    "symptom_aliases": {},
    "recommendations": {},
}


@dataclass
class LLMConfig:
    enabled: bool = True
    model: str = DEFAULT_MODEL
    base_url: str = DEFAULT_BASE_URL
    api_key: str = ""


def run_diagnosis_agent(
    user_description: str,
    symptoms: list[str] | None = None,
    tongue_pulse: str = "",
    use_llm: bool = True,
    history: list[dict[str, Any]] | None = None,
    llm_config: dict[str, Any] | None = None,
    qa_mode: str = "auto",
    answer_mode: str = "continue",
    conn: sqlite3.Connection | None = None,
) -> dict[str, Any]:
    """Run the QA agent and persist a sanitized session result.

    `llm_config` may contain a user-entered API key, base URL and model. The key
    is only used for this request and is never placed into the saved response.
    """

    symptoms = [database.normalize_text(item) for item in (symptoms or []) if database.normalize_text(item)]
    user_description = database.normalize_text(user_description)
    tongue_pulse = database.normalize_text(tongue_pulse)
    config = normalize_llm_config(llm_config, use_llm)

    records = database.get_all_diagnosis_records(conn=conn)
    conversation_history = trim_history_by_token_budget(history or [], MAX_CONTEXT_TOKENS)
    conversation_context = build_history_context(conversation_history)
    conversation_state = build_inquiry_state(conversation_history, user_description, symptoms, tongue_pulse, records)
    retrieval_text = " ".join(
        part for part in [conversation_context, user_description, " ".join(symptoms), tongue_pulse] if part
    )
    visible_question = " ".join(part for part in [user_description, " ".join(symptoms), tongue_pulse] if part)
    display_description = visible_question or conversation_context or retrieval_text

    safety = detect_safety_signals(retrieval_text)
    route = classify_intent(retrieval_text, records, qa_mode)
    retrieval = retrieve_multilayer(retrieval_text, symptoms, tongue_pulse, records, route)

    normalized_answer_mode = "final" if answer_mode in {"final", "final_reasoning", "report"} else "continue"
    if normalized_answer_mode == "final":
        route["label"] = "最终推理"
        route["answer_mode"] = "final"
    elif should_request_follow_up(retrieval_text, route, retrieval["candidates"], safety):
        route["intent"] = "follow_up"
        route["label"] = "多轮追问"
        route["answer_mode"] = "continue"
    else:
        route["answer_mode"] = "continue"

    summary = build_rule_answer(
        visible_question or retrieval_text,
        symptoms,
        tongue_pulse,
        records,
        route,
        retrieval,
        safety,
    )
    follow_up_questions = generate_recommended_followups(
        retrieval=retrieval,
        safety=safety,
        route=route,
        conversation_state=conversation_state,
        answer_mode=normalized_answer_mode,
    )

    llm_used = False
    llm_error = ""
    if config.enabled:
        llm_summary, llm_error = call_openai_agent(
            retrieval_text,
            symptoms,
            tongue_pulse,
            records,
            route,
            retrieval,
            safety,
            summary,
            follow_up_questions,
            conversation_state,
            normalized_answer_mode,
            config,
        )
        if llm_summary:
            llm_followups = llm_summary.pop("follow_up_questions", None)
            summary.update(llm_summary)
            if llm_followups:
                follow_up_questions = normalize_followup_questions(llm_followups, retrieval["candidates"])
            llm_used = True

    trace = build_retrieval_trace(route, retrieval, safety, llm_used, llm_error, conversation_state)
    response = {
        "user_description": display_description,
        "input_symptoms": symptoms,
        "tongue_pulse": tongue_pulse,
        "answer_mode": normalized_answer_mode,
        "intent": route,
        "candidates": retrieval["candidates"],
        "summary": summary,
        "follow_up_questions": follow_up_questions,
        "conversation_state": conversation_state,
        "retrieval_trace": trace,
        "safety": safety,
        "llm_used": llm_used,
        "llm_error": llm_error,
        "model": config.model if llm_used else "local-graphrag-rules",
        "workflow": get_agent_workflow(),
    }
    session_id = database.save_qa_session(display_description, symptoms, tongue_pulse, response, llm_used, conn=conn)
    response["session_id"] = session_id
    return response


def get_agent_workflow() -> list[str]:
    return list(load_ontology().get("workflow") or [])


def get_recommended_questions() -> dict[str, list[str]]:
    data = load_ontology().get("recommendations") or {}
    return {str(key): list(value) for key, value in data.items() if isinstance(value, list)}


def get_llm_defaults() -> dict[str, Any]:
    config = load_llm_local_config()
    api_key = database.normalize_text(config.get("apiKey") or config.get("api_key"))
    return {
        "provider": config.get("provider", "xiaomi-mimo"),
        "enabled": as_bool(config.get("enabled", True)),
        "model": database.normalize_text(config.get("model")) or DEFAULT_MODEL,
        "baseUrl": database.normalize_text(config.get("baseUrl") or config.get("base_url")) or DEFAULT_BASE_URL,
        "apiKey": "",
        "apiKeyName": database.normalize_text(config.get("apiKeyName") or config.get("api_key_name")),
        "apiKeyMasked": mask_secret(api_key),
        "hasApiKey": bool(api_key),
    }


def get_qa_input_options(conn: sqlite3.Connection | None = None) -> dict[str, Any]:
    """Return grouped, readable input options for the QA form."""

    records = database.get_all_diagnosis_records(conn=conn)
    aliases = load_ontology().get("symptom_aliases") or {}
    symptom_groups: dict[str, list[dict[str, str]]] = defaultdict(list)
    tongue_groups: dict[str, list[dict[str, str]]] = defaultdict(list)
    seen_symptoms: set[tuple[str, str]] = set()
    seen_tongue: set[str] = set()

    for record in records:
        disease = record["disease"]
        for symptom in database.split_terms(record["symptoms_text"]):
            key = (disease, symptom)
            if key in seen_symptoms:
                continue
            seen_symptoms.add(key)
            symptom_groups[disease].append(
                {
                    "value": symptom,
                    "label": readable_symptom_label(symptom, aliases),
                    "hint": f"{record['disease']}-{record['syndrome']}",
                }
            )

        for tongue in database.split_terms(record["tongue_pulse_text"]):
            if tongue in seen_tongue:
                continue
            seen_tongue.add(tongue)
            tongue_groups[tongue_group_name(tongue)].append(
                {
                    "value": tongue,
                    "label": tongue,
                    "hint": "舌象" if "舌" in tongue or "苔" in tongue else "脉象",
                }
            )

    disease_order = ["月经不调", "痛经", "闭经", "白带异常", "外阴瘙痒", "胎动不安", "妊娠恶阻", "胎漏"]
    tongue_order = ["舌质", "舌苔", "脉象", "舌脉组合"]
    ordered_symptom_labels = [name for name in disease_order if name in symptom_groups] + [
        name for name in symptom_groups.keys() if name not in disease_order
    ]
    ordered_tongue_labels = [name for name in tongue_order if name in tongue_groups] + [
        name for name in tongue_groups.keys() if name not in tongue_order
    ]

    return {
        "symptom_groups": [
            {"label": disease, "options": options}
            for disease in ordered_symptom_labels
            for options in [symptom_groups[disease]]
        ],
        "tongue_pulse_groups": [
            {"label": label, "options": options}
            for label in ordered_tongue_labels
            for options in [tongue_groups[label]]
        ],
    }


def readable_symptom_label(symptom: str, aliases: dict[str, list[str]]) -> str:
    alias_text = "、".join((aliases.get(symptom) or [])[:2])
    return f"{symptom}（如：{alias_text}）" if alias_text else symptom


def tongue_group_name(term: str) -> str:
    if term.startswith("舌") or "舌质" in term:
        return "舌质"
    if term.startswith("苔") or "少苔" in term:
        return "舌苔"
    if term.startswith("脉"):
        return "脉象"
    return "舌脉组合"


def infer_candidates(
    user_description: str,
    symptoms: list[str],
    tongue_pulse: str,
    limit: int = 5,
    conn: sqlite3.Connection | None = None,
) -> list[dict[str, Any]]:
    """Backward-compatible candidate inference API used by older endpoints."""

    records = database.get_all_diagnosis_records(conn=conn)
    route = classify_intent(" ".join([user_description, " ".join(symptoms), tongue_pulse]), records, "auto")
    return retrieve_multilayer(user_description, symptoms, tongue_pulse, records, route, limit=limit)["candidates"]


@lru_cache(maxsize=1)
def load_ontology() -> dict[str, Any]:
    if not ONTOLOGY_PATH.exists():
        return FALLBACK_ONTOLOGY
    try:
        with ONTOLOGY_PATH.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError):
        return FALLBACK_ONTOLOGY
    merged = dict(FALLBACK_ONTOLOGY)
    merged.update({key: value for key, value in data.items() if value})
    return merged


def normalize_llm_config(config: dict[str, Any] | None, use_llm: bool) -> LLMConfig:
    config = config or {}
    local_config = load_llm_local_config()
    enabled = as_bool(config.get("enabled", config.get("useLLM", use_llm)))
    api_key = (
        database.normalize_text(config.get("api_key"))
        or database.normalize_text(config.get("apiKey"))
        or database.normalize_text(config.get("openaiApiKey"))
        or database.normalize_text(local_config.get("apiKey") or local_config.get("api_key"))
        or os.getenv("OPENAI_API_KEY", "")
    )
    model = (
        database.normalize_text(config.get("model"))
        or database.normalize_text(config.get("openaiModel"))
        or database.normalize_text(local_config.get("model"))
        or os.getenv("OPENAI_MODEL", DEFAULT_MODEL)
        or DEFAULT_MODEL
    )
    base_url = (
        database.normalize_text(config.get("base_url"))
        or database.normalize_text(config.get("baseUrl"))
        or database.normalize_text(config.get("openaiBaseUrl"))
        or database.normalize_text(local_config.get("baseUrl") or local_config.get("base_url"))
        or os.getenv("OPENAI_BASE_URL", DEFAULT_BASE_URL)
        or DEFAULT_BASE_URL
    )
    return LLMConfig(enabled=enabled and bool(api_key), model=model, base_url=base_url, api_key=api_key)


def load_llm_local_config() -> dict[str, Any]:
    if not LLM_LOCAL_CONFIG_PATH.exists():
        return {}
    try:
        with LLM_LOCAL_CONFIG_PATH.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def mask_secret(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 10:
        return "*" * len(value)
    return f"{value[:3]}{'*' * max(6, len(value) - 7)}{value[-4:]}"


def as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() not in {"0", "false", "no", "off", "否", "不启用"}


def estimate_token_count(text: Any) -> int:
    value = database.normalize_text(text)
    if not value:
        return 0
    ascii_count = sum(1 for char in value if ord(char) < 128)
    non_ascii_count = len(value) - ascii_count
    return non_ascii_count + math.ceil(ascii_count / 4)


def trim_history_by_token_budget(
    history: list[dict[str, Any]] | None,
    budget: int = MAX_CONTEXT_TOKENS,
) -> list[dict[str, Any]]:
    if not history:
        return []
    total = 0
    kept: list[dict[str, Any]] = []
    for item in reversed(history):
        if not isinstance(item, dict):
            continue
        role = database.normalize_text(item.get("role")) or "user"
        content = database.normalize_text(item.get("content"))
        if not content:
            continue
        cost = estimate_token_count(role) + estimate_token_count(content) + 8
        if kept and total + cost > budget:
            break
        total += cost
        kept.append({"role": role, "content": content})
    kept.reverse()
    return kept


def build_history_context(history: list[dict[str, Any]] | None) -> str:
    if not history:
        return ""
    messages = []
    for item in history:
        if not isinstance(item, dict):
            continue
        if item.get("role") != "user":
            continue
        role = "用户" if item.get("role") == "user" else "Agent"
        content = database.normalize_text(item.get("content"))
        if content:
            messages.append(f"[{role}] {content}")
    return "\n".join(messages)


def build_inquiry_state(
    history: list[dict[str, Any]],
    user_description: str,
    symptoms: list[str],
    tongue_pulse: str,
    records: list[dict[str, Any]],
) -> dict[str, Any]:
    combined_text = "\n".join(
        [
            *(
                database.normalize_text(item.get("content"))
                for item in history
                if isinstance(item, dict) and item.get("role") == "user"
            ),
            user_description,
            "、".join(symptoms),
            tongue_pulse,
        ]
    )
    route = classify_intent(combined_text, records, "auto")
    safety = detect_safety_signals(combined_text)
    catalog = build_catalog(records)
    mentioned_symptoms = []
    mentioned_tongue = []
    aliases = load_ontology().get("symptom_aliases") or {}
    for symptom in catalog.get("symptoms", []):
        match = match_knowledge_term(symptom, combined_text, symptoms, aliases)
        if match["score"] >= 0.92:
            mentioned_symptoms.append(symptom)
    for item in catalog.get("tongue_pulse", []):
        match = match_knowledge_term(item, combined_text, [tongue_pulse], aliases)
        if match["score"] >= 0.9:
            mentioned_tongue.append(item)
    return {
        "context_token_estimate": estimate_token_count(combined_text),
        "history_messages": len(history),
        "combined_text": combined_text[-12000:],
        "mentions": route.get("mentions", {}),
        "mentioned_symptoms": unique_keep_order(mentioned_symptoms),
        "mentioned_tongue_pulse": unique_keep_order(mentioned_tongue),
        "safety_level": safety.get("level", "none"),
    }


def normalize_compact(text: Any) -> str:
    return re.sub(r"[\s，,。；;、：:！!？?\-—_（）()\[\]【】「」\"'“”‘’/\\]+", "", database.normalize_text(text))


def split_sentence_terms(text: Any) -> list[str]:
    value = database.normalize_text(text)
    if not value:
        return []
    parts = re.split(r"[，,、；;。.\s]+", value)
    return [part.strip() for part in parts if part.strip()]


def unique_keep_order(items: list[Any]) -> list[Any]:
    seen = set()
    result = []
    for item in items:
        key = json.dumps(item, ensure_ascii=False, sort_keys=True) if isinstance(item, dict) else str(item)
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
    return result


def build_catalog(records: list[dict[str, Any]]) -> dict[str, list[str]]:
    catalog: dict[str, set[str]] = defaultdict(set)
    for record in records:
        catalog["diseases"].add(record["disease"])
        catalog["syndromes"].add(record["syndrome"])
        catalog["formulas"].add(record["formula"])
        catalog["therapies"].add(record["therapy"])
        for herb in database.split_terms(record["herbs_text"]):
            catalog["herbs"].add(herb)
        for symptom in database.split_terms(record["symptoms_text"]):
            catalog["symptoms"].add(symptom)
        for tongue in database.split_terms(record["tongue_pulse_text"]):
            catalog["tongue_pulse"].add(tongue)
    return {key: sorted((item for item in value if item), key=lambda item: (-len(item), item)) for key, value in catalog.items()}


def find_mentions(query: str, terms: list[str]) -> list[str]:
    compact_query = normalize_compact(query)
    mentions = []
    for term in terms:
        compact_term = normalize_compact(term)
        if len(compact_term) < 2:
            continue
        if compact_term and compact_term in compact_query:
            mentions.append(term)
    return unique_keep_order(mentions)


def classify_intent(query: str, records: list[dict[str, Any]], qa_mode: str = "auto") -> dict[str, Any]:
    catalog = build_catalog(records)
    mentions = {
        "diseases": find_mentions(query, catalog["diseases"]),
        "syndromes": find_mentions(query, catalog["syndromes"]),
        "formulas": find_mentions(query, catalog["formulas"]),
        "herbs": find_mentions(query, catalog["herbs"]),
        "therapies": find_mentions(query, catalog["therapies"]),
        "tongue_pulse": find_mentions(query, catalog["tongue_pulse"]),
    }

    forced_map = {
        "symptom": ("symptom_reasoning", "症状辨证"),
        "symptom_reasoning": ("symptom_reasoning", "症状辨证"),
        "disease": ("disease_query", "疾病查询"),
        "disease_query": ("disease_query", "疾病查询"),
        "formula": ("formula_query", "方剂查询"),
        "formula_query": ("formula_query", "方剂查询"),
        "herb": ("herb_reverse", "中药反查"),
        "herb_reverse": ("herb_reverse", "中药反查"),
        "compare": ("comparison", "辨证对比"),
        "comparison": ("comparison", "辨证对比"),
        "follow": ("follow_up", "多轮追问"),
        "follow_up": ("follow_up", "多轮追问"),
    }
    if qa_mode in forced_map:
        intent, label = forced_map[qa_mode]
    else:
        compact = normalize_compact(query)
        compare_markers = ["区别", "区分", "对比", "不同", "怎么分", "怎么辨"]
        reverse_markers = ["哪些", "在哪", "关联", "出现", "对应", "治疗", "用于", "什么"]
        if any(marker in compact for marker in compare_markers) and (
            len(mentions["formulas"]) >= 2
            or len(mentions["syndromes"]) >= 2
            or (mentions["diseases"] and disease_record_count(records, mentions["diseases"][0]) >= 2)
        ):
            intent, label = "comparison", "辨证对比"
        elif mentions["diseases"] and ("证型" in compact or "哪些证" in compact or "有哪些" in compact):
            intent, label = "disease_query", "疾病查询"
        elif mentions["formulas"] and any(marker in compact for marker in reverse_markers):
            intent, label = "formula_query", "方剂查询"
        elif mentions["herbs"] and any(marker in compact for marker in reverse_markers):
            intent, label = "herb_reverse", "中药反查"
        elif mentions["therapies"] and any(marker in compact for marker in ["对应", "哪个证", "什么证", "哪类"]):
            intent, label = "therapy_reverse", "治法反查"
        elif mentions["tongue_pulse"] and any(marker in compact for marker in ["可能", "对应", "哪些", "什么证"]):
            intent, label = "tongue_pulse_reverse", "舌脉反查"
        else:
            intent, label = "symptom_reasoning", "症状辨证"

    return {
        "intent": intent,
        "label": label,
        "mentions": mentions,
        "mode": qa_mode,
    }


def disease_record_count(records: list[dict[str, Any]], disease: str) -> int:
    return sum(1 for record in records if record["disease"] == disease)


def detect_safety_signals(query: str) -> dict[str, Any]:
    compact = normalize_compact(query)
    signals = []
    level_order = {"none": 0, "caution": 1, "urgent": 2}
    max_level = "none"
    for signal in load_ontology().get("safety_signals") or []:
        if signal_matches(compact, signal):
            level = signal.get("level", "caution")
            signals.append(
                {
                    "name": signal.get("name", "风险提示"),
                    "level": level,
                    "message": signal.get("message", ""),
                }
            )
            if level_order.get(level, 1) > level_order.get(max_level, 0):
                max_level = level
    return {
        "level": max_level,
        "signals": signals,
        "messages": unique_keep_order([item["message"] for item in signals if item.get("message")]),
    }


def signal_matches(compact_query: str, signal: dict[str, Any]) -> bool:
    if any(normalize_compact(term) in compact_query for term in signal.get("any_of") or []):
        return True
    all_of = signal.get("all_of") or []
    if all_of:
        return all(
            any(normalize_compact(term) in compact_query for term in group)
            for group in all_of
            if isinstance(group, list)
        )
    return False


def retrieve_multilayer(
    query: str,
    symptoms: list[str],
    tongue_pulse: str,
    records: list[dict[str, Any]],
    route: dict[str, Any],
    limit: int = 5,
) -> dict[str, Any]:
    aliases = load_ontology().get("symptom_aliases") or {}
    vector_hits = vector_retrieve(query, records, limit=max(limit, 8))
    vector_score_by_id = {record_id: score for record_id, score in vector_hits}
    mentions = route.get("mentions") or {}
    scored: list[dict[str, Any]] = []

    for record in records:
        keyword_score = 0.0
        graph_score = 0.0
        evidence: list[str] = []
        matched_basis: list[dict[str, str]] = []
        matched_symptoms: list[str] = []
        matched_tongue_pulse: list[str] = []

        disease = record["disease"]
        syndrome = record["syndrome"]
        formula = record["formula"]
        therapy = record["therapy"]
        herbs = database.split_terms(record["herbs_text"])

        if disease in mentions.get("diseases", []):
            keyword_score += 10
            evidence.append(f"疾病实体命中：{disease}")
            matched_basis.append({"field": "疾病", "user": disease, "graph": disease})
        if syndrome in mentions.get("syndromes", []):
            keyword_score += 8
            evidence.append(f"证型实体命中：{syndrome}")
            matched_basis.append({"field": "证型", "user": syndrome, "graph": syndrome})
        if formula in mentions.get("formulas", []):
            keyword_score += 8
            evidence.append(f"方剂实体命中：{formula}")
            matched_basis.append({"field": "方剂", "user": formula, "graph": formula})
        if therapy in mentions.get("therapies", []):
            keyword_score += 7
            evidence.append(f"治法实体命中：{therapy}")
            matched_basis.append({"field": "治法", "user": therapy, "graph": therapy})

        herb_hits = [herb for herb in herbs if herb in mentions.get("herbs", [])]
        if herb_hits:
            keyword_score += min(len(herb_hits) * 2.5, 10)
            evidence.append("中药实体命中：" + "、".join(herb_hits[:6]))
            matched_basis.extend({"field": "中药", "user": herb, "graph": herb} for herb in herb_hits[:6])

        for symptom in database.split_terms(record["symptoms_text"]):
            match = match_knowledge_term(symptom, query, symptoms, aliases)
            if match["score"] >= 0.92:
                keyword_score += 5
                graph_score += 2
                matched_symptoms.append(symptom)
                matched_basis.append({"field": "症状", "user": match["user"], "graph": symptom})
            elif match["score"] >= 0.72:
                keyword_score += 3
                graph_score += 1
                matched_symptoms.append(symptom)
                matched_basis.append({"field": "症状", "user": match["user"], "graph": symptom})

        for item in database.split_terms(record["tongue_pulse_text"]):
            match = match_knowledge_term(item, " ".join([query, tongue_pulse]), [tongue_pulse], aliases)
            if match["score"] >= 0.9:
                keyword_score += 3
                graph_score += 1
                matched_tongue_pulse.append(item)
                matched_basis.append({"field": "舌脉", "user": match["user"], "graph": item})
            elif match["score"] >= 0.72:
                keyword_score += 1.5
                matched_tongue_pulse.append(item)
                matched_basis.append({"field": "舌脉", "user": match["user"], "graph": item})

        vector_score = vector_score_by_id.get(record["id"], 0.0)
        total_score = keyword_score + graph_score + vector_score * 14
        if total_score <= 0 and query:
            total_score = weak_text_similarity(query, record) * 2

        if total_score > 0:
            matched_basis = unique_keep_order(matched_basis)
            if matched_symptoms:
                evidence.append("症状匹配：" + "、".join(unique_keep_order(matched_symptoms[:6])))
            if matched_tongue_pulse:
                evidence.append("舌脉匹配：" + "、".join(unique_keep_order(matched_tongue_pulse[:4])))
            if vector_score > 0:
                evidence.append(f"向量RAG相似度：{vector_score:.2f}")

            candidate = record_to_candidate(record)
            candidate.update(
                {
                    "score": round(total_score, 2),
                    "keyword_score": round(keyword_score, 2),
                    "vector_score": round(vector_score, 4),
                    "graph_score": round(graph_score, 2),
                    "matched_symptoms": unique_keep_order(matched_symptoms),
                    "matched_tongue_pulse": unique_keep_order(matched_tongue_pulse),
                    "matched_basis": matched_basis,
                    "evidence": evidence or ["根据文本相似度与知识图谱链路进行弱匹配"],
                }
            )
            candidate["match_level"] = confidence_label(candidate)
            candidate["match_percent"] = match_percent(candidate)
            scored.append(candidate)

    scored.sort(key=lambda item: (item["score"], item["vector_score"]), reverse=True)
    scored = apply_unknown_syndrome_policy(scored)
    if not scored and records:
        fallback_records = [record for record in records if database.normalize_text(record.get("syndrome")) != "待辨证"]
        if not fallback_records:
            fallback_records = records
        scored = [
            record_to_candidate(record) | {"score": 0, "match_level": "低", "match_percent": 0}
            for record in fallback_records[:limit]
        ]

    keyword_hits = sum(1 for item in scored if item.get("keyword_score", 0) > 0)
    return {
        "candidates": scored[:limit],
        "vector_hits": [{"record_id": record_id, "score": round(score, 4)} for record_id, score in vector_hits[:limit]],
        "keyword_hits": keyword_hits,
        "graph_paths": [item.get("graph_path", []) for item in scored[: min(limit, 3)]],
    }


def apply_unknown_syndrome_policy(scored: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Only surface “待辨证” candidates when no named syndrome candidate is available."""

    named = [item for item in scored if database.normalize_text(item.get("syndrome")) != "待辨证"]
    if named:
        return named
    return scored


def match_knowledge_term(term: str, query: str, selected_terms: list[str], aliases: dict[str, list[str]]) -> dict[str, Any]:
    term = database.normalize_text(term)
    compact_query = normalize_compact(query)
    if not term:
        return {"score": 0.0, "user": ""}

    variants = [term, *(aliases.get(term) or [])]
    for variant in variants:
        compact_variant = normalize_compact(variant)
        if compact_variant and compact_variant in compact_query:
            return {"score": 1.0 if variant == term else 0.96, "user": variant}

    for selected in selected_terms:
        selected = database.normalize_text(selected)
        if not selected:
            continue
        compact_selected = normalize_compact(selected)
        compact_term = normalize_compact(term)
        if compact_term in compact_selected or compact_selected in compact_term:
            return {"score": 0.95, "user": selected}

    compact_term = normalize_compact(term)
    if len(compact_term) <= 2:
        return {"score": 0.0, "user": ""}

    best_score = partial_text_similarity(compact_term, compact_query)
    best_user = ""
    for selected in selected_terms:
        score = SequenceMatcher(None, compact_term, normalize_compact(selected)).ratio()
        if score > best_score:
            best_score = score
            best_user = selected
    return {"score": best_score, "user": best_user or term}


def partial_text_similarity(term: str, text: str) -> float:
    if not term or not text:
        return 0.0
    if term in text:
        return 1.0
    if len(text) <= len(term):
        return SequenceMatcher(None, term, text).ratio()
    window_size = len(term)
    best = 0.0
    for start in range(0, len(text) - window_size + 1):
        window = text[start : start + window_size]
        best = max(best, SequenceMatcher(None, term, window).ratio())
    return best


def weak_text_similarity(query: str, record: dict[str, Any]) -> float:
    document = record_document(record)
    return max(
        SequenceMatcher(None, normalize_compact(query), normalize_compact(document)).ratio(),
        vector_similarity(query, document),
    )


def vector_retrieve(query: str, records: list[dict[str, Any]], limit: int = 8) -> list[tuple[int, float]]:
    query_vector = text_vector(query)
    if not query_vector:
        return []
    scored = []
    for record in records:
        score = cosine_similarity(query_vector, text_vector(record_document(record)))
        if score > 0:
            scored.append((record["id"], score))
    scored.sort(key=lambda item: item[1], reverse=True)
    return scored[:limit]


def vector_similarity(text_a: str, text_b: str) -> float:
    return cosine_similarity(text_vector(text_a), text_vector(text_b))


def text_vector(text: str) -> Counter[str]:
    compact = normalize_compact(text)
    tokens: list[str] = []
    for n in (1, 2, 3):
        if len(compact) < n:
            continue
        tokens.extend(compact[index : index + n] for index in range(0, len(compact) - n + 1))
    for term in split_sentence_terms(text):
        tokens.append(term)
    return Counter(tokens)


def cosine_similarity(vector_a: Counter[str], vector_b: Counter[str]) -> float:
    if not vector_a or not vector_b:
        return 0.0
    common = set(vector_a) & set(vector_b)
    dot = sum(vector_a[key] * vector_b[key] for key in common)
    norm_a = math.sqrt(sum(value * value for value in vector_a.values()))
    norm_b = math.sqrt(sum(value * value for value in vector_b.values()))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def record_document(record: dict[str, Any]) -> str:
    return " ".join(
        [
            record.get("disease", ""),
            record.get("syndrome", ""),
            record.get("symptoms_text", ""),
            record.get("tongue_pulse_text", ""),
            record.get("therapy", ""),
            record.get("formula", ""),
            record.get("herbs_text", ""),
        ]
    )


def record_to_candidate(record: dict[str, Any]) -> dict[str, Any]:
    symptoms = database.split_terms(record["symptoms_text"])
    tongue_pulse = database.split_terms(record["tongue_pulse_text"])
    herbs = database.split_terms(record["herbs_text"])
    graph_path = build_graph_path(record, symptoms, tongue_pulse, herbs)
    return {
        "record_id": record["id"],
        "source": f"本地CSV/SQLite诊疗记录#{record['id']}",
        "disease": record["disease"],
        "syndrome": record["syndrome"],
        "symptoms": symptoms,
        "tongue_pulse": tongue_pulse,
        "therapy": record["therapy"],
        "formula": record["formula"],
        "herbs": herbs,
        "graph_path": graph_path,
        "matched_symptoms": [],
        "matched_tongue_pulse": [],
        "matched_basis": [],
        "evidence": [],
    }


def build_graph_path(
    record: dict[str, Any],
    symptoms: list[str],
    tongue_pulse: list[str],
    herbs: list[str],
) -> list[dict[str, str]]:
    path = [{"subject": record["disease"], "relation": "属证型", "object": record["syndrome"]}]
    path.extend({"subject": record["syndrome"], "relation": "有症状", "object": symptom} for symptom in symptoms[:6])
    path.extend({"subject": record["syndrome"], "relation": "见舌脉", "object": item} for item in tongue_pulse[:4])
    if record.get("therapy"):
        path.append({"subject": record["syndrome"], "relation": "宜治法", "object": record["therapy"]})
    if record.get("formula"):
        path.append({"subject": record["therapy"], "relation": "用方剂", "object": record["formula"]})
    path.extend({"subject": record["formula"], "relation": "含中药", "object": herb} for herb in herbs[:10])
    return path


def confidence_label(candidate: dict[str, Any]) -> str:
    matched_symptoms = len(candidate.get("matched_symptoms") or [])
    matched_tongue = len(candidate.get("matched_tongue_pulse") or [])
    score = float(candidate.get("score") or 0)
    if matched_symptoms >= 4 or (matched_symptoms >= 3 and matched_tongue >= 1) or score >= 24:
        return "高"
    if matched_symptoms >= 2 or score >= 12:
        return "中"
    return "低"


def match_percent(candidate: dict[str, Any]) -> int:
    score = float(candidate.get("score") or 0)
    vector_score = float(candidate.get("vector_score") or 0)
    matched_symptoms = len(candidate.get("matched_symptoms") or [])
    value = int(min(96, score * 2.4 + vector_score * 25 + matched_symptoms * 4))
    return max(0, value)


def should_request_follow_up(
    query: str,
    route: dict[str, Any],
    candidates: list[dict[str, Any]],
    safety: dict[str, Any],
) -> bool:
    if route.get("intent") != "symptom_reasoning":
        return False
    compact = normalize_compact(query)
    if any(word in compact for word in ["有哪些证型", "治疗什么", "怎么区分", "出现在哪些"]):
        return False
    top = candidates[0] if candidates else {}
    matched_symptoms = len(top.get("matched_symptoms") or [])
    low_information = len(compact) < 18 or matched_symptoms < 2
    vague_markers = ["月经不规律", "周期不准", "月经乱", "有点出血", "阴道出血", "白带异常", "肚子痛"]
    has_vague_marker = any(normalize_compact(marker) in compact for marker in vague_markers)
    if safety.get("level") == "urgent" and matched_symptoms < 3:
        return True
    return low_information and has_vague_marker


def build_rule_answer(
    query: str,
    symptoms: list[str],
    tongue_pulse: str,
    records: list[dict[str, Any]],
    route: dict[str, Any],
    retrieval: dict[str, Any],
    safety: dict[str, Any],
) -> dict[str, Any]:
    intent = route.get("intent")
    if intent == "disease_query":
        return build_disease_query_answer(records, route, safety)
    if intent == "formula_query":
        return build_formula_query_answer(records, route, retrieval, safety)
    if intent == "herb_reverse":
        return build_herb_reverse_answer(records, route, safety)
    if intent == "therapy_reverse":
        return build_therapy_reverse_answer(records, route, retrieval, safety)
    if intent == "tongue_pulse_reverse":
        return build_tongue_pulse_answer(records, route, retrieval, safety)
    if intent == "comparison":
        return build_comparison_answer(records, route, retrieval, safety)
    if intent == "follow_up":
        return build_follow_up_answer(query, records, route, retrieval, safety)
    return build_symptom_reasoning_answer(query, symptoms, tongue_pulse, retrieval, safety)


def build_disease_query_answer(
    records: list[dict[str, Any]],
    route: dict[str, Any],
    safety: dict[str, Any],
) -> dict[str, Any]:
    disease = first_or_default(route["mentions"].get("diseases"), "")
    matched_records = [record for record in records if record["disease"] == disease] if disease else []
    if not matched_records:
        return low_match_answer("当前知识图谱中未找到对应疾病，请换用图谱中的疾病名称。", safety)

    lines = [f"在当前中医妇科知识图谱中，「{disease}」包含 {len(matched_records)} 个证型："]
    for index, record in enumerate(matched_records, start=1):
        lines.append(
            f"{index}. {record['syndrome']}\n"
            f"   主要表现：{record['symptoms_text']}。\n"
            f"   舌脉：{record['tongue_pulse_text']}。\n"
            f"   治法：{record['therapy']}。\n"
            f"   方剂：{record['formula']}。\n"
            f"   中药：{record['herbs_text']}。"
        )
    return {
        "reasoning_result": "\n\n".join(lines),
        "medication_advice": "图谱链路为：疾病 → 证型 → 症状/舌脉 → 治法 → 方剂 → 中药。以上为知识图谱记录，不含剂量和处方执行建议。",
        "lifestyle_advice": "如果要进一步辨证，可以继续输入具体症状、经血/带下特点、舌象和脉象。",
        "disclaimer": default_disclaimer(safety),
    }


def build_formula_query_answer(
    records: list[dict[str, Any]],
    route: dict[str, Any],
    retrieval: dict[str, Any],
    safety: dict[str, Any],
) -> dict[str, Any]:
    formula = first_or_default(route["mentions"].get("formulas"), "")
    matched_records = [record for record in records if record["formula"] == formula]
    if not matched_records and retrieval["candidates"]:
        matched_records = [candidate_to_record_like(retrieval["candidates"][0])]
        formula = matched_records[0].get("formula", formula)
    if not matched_records:
        return low_match_answer("当前知识图谱中未找到该方剂对应的病证链路。", safety)
    return answer_records_reverse(f"在当前知识图谱中，「{formula}」对应以下病证：", matched_records, safety)


def build_herb_reverse_answer(
    records: list[dict[str, Any]],
    route: dict[str, Any],
    safety: dict[str, Any],
) -> dict[str, Any]:
    herb = first_or_default(route["mentions"].get("herbs"), "")
    matched_records = [record for record in records if herb in database.split_terms(record["herbs_text"])]
    if not matched_records:
        return low_match_answer("当前知识图谱中未找到该中药关联的方剂或病证。", safety)
    lines = [f"在当前知识图谱中，「{herb}」关联以下病证："]
    for index, record in enumerate(matched_records, start=1):
        lines.append(
            f"{index}. {record['disease']} - {record['syndrome']}\n"
            f"   方剂：{record['formula']}\n"
            f"   治法：{record['therapy']}"
        )
    chain = f"图谱关系：{herb} → 出现在方剂 → 病证诊疗链。"
    return {
        "reasoning_result": "\n\n".join(lines),
        "medication_advice": chain + " 本系统仅做知识反查，不提供用药剂量。",
        "lifestyle_advice": "可继续输入方剂名或证型名查看完整链路。",
        "disclaimer": default_disclaimer(safety),
    }


def build_therapy_reverse_answer(
    records: list[dict[str, Any]],
    route: dict[str, Any],
    retrieval: dict[str, Any],
    safety: dict[str, Any],
) -> dict[str, Any]:
    therapy = first_or_default(route["mentions"].get("therapies"), "")
    matched_records = [record for record in records if therapy and record["therapy"] == therapy]
    if not matched_records and retrieval["candidates"]:
        matched_records = [candidate_to_record_like(retrieval["candidates"][0])]
        therapy = matched_records[0].get("therapy", therapy)
    if not matched_records:
        return low_match_answer("当前知识图谱中未找到该治法对应的证型。", safety)
    return answer_records_reverse(f"在当前知识图谱中，「{therapy}」对应：", matched_records, safety)


def build_tongue_pulse_answer(
    records: list[dict[str, Any]],
    route: dict[str, Any],
    retrieval: dict[str, Any],
    safety: dict[str, Any],
) -> dict[str, Any]:
    mentions = route["mentions"].get("tongue_pulse") or []
    matched_records = []
    if mentions:
        for record in records:
            tongue_terms = database.split_terms(record["tongue_pulse_text"])
            if all(term in tongue_terms for term in mentions):
                matched_records.append(record)
        if not matched_records:
            for record in records:
                tongue_terms = database.split_terms(record["tongue_pulse_text"])
                if any(term in tongue_terms for term in mentions):
                    matched_records.append(record)
    if not matched_records:
        matched_records = [candidate_to_record_like(item) for item in retrieval["candidates"][:3]]
    if not matched_records:
        return low_match_answer("当前知识图谱中未找到对应舌脉。", safety)
    title = "、".join(mentions) if mentions else "该舌脉描述"
    return answer_records_reverse(f"在当前知识图谱中，「{title}」可对应以下病证：", matched_records, safety)


def build_comparison_answer(
    records: list[dict[str, Any]],
    route: dict[str, Any],
    retrieval: dict[str, Any],
    safety: dict[str, Any],
) -> dict[str, Any]:
    compare_records = resolve_compare_records(records, route, retrieval)
    if len(compare_records) < 2:
        return low_match_answer("当前描述不足以确定两个可比较的病证或方剂。", safety)

    first, second = compare_records[0], compare_records[1]
    title = f"在当前知识图谱中，可这样区分「{first['disease']}-{first['syndrome']}」和「{second['disease']}-{second['syndrome']}」："
    lines = [
        title,
        f"1. 主症不同\n- {first['syndrome']}：{first['symptoms_text']}。\n- {second['syndrome']}：{second['symptoms_text']}。",
        f"2. 舌脉不同\n- {first['syndrome']}：{first['tongue_pulse_text']}。\n- {second['syndrome']}：{second['tongue_pulse_text']}。",
        f"3. 治法不同\n- {first['syndrome']}：{first['therapy']}。\n- {second['syndrome']}：{second['therapy']}。",
        f"4. 方剂不同\n- {first['syndrome']}：{first['formula']}。\n- {second['syndrome']}：{second['formula']}。",
    ]
    return {
        "reasoning_result": "\n\n".join(lines),
        "medication_advice": "对比结果来自图谱字段：症状、舌脉、治法、方剂和中药。系统不输出剂量，也不建议自行照方用药。",
        "lifestyle_advice": "临床辨证时应把疼痛性质、寒热表现、经血颜色/血块、带下气味、妊娠状态等关键差异补齐。",
        "disclaimer": default_disclaimer(safety),
    }


def build_follow_up_answer(
    query: str,
    records: list[dict[str, Any]],
    route: dict[str, Any],
    retrieval: dict[str, Any],
    safety: dict[str, Any],
) -> dict[str, Any]:
    group = "通用"
    compact = normalize_compact(query)
    if "妊娠" in compact or "怀孕" in compact or "孕" in compact or "胎" in compact:
        group = "妊娠出血" if ("出血" in compact or "见红" in compact) else "通用"
    elif "月经" in compact or "周期" in compact:
        group = "月经不调"
    questions = (load_ontology().get("follow_up_questions") or {}).get(group) or (
        load_ontology().get("follow_up_questions") or {}
    ).get("通用", [])
    candidate_names = [
        f"{item['disease']}-{item['syndrome']}" for item in (retrieval.get("candidates") or [])[:3]
    ]
    prefix = "\n".join(safety.get("messages") or [])
    reasoning = (
        (prefix + "\n\n" if prefix else "")
        + "当前描述信息还不足以稳定辨证。"
        + (f"图谱中暂时可作为候选观察的方向包括：{', '.join(candidate_names)}。" if candidate_names else "")
    )
    return {
        "reasoning_result": reasoning,
        "medication_advice": "在信息不足时不推荐方剂。请先补充关键症状，再由图谱重新匹配疾病-证型-治法-方剂链。",
        "lifestyle_advice": "为了进一步辨证，请补充：\n" + numbered_lines(questions),
        "disclaimer": default_disclaimer(safety),
    }


def build_symptom_reasoning_answer(
    query: str,
    symptoms: list[str],
    tongue_pulse: str,
    retrieval: dict[str, Any],
    safety: dict[str, Any],
) -> dict[str, Any]:
    candidates = retrieval.get("candidates") or []
    if not candidates:
        return low_match_answer("暂未从知识图谱中匹配到足够明确的疾病-证型链路。", safety)

    top = candidates[0]
    basis = format_match_basis(top, symptoms)
    follow_up = build_candidate_follow_ups(top)
    safety_prefix = "\n".join(safety.get("messages") or [])
    reasoning = (
        (safety_prefix + "\n\n" if safety_prefix else "")
        + f"【初步匹配】\n根据当前中医妇科知识图谱，你的描述与「{top['disease']}-{top['syndrome']}」较为相似，"
        + f"匹配度：{top.get('match_level', '中')}（{top.get('match_percent', 0)}%）。\n\n"
        + "【匹配依据】\n"
        + (basis or "当前主要依据为文本相似度和图谱链路弱匹配，建议补充更多症状。")
    )
    chain = (
        "【图谱诊疗链】\n"
        f"疾病：{top['disease']}\n"
        f"证型：{top['syndrome']}\n"
        f"症状：{'、'.join(top['symptoms'])}\n"
        f"舌脉：{'、'.join(top['tongue_pulse'])}\n"
        f"治法：{top['therapy']}\n"
        f"方剂：{top['formula']}\n"
        f"中药：{'、'.join(top['herbs'])}"
    )
    return {
        "reasoning_result": reasoning,
        "medication_advice": chain + "\n\n提示：这里只展示图谱记录，不提供剂量和处方执行建议。",
        "lifestyle_advice": "【还需补充】\n" + numbered_lines(follow_up),
        "disclaimer": default_disclaimer(safety),
    }


def answer_records_reverse(title: str, matched_records: list[dict[str, Any]], safety: dict[str, Any]) -> dict[str, Any]:
    lines = [title]
    for index, record in enumerate(matched_records, start=1):
        lines.append(
            f"{index}. 疾病：{record['disease']}\n"
            f"   证型：{record['syndrome']}\n"
            f"   症状：{record['symptoms_text']}\n"
            f"   舌脉：{record['tongue_pulse_text']}\n"
            f"   治法：{record['therapy']}\n"
            f"   方剂：{record['formula']}\n"
            f"   中药：{record['herbs_text']}"
        )
    return {
        "reasoning_result": "\n\n".join(lines),
        "medication_advice": "以上结果来自当前知识图谱的反向追溯链路，不提供剂量、煎服法或处方执行建议。",
        "lifestyle_advice": "可继续输入具体症状进行相似病证匹配，或输入两个证型进行辨证对比。",
        "disclaimer": default_disclaimer(safety),
    }


def format_match_basis(candidate: dict[str, Any], symptoms: list[str]) -> str:
    basis = []
    for item in candidate.get("matched_basis") or []:
        field = item.get("field", "图谱")
        user = item.get("user") or item.get("graph") or ""
        graph = item.get("graph") or ""
        if not user or not graph:
            continue
        if user == graph:
            basis.append(f"用户描述「{user}」命中图谱{field}「{graph}」。")
        else:
            basis.append(f"用户描述「{user}」对应图谱{field}「{graph}」。")
    if not basis and symptoms:
        basis = [f"已选症状「{symptom}」参与图谱匹配。" for symptom in symptoms[:5]]
    return numbered_lines(unique_keep_order(basis)[:8])


def build_candidate_follow_ups(candidate: dict[str, Any]) -> list[str]:
    questions = []
    matched_tongue = set(candidate.get("matched_tongue_pulse") or [])
    for item in candidate.get("tongue_pulse") or []:
        if item not in matched_tongue:
            questions.append(f"舌脉是否见「{item}」？")
        if len(questions) >= 3:
            break
    matched_symptoms = set(candidate.get("matched_symptoms") or [])
    for symptom in candidate.get("symptoms") or []:
        if symptom not in matched_symptoms:
            questions.append(f"是否伴有「{symptom}」？")
        if len(questions) >= 5:
            break
    if any(key in candidate.get("disease", "") for key in ["胎", "妊娠"]):
        questions.append("是否能正常进食饮水？是否有出血、腹痛加重、尿少或明显乏力？")
    return questions[:6] or ["请补充舌象、脉象和症状持续时间。"]


def generate_recommended_followups(
    retrieval: dict[str, Any],
    safety: dict[str, Any],
    route: dict[str, Any],
    conversation_state: dict[str, Any],
    answer_mode: str = "continue",
) -> list[dict[str, str]]:
    """Generate 3-5 case-specific follow-up questions.

    The questions are intentionally grounded in the current top candidates:
    first reduce risk, then separate close syndromes, then fill missing graph
    fields such as symptoms and tongue/pulse.
    """

    candidates = retrieval.get("candidates") or []
    if not candidates:
        fallback = (load_ontology().get("follow_up_questions") or {}).get("通用", [])
        questions: list[dict[str, str]] = []
        for question in fallback[:5]:
            add_followup(questions, question, "当前候选证型不足，先补齐基础问诊信息。", "通用问诊", "fallback")
        return questions[:5]

    top = candidates[0]
    second = select_contrast_candidate(candidates, top)
    known_text = conversation_state.get("combined_text", "")
    known_symptoms = set(conversation_state.get("mentioned_symptoms") or [])
    known_tongue = set(conversation_state.get("mentioned_tongue_pulse") or [])
    questions: list[dict[str, str]] = []

    if safety.get("level") == "urgent" or top.get("disease") in {"胎漏", "胎动不安", "妊娠恶阻"}:
        add_followup(
            questions,
            "现在是否有出血量增多、腹痛加重、头晕乏力、尿少，或呕吐到不能进食饮水？",
            "发现妊娠相关风险信号，判断是否需要优先线下就医。",
            "安全分诊",
            "risk",
        )

    if second:
        distinction = build_distinction_followup(top, second, known_text)
        if distinction:
            add_followup(questions, *distinction)

    for symptom in top.get("symptoms") or []:
        if symptom in known_symptoms or normalize_compact(symptom) in normalize_compact(known_text):
            continue
        if any(symptom in item.get("question", "") for item in questions):
            continue
        add_followup(
            questions,
            f"是否还有「{symptom}」这个表现？",
            f"补齐「{top['disease']}-{top['syndrome']}」的关键症状证据。",
            f"{top['disease']}-{top['syndrome']}",
            "missing_symptom",
        )
        if len(questions) >= 4:
            break

    for item in top.get("tongue_pulse") or []:
        if item in known_tongue or normalize_compact(item) in normalize_compact(known_text):
            continue
        add_followup(
            questions,
            f"舌脉是否见「{item}」？",
            f"补齐「{top['disease']}-{top['syndrome']}」的舌脉证据。",
            f"{top['disease']}-{top['syndrome']}",
            "missing_tongue_pulse",
        )
        if len(questions) >= 5:
            break

    if len(questions) < 3:
        group_name = "妊娠出血" if top.get("disease") in {"胎漏", "胎动不安"} else top.get("disease", "通用")
        fallback = (load_ontology().get("follow_up_questions") or {}).get(group_name) or (
            load_ontology().get("follow_up_questions") or {}
        ).get("通用", [])
        for question in fallback:
            add_followup(
                questions,
                question,
                f"继续完善「{top['disease']}-{top['syndrome']}」所需问诊信息。",
                f"{top['disease']}-{top['syndrome']}",
                "fallback",
            )
            if len(questions) >= 3:
                break

    if answer_mode == "final" and questions:
        for item in questions:
            item["purpose"] = "最终推理后仍建议确认：" + item["purpose"]

    return questions[:5]


def build_distinction_followup(
    top: dict[str, Any],
    second: dict[str, Any],
    known_text: str,
) -> tuple[str, str, str, str] | None:
    top_unique = first_unknown_term(top.get("symptoms") or [], second.get("symptoms") or [], known_text)
    second_unique = first_unknown_term(second.get("symptoms") or [], top.get("symptoms") or [], known_text)
    if top_unique and second_unique:
        question = f"更明显的是「{top_unique}」，还是「{second_unique}」？"
        purpose = f"区分候选证型「{top['disease']}-{top['syndrome']}」与「{second['disease']}-{second['syndrome']}」。"
        target = f"{top['syndrome']} vs {second['syndrome']}"
        return question, purpose, target, "differentiate"

    top_tongue = first_unknown_term(top.get("tongue_pulse") or [], second.get("tongue_pulse") or [], known_text)
    second_tongue = first_unknown_term(second.get("tongue_pulse") or [], top.get("tongue_pulse") or [], known_text)
    if top_tongue and second_tongue:
        question = f"舌脉更接近「{top_tongue}」，还是「{second_tongue}」？"
        purpose = f"通过舌脉差异区分「{top['syndrome']}」和「{second['syndrome']}」。"
        target = f"{top['syndrome']} vs {second['syndrome']}"
        return question, purpose, target, "differentiate"
    return None


def select_contrast_candidate(candidates: list[dict[str, Any]], top: dict[str, Any]) -> dict[str, Any]:
    if len(candidates) < 2:
        return {}
    same_disease = [
        item
        for item in candidates[1:]
        if item.get("disease") == top.get("disease") and item.get("syndrome") != top.get("syndrome")
    ]
    if same_disease:
        return same_disease[0]
    return candidates[1]


def first_unknown_term(source_terms: list[str], contrast_terms: list[str], known_text: str) -> str:
    contrast = set(contrast_terms)
    compact_known = normalize_compact(known_text)
    for term in source_terms:
        if term in contrast:
            continue
        if normalize_compact(term) in compact_known:
            continue
        return term
    return ""


def add_followup(
    questions: list[dict[str, str]],
    question: str,
    purpose: str,
    target: str,
    question_type: str,
) -> None:
    clean_question = database.normalize_text(question)
    if not clean_question:
        return
    if any(item["question"] == clean_question for item in questions):
        return
    questions.append(
        {
            "question": clean_question,
            "purpose": purpose,
            "target": target,
            "type": question_type,
        }
    )


def normalize_followup_questions(
    items: Any,
    candidates: list[dict[str, Any]],
) -> list[dict[str, str]]:
    if not isinstance(items, list):
        return []
    default_target = ""
    if candidates:
        default_target = f"{candidates[0].get('disease', '')}-{candidates[0].get('syndrome', '')}"
    normalized = []
    for item in items:
        if isinstance(item, str):
            add_followup(normalized, item, "由大模型基于图谱候选证型生成。", default_target, "llm")
        elif isinstance(item, dict):
            add_followup(
                normalized,
                database.normalize_text(item.get("question")),
                database.normalize_text(item.get("purpose")) or "由大模型基于图谱候选证型生成。",
                database.normalize_text(item.get("target")) or default_target,
                database.normalize_text(item.get("type")) or "llm",
            )
        if len(normalized) >= 5:
            break
    return normalized


def resolve_compare_records(
    records: list[dict[str, Any]],
    route: dict[str, Any],
    retrieval: dict[str, Any],
) -> list[dict[str, Any]]:
    mentions = route.get("mentions") or {}
    result = []
    for formula in mentions.get("formulas") or []:
        result.extend(record for record in records if record["formula"] == formula)
    disease_context = first_or_default(mentions.get("diseases"), "")
    if mentions.get("syndromes"):
        for syndrome in mentions["syndromes"]:
            result.extend(
                record
                for record in records
                if record["syndrome"] == syndrome and (not disease_context or record["disease"] == disease_context)
            )
    if len(result) < 2 and disease_context:
        result.extend(record for record in records if record["disease"] == disease_context)
    if len(result) < 2:
        result.extend(candidate_to_record_like(item) for item in (retrieval.get("candidates") or [])[:2])
    deduped = []
    seen = set()
    for record in result:
        key = (record.get("disease"), record.get("syndrome"), record.get("formula"))
        if key in seen:
            continue
        seen.add(key)
        deduped.append(record)
    return deduped


def candidate_to_record_like(candidate: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": candidate.get("record_id", 0),
        "disease": candidate.get("disease", ""),
        "syndrome": candidate.get("syndrome", ""),
        "symptoms_text": "、".join(candidate.get("symptoms") or []),
        "tongue_pulse_text": "、".join(candidate.get("tongue_pulse") or []),
        "therapy": candidate.get("therapy", ""),
        "formula": candidate.get("formula", ""),
        "herbs_text": "、".join(candidate.get("herbs") or []),
    }


def first_or_default(items: list[str] | None, default: str) -> str:
    return items[0] if items else default


def numbered_lines(items: list[str]) -> str:
    return "\n".join(f"{index}. {item}" for index, item in enumerate(items, start=1))


def low_match_answer(message: str, safety: dict[str, Any]) -> dict[str, str]:
    return {
        "reasoning_result": message,
        "medication_advice": "未形成明确方药链路。中药使用需经专业中医师辨证后决定。",
        "lifestyle_advice": "建议补充主诉、症状持续时间、经期/妊娠阶段、舌象和脉象等信息。",
        "disclaimer": default_disclaimer(safety),
    }


def default_disclaimer(safety: dict[str, Any] | None = None) -> str:
    safety_messages = []
    if safety:
        safety_messages = safety.get("messages") or []
    base = "本系统仅基于当前中医妇科知识图谱进行知识问答和辨证相似度分析，不构成诊断或处方。妊娠出血、剧烈腹痛、异常出血、感染表现等情况请及时线下就医。"
    if safety_messages:
        return "\n".join(unique_keep_order(safety_messages + [base]))
    return base


def build_retrieval_trace(
    route: dict[str, Any],
    retrieval: dict[str, Any],
    safety: dict[str, Any],
    llm_used: bool,
    llm_error: str,
    conversation_state: dict[str, Any],
) -> list[dict[str, str]]:
    trace = [
        {
            "layer": "长对话上下文",
            "status": f"{conversation_state.get('history_messages', 0)} 条历史",
            "detail": f"上下文约 {conversation_state.get('context_token_estimate', 0)} token，预算上限 {MAX_CONTEXT_TOKENS} token。",
        },
        {
            "layer": "安全分诊",
            "status": "命中风险" if safety.get("signals") else "未命中高危词",
            "detail": "；".join(safety.get("messages") or ["进入知识图谱问答流程"]),
        },
        {
            "layer": "意图识别",
            "status": route.get("label", "症状辨证"),
            "detail": f"intent={route.get('intent')}",
        },
        {
            "layer": "关键词检索",
            "status": f"{retrieval.get('keyword_hits', 0)} 条候选",
            "detail": "命中疾病、证型、方剂、中药、症状或舌脉实体。",
        },
        {
            "layer": "向量RAG",
            "status": f"{len(retrieval.get('vector_hits') or [])} 条召回",
            "detail": "基于本地字符 n-gram 向量相似度召回诊疗链。",
        },
        {
            "layer": "知识图谱",
            "status": f"{len(retrieval.get('graph_paths') or [])} 条链路",
            "detail": "沿 疾病→证型→症状/舌脉→治法→方剂→中药 组织证据。",
        },
        {
            "layer": "大模型生成",
            "status": "已调用" if llm_used else "未调用/回退",
            "detail": "使用用户配置模型润色答案。" if llm_used else (llm_error or "使用本地图谱规则生成。"),
        },
    ]
    return trace


def call_openai_agent(
    query: str,
    symptoms: list[str],
    tongue_pulse: str,
    records: list[dict[str, Any]],
    route: dict[str, Any],
    retrieval: dict[str, Any],
    safety: dict[str, Any],
    base_summary: dict[str, Any],
    follow_up_questions: list[dict[str, str]],
    conversation_state: dict[str, Any],
    answer_mode: str,
    config: LLMConfig,
) -> tuple[dict[str, str] | None, str]:
    if not config.api_key:
        return None, "未提供 API Key"

    evidence = [
        {
            "疾病": item["disease"],
            "证型": item["syndrome"],
            "匹配度": item.get("match_level"),
            "匹配百分比": item.get("match_percent"),
            "证据": item.get("evidence"),
            "匹配依据": item.get("matched_basis"),
            "图谱路径": item.get("graph_path"),
            "治法": item["therapy"],
            "方剂": item["formula"],
            "中药": item["herbs"],
            "来源": item.get("source"),
        }
        for item in (retrieval.get("candidates") or [])[:3]
    ]
    prompt = {
        "任务": "请把本地图谱检索结果整理成面向用户的中文回答。不得添加图谱外事实。",
        "用户问题": query,
        "已选症状": symptoms,
        "舌脉输入": tongue_pulse,
        "意图": route,
        "安全分诊": safety,
        "回答模式": "继续问诊" if answer_mode == "continue" else "最终推理",
        "问诊状态": {
            "历史消息数": conversation_state.get("history_messages"),
            "上下文token估计": conversation_state.get("context_token_estimate"),
            "已提到症状": conversation_state.get("mentioned_symptoms"),
            "已提到舌脉": conversation_state.get("mentioned_tongue_pulse"),
        },
        "知识图谱候选证据": evidence,
        "本地规则草稿": base_summary,
        "规则生成追问": follow_up_questions,
        "输出质量要求": (
            "回答必须清晰、详细、全面、专业，优先使用结构化小标题。"
            "最终推理模式下要给出完整辨证结论、证据链、鉴别分析、图谱诊疗链、仍需确认的信息和安全提示；"
            "继续问诊模式下要简明说明当前判断并提出高价值追问。"
        ),
        "输出模板": build_llm_output_template(answer_mode),
    }

    messages = [
        {"role": "system", "content": SYSTEM_INSTRUCTIONS},
        {"role": "user", "content": json.dumps(prompt, ensure_ascii=False)},
    ]

    try:
        try:
            content = call_openai_compatible_chat(
                config=config,
                messages=messages,
                response_format={"type": "json_object"},
            )
        except Exception as response_format_exc:
            if is_hard_llm_error(response_format_exc):
                raise
            content = call_openai_compatible_chat(
                config=config,
                messages=messages,
                response_format=None,
            )
    except Exception as exc:
        return None, format_llm_error(exc)

    parsed = parse_json_object(content)
    if not parsed:
        return None, "大模型返回内容不是可解析 JSON，已回退本地图谱规则"

    clean = {}
    for key in ["reasoning_result", "medication_advice", "lifestyle_advice", "disclaimer"]:
        value = parsed.get(key)
        if isinstance(value, str) and value.strip():
            clean[key] = value.strip()
    if isinstance(parsed.get("follow_up_questions"), list):
        clean["follow_up_questions"] = parsed["follow_up_questions"]
    return (clean or None), ""


def build_llm_output_template(answer_mode: str) -> dict[str, str]:
    if answer_mode == "final":
        return {
            "reasoning_result": (
                "使用【最终辨证结论】【核心证据】【鉴别分析】【可信度与局限】组织内容。"
                "必须说明候选疾病-证型、匹配依据、与其他候选的差异，以及哪些信息仍会影响判断。"
            ),
            "medication_advice": (
                "使用【图谱诊疗链】【治法】【方剂】【中药组成】组织内容。"
                "只能列图谱证据中的治法、方剂、中药名称，不给剂量、煎服法或处方执行建议。"
            ),
            "lifestyle_advice": (
                "使用【后续确认】【线下就医建议】【日常观察重点】组织内容。"
                "不得替代临床诊断，重点提示需要补充的月经、疼痛、出血、妊娠、舌脉等信息。"
            ),
            "disclaimer": "安全提示和非诊断声明，若命中风险信号必须放在最前面。",
            "follow_up_questions": "3到5个追问对象，格式为[{question,purpose,target,type}]。",
        }
    return {
        "reasoning_result": "包含【当前判断】和【匹配依据】，或按查询/对比/反查任务直接回答。",
        "medication_advice": "包含【图谱诊疗链】，只能列治法、方剂、中药名称，不给剂量和处方建议。",
        "lifestyle_advice": "包含【还需补充】或进一步辨证问题。",
        "disclaimer": "包含安全提示和非诊断声明。",
        "follow_up_questions": "3到5个追问对象，格式为[{question,purpose,target,type}]；必须贴合候选证型、补缺失信息、区分候选证型或发现风险信号。",
    }


def call_openai_compatible_chat(
    config: LLMConfig,
    messages: list[dict[str, str]],
    response_format: dict[str, str] | None = None,
) -> str:
    payload: dict[str, Any] = {
        "model": config.model,
        "messages": messages,
        "temperature": 0.2,
    }
    if response_format:
        payload["response_format"] = response_format

    request = urllib.request.Request(
        build_chat_completions_url(config.base_url),
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {config.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            response_text = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code}: {detail[:800]}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"connection error: {exc.reason}") from exc
    except TimeoutError as exc:
        raise RuntimeError("timeout") from exc

    try:
        data = json.loads(response_text)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"invalid json response: {response_text[:300]}") from exc

    if isinstance(data, dict) and data.get("error"):
        raise RuntimeError(json.dumps(data["error"], ensure_ascii=False)[:800])

    choices = data.get("choices") if isinstance(data, dict) else None
    if not choices:
        raise RuntimeError(f"empty choices response: {response_text[:300]}")
    first_choice = choices[0] or {}
    message = first_choice.get("message") or {}
    content = message.get("content")
    if isinstance(content, list):
        text_parts = []
        for item in content:
            if isinstance(item, dict):
                text_parts.append(str(item.get("text") or item.get("content") or ""))
            else:
                text_parts.append(str(item))
        content = "\n".join(part for part in text_parts if part)
    if not content:
        content = first_choice.get("text")
    if not content:
        raise RuntimeError(f"empty message content: {response_text[:300]}")
    return str(content)


def build_chat_completions_url(base_url: str) -> str:
    clean_url = (base_url or DEFAULT_BASE_URL).strip().rstrip("/")
    if clean_url.endswith("/chat/completions"):
        return clean_url
    return f"{clean_url}/chat/completions"


def parse_json_object(text: str) -> dict[str, Any] | None:
    text = database.normalize_text(text)
    if not text:
        return None
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.S)
        if not match:
            return None
        try:
            parsed = json.loads(match.group(0))
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None


def format_llm_error(exc: Exception) -> str:
    text = str(exc)
    lower_text = text.lower()
    if "insufficient_quota" in lower_text or "exceeded your current quota" in lower_text or "error code: 429" in lower_text:
        return "大模型调用失败：当前 Key 额度不足或计费不可用，已自动回退本地图谱规则。请更换可用 Key，或关闭“大模型”开关。"
    if "invalid_api_key" in lower_text or "incorrect api key" in lower_text or "401" in lower_text:
        return "大模型调用失败：API Key 无效，已自动回退本地图谱规则。请检查 Key 是否正确。"
    if "404" in lower_text and "model" in lower_text:
        return "大模型调用失败：模型名称不可用，已自动回退本地图谱规则。请检查模型名或 URL。"
    if "connection" in lower_text or "timeout" in lower_text:
        return "大模型调用失败：接口连接超时或 URL 不可达，已自动回退本地图谱规则。"
    return "大模型调用失败，已自动回退本地图谱规则。请检查模型、URL、Key 或网络配置。"


def is_hard_llm_error(exc: Exception) -> bool:
    text = str(exc).lower()
    hard_markers = [
        "insufficient_quota",
        "exceeded your current quota",
        "error code: 429",
        "invalid_api_key",
        "incorrect api key",
        "401",
        "connection",
        "timeout",
    ]
    return any(marker in text for marker in hard_markers)
