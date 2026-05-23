# -*- coding: utf-8 -*-
from __future__ import annotations

import os
from typing import Any

from flask import Flask, g, jsonify, render_template, request

from api import traditional_chinese_medicine
from backend import database
from backend.auth import auth_required, init_auth_app
from backend.data_cleanup import cleanup_database
from backend.knowledge_enrichment import TREATMENT_EXPLANATIONS, load_herb_image_manifest
from backend.management import manage_bp
from backend.qa_agent import (
    get_agent_workflow,
    get_llm_defaults,
    get_qa_input_options,
    get_recommended_questions,
    run_diagnosis_agent,
)

try:
    from py2neo import Graph
except Exception:  # Neo4j is optional at app startup.
    Graph = None  # type: ignore


app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "tcm_gyn_2025")

HERB_IMAGES = load_herb_image_manifest()
init_auth_app(
    app,
    explanations=traditional_chinese_medicine,
    treatment_explanations=TREATMENT_EXPLANATIONS,
    herb_images=HERB_IMAGES,
)
app.register_blueprint(manage_bp)


def api_ok(data: Any = None, msg: str = "success", code: int = 200):
    return jsonify({"code": code, "msg": msg, "message": msg, "data": data})


def api_error(msg: str, status: int = 500):
    return jsonify({"code": status, "msg": msg, "message": msg}), status


def get_neo4j_graph():
    if Graph is None:
        return None
    try:
        neo4j_graph = Graph(
            os.getenv("NEO4J_URI", "bolt://localhost:7687"),
            auth=(
                os.getenv("NEO4J_USER", "neo4j"),
                os.getenv("NEO4J_PASSWORD", "1379ljz+"),
            ),
        )
        neo4j_graph.run("RETURN 1").data()
        return neo4j_graph
    except Exception:
        return None


def get_home_stats() -> dict[str, int]:
    stats = database.get_database_stats(conn=g.user_db)
    graph_data = database.get_graph_data(conn=g.user_db)
    if graph_data and graph_data.get("nodes"):
        stats["entities"] = len(graph_data.get("nodes", []))
        stats["triples"] = len(graph_data.get("links", []))
    return stats


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/explanation/<name>")
@auth_required
def get_explanation(name):
    explanation = database.get_explanation(name, conn=g.user_db) or traditional_chinese_medicine.get(name)
    if not explanation:
        return api_error("未找到相关解释", 404)
    return api_ok(explanation)


@app.route("/api/entity/detail/<name>")
@auth_required
def get_entity_detail(name):
    detail = database.get_entity_detail(name, conn=g.user_db)
    if not detail:
        explanation = traditional_chinese_medicine.get(name)
        if not explanation:
            return api_error("未找到相关知识详情", 404)
        detail = {
            "name": name,
            "type": "名词",
            "description": explanation,
            "image_url": "",
            "image_source": "",
            "image_page": "",
            "source": "本地名词解释",
        }
    return api_ok(detail)


@app.route("/api/stats")
@auth_required
def get_stats():
    return api_ok(get_home_stats())


@app.route("/api/symptoms")
@auth_required
def get_symptoms():
    return api_ok(database.list_symptoms(conn=g.user_db))


@app.route("/api/qa/options")
@auth_required
def qa_options():
    return api_ok(get_qa_input_options(conn=g.user_db))


@app.route("/api/qa/llm-defaults")
@auth_required
def qa_llm_defaults():
    return api_ok(get_llm_defaults())


@app.route("/api/qa/recommendations")
@auth_required
def qa_recommendations():
    return api_ok(get_recommended_questions())


@app.route("/api/qa/workflow")
@auth_required
def qa_workflow():
    return api_ok(get_agent_workflow())


@app.route("/api/database/rebuild", methods=["POST"])
@auth_required
def rebuild_database():
    database.init_database(rebuild=True, explanations=traditional_chinese_medicine, conn=g.user_db)
    database.apply_knowledge_enrichment(TREATMENT_EXPLANATIONS, HERB_IMAGES, conn=g.user_db)
    cleanup_database(conn=g.user_db)
    return api_ok(get_home_stats(), "数据库已根据本地 CSV 和名词解释重建")


@app.route("/api/graph/data")
@auth_required
def get_graph_data():
    sqlite_data = database.get_graph_data(conn=g.user_db)
    if sqlite_data["nodes"]:
        return api_ok(sqlite_data, "已使用 SQLite 本地图谱数据")
    return api_error("暂无图谱数据，请先重建本地数据库。", 503)


@app.route("/api/graph/filter/<name>")
@auth_required
def filter_graph_data(name):
    depth = request.args.get("depth", default=2, type=int)
    sqlite_data = database.filter_graph_by_name(name, depth=max(1, min(depth, 3)), conn=g.user_db)
    if sqlite_data["nodes"]:
        return api_ok(sqlite_data, "已使用 SQLite 本地图谱数据")
    return api_error(f"未找到「{name}」相关图谱数据", 404)


@app.route("/api/qa/search", methods=["POST"])
@auth_required
def qa_search():
    payload = request.get_json(silent=True) or {}
    keyword = (payload.get("keyword") or "").strip()
    search_type = payload.get("searchType", "all")
    match_mode = payload.get("matchMode", "fuzzy")
    match_mode = "exact" if match_mode == "precise" else match_mode

    if not keyword:
        return api_error("关键词不能为空", 400)

    results = database.search_entities(keyword, search_type, match_mode, conn=g.user_db)
    if not results:
        return api_error(f"未找到与「{keyword}」相关的知识点", 404)
    return api_ok(results)


@app.route("/api/qa/agent", methods=["POST"])
@auth_required
def qa_agent():
    payload = request.get_json(silent=True) or {}
    user_description = (payload.get("question") or payload.get("userDescription") or "").strip()
    symptoms = payload.get("symptoms") or []
    tongue_pulse = (payload.get("tonguePulse") or "").strip()
    history = payload.get("history") or []
    qa_mode = payload.get("qaMode") or payload.get("mode") or "auto"
    answer_mode = payload.get("answerMode") or payload.get("answer_mode") or "continue"
    llm_config = {
        "enabled": payload.get("useLLM", payload.get("llmEnabled", True)),
        "apiKey": payload.get("apiKey") or payload.get("openaiApiKey") or "",
        "baseUrl": payload.get("baseUrl") or payload.get("openaiBaseUrl") or "",
        "model": payload.get("model") or payload.get("openaiModel") or "",
    }

    if not user_description and not symptoms and not tongue_pulse and not history:
        return api_error("请至少输入患者描述、症状或舌脉信息", 400)

    result = run_diagnosis_agent(
        user_description,
        symptoms,
        tongue_pulse,
        use_llm=bool(llm_config["enabled"]),
        history=history,
        llm_config=llm_config,
        qa_mode=qa_mode,
        answer_mode=answer_mode,
        conn=g.user_db,
    )
    return api_ok(result, "推理完成")


@app.route("/api/qa/reason", methods=["POST"])
@auth_required
def qa_reason():
    """Backward-compatible endpoint for the old symptom-select reasoning UI."""
    payload = request.get_json(silent=True) or {}
    symptoms = payload.get("symptoms") or []
    tongue_pulse = (payload.get("tonguePulse") or "").strip()
    if not symptoms and not tongue_pulse:
        return api_error("请选择至少一个症状或填写舌脉信息", 400)

    result = run_diagnosis_agent("", symptoms, tongue_pulse, conn=g.user_db)
    legacy_items = []
    for item in result["candidates"][:3]:
        legacy_items.append(
            {
                "disease": item["disease"],
                "syndrome": item["syndrome"],
                "symptoms": item["symptoms"],
                "tongue_pulse": item["tongue_pulse"],
                "therapy": [item["therapy"]] if item.get("therapy") else [],
                "formula": [item["formula"]] if item.get("formula") else [],
                "herbs": item["herbs"],
                "summary": result["summary"],
                "session_id": result["session_id"],
            }
        )
    return api_ok(legacy_items, "推理成功")


@app.route("/api/collection/add", methods=["POST"])
@auth_required
def add_collection():
    payload = request.get_json(silent=True) or {}
    session_id = payload.get("sessionId") or payload.get("session_id")
    summary = payload.get("summary") or {}

    if session_id:
        session = database.get_qa_session(int(session_id), conn=g.user_db)
        if not session:
            return api_error("问答记录不存在，无法收藏", 404)
        answer = session["answer"]
        summary = answer.get("summary", {})
        user_description = answer.get("user_description") or session.get("user_description") or "未填写"
        favorite_id = database.add_favorite_from_summary(
            user_description=user_description,
            reasoning_result=summary.get("reasoning_result", ""),
            medication_advice=summary.get("medication_advice", ""),
            lifestyle_advice=summary.get("lifestyle_advice", ""),
            summary=summary,
            qa_session_id=int(session_id),
            conn=g.user_db,
        )
        return api_ok({"id": favorite_id}, "收藏成功")

    case_data = payload.get("caseData") or {}
    if not summary and isinstance(case_data, dict):
        summary = case_data.get("summary") or case_data

    if not summary:
        return api_error("收藏数据不能为空", 400)

    favorite_id = database.add_favorite_from_summary(
        user_description=summary.get("user_description", payload.get("userDescription", "未填写")),
        reasoning_result=summary.get("reasoning_result", summary.get("syndrome", "")),
        medication_advice=summary.get("medication_advice", summary.get("formula", "")),
        lifestyle_advice=summary.get("lifestyle_advice", ""),
        summary=summary,
        qa_session_id=None,
        conn=g.user_db,
    )
    return api_ok({"id": favorite_id}, "收藏成功")


@app.route("/api/collection/list")
@auth_required
def get_collections():
    return api_ok(database.list_favorites(conn=g.user_db), "获取成功")


@app.route("/api/collection/delete/<int:favorite_id>", methods=["DELETE"])
@auth_required
def delete_collection(favorite_id):
    if not database.delete_favorite(favorite_id, conn=g.user_db):
        return api_error("收藏项不存在", 404)
    return api_ok({"id": favorite_id}, "删除成功")


def neo4j_full_graph() -> dict[str, list[dict[str, Any]]] | None:
    neo4j_graph = get_neo4j_graph()
    if neo4j_graph is None:
        return None
    try:
        nodes_result = neo4j_graph.run(
            """
            MATCH (n)
            RETURN labels(n)[0] AS label, n.name AS name, id(n) AS id,
                   coalesce(n.image_url, '') AS image_url,
                   coalesce(n.image_page, '') AS image_page
            """
        ).data()
        rels_result = neo4j_graph.run(
            """
            MATCH (a)-[r]->(b)
            RETURN id(a) AS source, id(b) AS target, type(r) AS relationship
            """
        ).data()
        nodes = [
            {
                "id": int(node["id"]),
                "name": node["name"],
                "category": node["label"],
                "label": node["label"],
                "image_url": node.get("image_url", ""),
                "image_page": node.get("image_page", ""),
            }
            for node in nodes_result
            if node.get("name")
        ]
        links = [
            {"source": int(rel["source"]), "target": int(rel["target"]), "name": rel["relationship"]}
            for rel in rels_result
        ]
        return {"nodes": nodes, "links": links}
    except Exception:
        return None


def neo4j_filter_graph(name: str) -> dict[str, list[dict[str, Any]]] | None:
    neo4j_graph = get_neo4j_graph()
    if neo4j_graph is None:
        return None
    try:
        start_rows = neo4j_graph.run(
            """
            MATCH (n)
            WHERE n.name CONTAINS $name
            RETURN id(n) AS id
            LIMIT 5
            """,
            name=name,
        ).data()
        start_ids = [row["id"] for row in start_rows]
        if not start_ids:
            return None

        result = neo4j_graph.run(
            """
            MATCH (start)
            WHERE id(start) IN $start_ids
            MATCH path=(start)-[*0..3]-(n)
            WITH collect(DISTINCT path) AS paths
            UNWIND paths AS p
            UNWIND nodes(p) AS node
            WITH collect(DISTINCT node) AS nodes, paths
            UNWIND paths AS p2
            UNWIND relationships(p2) AS rel
            RETURN
                [node IN nodes | {
                    id:id(node),
                    name:node.name,
                    label:labels(node)[0],
                    image_url:coalesce(node.image_url, ''),
                    image_page:coalesce(node.image_page, '')
                }] AS nodes,
                collect(DISTINCT {source:id(startNode(rel)), target:id(endNode(rel)), name:type(rel)}) AS links
            """,
            start_ids=start_ids,
        ).data()
        if not result:
            return None
        nodes = [
            {
                "id": int(node["id"]),
                "name": node["name"],
                "category": node["label"],
                "label": node["label"],
                "image_url": node.get("image_url", ""),
                "image_page": node.get("image_page", ""),
            }
            for node in result[0]["nodes"]
            if node.get("name")
        ]
        links = [
            {"source": int(link["source"]), "target": int(link["target"]), "name": link["name"]}
            for link in result[0]["links"]
        ]
        return {"nodes": nodes, "links": links}
    except Exception:
        return None


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
