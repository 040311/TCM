# -*- coding: utf-8 -*-
"""Import cases_fields.xlsx into SQLite and export a structured case table."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

CURRENT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CURRENT_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend import database
from backend.case_excel_importer import MERGED_OUTPUT_CSV, MERGED_OUTPUT_XLSX, import_case_excel


def main() -> None:
    parser = argparse.ArgumentParser(description="Import clinical case Excel data into the TCM gynecology database.")
    parser.add_argument("--path", help="Path to cases_fields.xlsx")
    parser.add_argument("--replace", action="store_true", help="replace previously imported rows from the same Excel path")
    args = parser.parse_args()

    with database.get_connection() as conn:
        database.create_schema(conn)
        count = import_case_excel(conn, args.path, replace_existing=args.replace)
        pruned_count = database.prune_orphan_entities(conn)
        card_count = database.ensure_entity_card_descriptions(conn)
        if count:
            database.log_operation(
                conn,
                "database.import_case_excel",
                {"path": args.path or str(database.CASE_EXCEL_PATH), "count": count},
            )
        if card_count:
            database.log_operation(conn, "database.ensure_entity_cards", {"count": card_count})
        if pruned_count:
            database.log_operation(conn, "database.prune_orphan_entities", {"count": pruned_count})

    print(f"导入病例结构化记录：{count} 条")
    print(f"清理孤立知识节点：{pruned_count} 个")
    print(f"补全知识名片说明：{card_count} 个")
    print(f"结构化 CSV：{MERGED_OUTPUT_CSV}")
    print(f"结构化 Excel：{MERGED_OUTPUT_XLSX}")
    print(f"数据库：{database.DB_PATH}")


if __name__ == "__main__":
    main()
