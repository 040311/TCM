# -*- coding: utf-8 -*-
"""Build the Neo4j knowledge graph from the normalized SQLite triples."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

CURRENT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CURRENT_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from api import traditional_chinese_medicine
from backend import database
from backend.graph_projection import build_projection
from backend.knowledge_enrichment import TREATMENT_EXPLANATIONS, load_herb_image_manifest
from backend.neo4j_operate import TCMGynNeo4j


def build_knowledge_graph(clear: bool = False) -> None:
    database.init_database(explanations=traditional_chinese_medicine)
    database.apply_knowledge_enrichment(TREATMENT_EXPLANATIONS, load_herb_image_manifest())
    with database.get_connection() as conn:
        database.ensure_entity_card_descriptions(conn)
    neo4j_client = TCMGynNeo4j(clear=clear)

    projected_nodes, projected_edges = build_projection(database.get_all_diagnosis_records())

    created_nodes = {}
    for key, node in projected_nodes.items():
        detail = database.get_entity_detail(node.name) or {}
        properties = {
            "description": detail.get("description") or node.description,
            "source": "证型中心聚合图谱",
        }
        for prop_name in ("image_url", "image_source", "image_page"):
            if detail.get(prop_name):
                properties[prop_name] = detail[prop_name]
        created_nodes[key] = neo4j_client.create_unique_node(
            node.entity_type,
            node.name,
            **properties,
        )

    for edge in projected_edges:
        if edge.source not in created_nodes or edge.target not in created_nodes:
            continue
        start = neo4j_client.create_unique_node(
            edge.source[0],
            edge.source[1],
        )
        end = neo4j_client.create_unique_node(
            edge.target[0],
            edge.target[1],
        )
        neo4j_client.create_relation(start, edge.predicate, end)

    print(f"构建完成：已向 Neo4j 写入 {len(projected_nodes)} 个节点、{len(projected_edges)} 条聚合关系。")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Neo4j graph for TCM gynecology diagnosis data.")
    parser.add_argument("--clear", action="store_true", help="clear all Neo4j data before import")
    args = parser.parse_args()
    build_knowledge_graph(clear=args.clear)


if __name__ == "__main__":
    main()
