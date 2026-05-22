# -*- coding: utf-8 -*-
"""Sync enriched descriptions and herb image paths to existing Neo4j nodes."""

from __future__ import annotations

import os
import sys
from pathlib import Path

CURRENT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CURRENT_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from py2neo import Graph

from api import traditional_chinese_medicine
from backend import database
from backend.knowledge_enrichment import TREATMENT_EXPLANATIONS, load_herb_image_manifest


def sync_to_neo4j() -> None:
    database.init_database(explanations=traditional_chinese_medicine)
    database.apply_knowledge_enrichment(TREATMENT_EXPLANATIONS, load_herb_image_manifest())

    graph = Graph(
        os.getenv("NEO4J_URI", "bolt://localhost:7687"),
        auth=(
            os.getenv("NEO4J_USER", "neo4j"),
            os.getenv("NEO4J_PASSWORD", "1379ljz+"),
        ),
    )

    with database.get_connection() as conn:
        rows = conn.execute(
            """
            SELECT name, entity_type, COALESCE(description, '') AS description,
                   COALESCE(properties_json, '{}') AS properties_json
            FROM entities
            WHERE entity_type IN ('治法', '中药', '疾病', '证型', '方剂')
            """
        ).fetchall()

    updated = 0
    for row in rows:
        props = database._json_loads(row["properties_json"])
        payload = {
            "name": row["name"],
            "description": row["description"],
            "image_url": props.get("image_url", ""),
            "image_source": props.get("image_source", ""),
            "image_page": props.get("image_page", ""),
        }
        result = graph.run(
            """
            MATCH (n {name: $name})
            SET n.description = CASE WHEN $description <> '' THEN $description ELSE n.description END,
                n.image_url = $image_url,
                n.image_source = $image_source,
                n.image_page = $image_page
            RETURN count(n) AS c
            """,
            **payload,
        ).data()
        updated += int(result[0]["c"]) if result else 0

    print(f"Neo4j enrichment synced, updated node matches: {updated}")


if __name__ == "__main__":
    sync_to_neo4j()
