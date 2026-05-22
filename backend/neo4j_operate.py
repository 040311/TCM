# -*- coding: utf-8 -*-
from __future__ import annotations

import os

from py2neo import Graph, Node, NodeMatcher, Relationship


class TCMGynNeo4j:
    """Neo4j helper for the TCM gynecology knowledge graph."""

    def __init__(self, clear: bool = False):
        self.graph = Graph(
            os.getenv("NEO4J_URI", "bolt://localhost:7687"),
            auth=(
                os.getenv("NEO4J_USER", "neo4j"),
                os.getenv("NEO4J_PASSWORD", "1379ljz+"),
            ),
        )
        self.matcher = NodeMatcher(self.graph)
        if clear:
            self.graph.delete_all()
        print("Neo4j 连接成功。")

    def create_unique_node(self, node_label: str, node_name: str, **properties):
        if not node_name or str(node_name).lower() == "nan":
            return None
        node = Node(node_label, name=str(node_name).strip(), **properties)
        self.graph.merge(node, node_label, "name")
        return self.matcher.match(node_label, name=str(node_name).strip()).first()

    def create_relation(self, start_node, rel_type: str, end_node):
        if not start_node or not end_node:
            return None
        rel = Relationship(start_node, rel_type, end_node)
        self.graph.merge(rel)
        return rel
