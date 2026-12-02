"""
ChainGuard Database Dependency Mapper Service
Inspects SQLite tables, primary keys, foreign keys, and unique indexes using PRAGMA commands
to construct a verifiable entity-relationship dependency graph (1:1, 1:N, M:N when evidenced).
Gracefully handles standalone tables that have no foreign keys.
"""

import os
from typing import Dict, Any, List, Optional
from config import Config
from database import ConnectionManager
from models import ConnectionModel
from services.alert_center import SmartAlertCenter


class DatabaseDependencyMapper:
    """Builds table dependency graphs and relationship metadata from actual SQLite schemas."""

    @classmethod
    def inspect_dependencies(cls, connection_id: Optional[int] = None, use_system_db: bool = False) -> Dict[str, Any]:
        """
        Inspects a SQLite database and returns nodes (tables + columns + PKs + FKs),
        edges (FK relationships with verified cardinality), and many-to-many junction summaries.
        """
        if use_system_db or not connection_id:
            cfg = {
                "id": None,
                "name": "ChainGuard System Metadata DB",
                "db_type": "sqlite",
                "database_name": os.path.basename(Config.SQLITE_PATH),
                "file_path": Config.SQLITE_PATH,
            }
        else:
            profile = ConnectionModel.get_by_id(int(connection_id))
            if not profile:
                raise ValueError(f"Database connection ID {connection_id} not found.")
            if (profile.get("db_type") or "sqlite").lower() != "sqlite":
                raise ValueError("Database Dependency Mapper currently supports SQLite connections.")
            fp = profile.get("file_path") or ""
            if fp and fp != ":memory:" and not os.path.exists(fp):
                SmartAlertCenter.raise_alert(
                    alert_type="CONNECTION_FAILED",
                    severity="CRITICAL",
                    title=f"Database File Missing: {profile.get('name')}",
                    message=f"Cannot map dependencies because SQLite file '{fp}' was not found.",
                    source_entity=profile.get("database_name") or profile.get("name"),
                )
                raise FileNotFoundError(f"SQLite database file not found: {fp}")
            cfg = {
                "id": profile["id"],
                "name": profile["name"],
                "db_type": "sqlite",
                "database_name": profile.get("database_name") or os.path.basename(fp),
                "file_path": fp,
            }

        conn = ConnectionManager.get_connection_for_config(cfg, read_only=True)
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name ASC;"
            )
            table_names = [r["name"] for r in cur.fetchall()]

            nodes: List[Dict[str, Any]] = []
            edges: List[Dict[str, Any]] = []
            fk_source_tables = set()
            fk_target_tables = set()

            table_details: Dict[str, Dict[str, Any]] = {}

            for tname in table_names:
                safe_t = tname.replace('"', '""')
                cur.execute(f'PRAGMA table_info("{safe_t}");')
                col_rows = cur.fetchall()
                pks = [c["name"] for c in sorted(col_rows, key=lambda x: x["pk"]) if c["pk"] > 0]

                cur.execute(f'PRAGMA index_list("{safe_t}");')
                unique_single_cols = set()
                unique_composite_sets: List[set] = []
                for idx in cur.fetchall():
                    if not idx["unique"]:
                        continue
                    safe_idx = idx["name"].replace('"', '""')
                    cur.execute(f'PRAGMA index_info("{safe_idx}");')
                    idx_cols = [ir["name"] for ir in cur.fetchall() if ir["name"]]
                    if len(idx_cols) == 1:
                        unique_single_cols.add(idx_cols[0])
                    elif len(idx_cols) > 1:
                        unique_composite_sets.append(set(idx_cols))

                cur.execute(f'PRAGMA foreign_key_list("{safe_t}");')
                fks = cur.fetchall()
                fk_cols = {fk["from"] for fk in fks}

                try:
                    cur.execute(f'SELECT COUNT(*) AS cnt FROM "{safe_t}";')
                    row_count = cur.fetchone()["cnt"]
                except Exception:
                    row_count = 0

                columns_meta = []
                for c in col_rows:
                    cname = c["name"]
                    columns_meta.append({
                        "name": cname,
                        "type": (c["type"] or "TEXT").upper(),
                        "is_pk": c["pk"] > 0,
                        "is_fk": cname in fk_cols,
                        "is_notnull": bool(c["notnull"]),
                        "is_unique": cname in unique_single_cols or (len(pks) == 1 and cname == pks[0]),
                    })

                node_obj = {
                    "table_name": tname,
                    "row_count": row_count,
                    "primary_keys": pks,
                    "columns": columns_meta,
                    "foreign_key_count": len(fks),
                }
                nodes.append(node_obj)
                table_details[tname] = {
                    "pks": set(pks),
                    "unique_single": unique_single_cols,
                    "unique_composite": unique_composite_sets,
                    "fks": [dict(fk) for fk in fks],
                    "columns": [c["name"] for c in columns_meta],
                }

                # Build verified direct FK edges
                for fk in fks:
                    from_col = fk["from"]
                    to_table = fk["table"]
                    to_col = fk["to"] or (table_details.get(to_table, {}).get("pks") and next(iter(table_details[to_table]["pks"]))) or "id"

                    # Determine cardinality strictly from actual schema constraints:
                    # 1:1 if the child FK column is itself the sole PK of child table OR has a single-column UNIQUE constraint
                    is_unique_fk = (len(pks) == 1 and from_col == pks[0]) or (from_col in unique_single_cols)
                    cardinality = "1:1" if is_unique_fk else "1:N"
                    relationship_label = "One-to-One" if is_unique_fk else "One-to-Many"

                    fk_source_tables.add(tname)
                    fk_target_tables.add(to_table)

                    edges.append({
                        "id": f"{tname}.{from_col}->{to_table}.{to_col}",
                        "from_table": tname,
                        "from_column": from_col,
                        "to_table": to_table,
                        "to_column": to_col,
                        "cardinality": cardinality,
                        "relationship_label": relationship_label,
                        "on_update": fk["on_update"],
                        "on_delete": fk["on_delete"],
                    })

            # Detect verified Many-to-Many (M:N) bridge/junction tables from actual schema FKs
            many_to_many: List[Dict[str, Any]] = []
            for tname, info in table_details.items():
                fks = info["fks"]
                if len(fks) >= 2:
                    fk_col_set = {fk["from"] for fk in fks}
                    distinct_targets = []
                    for fk in fks:
                        if fk["table"] not in distinct_targets and fk["table"] != tname:
                            distinct_targets.append(fk["table"])

                    if len(distinct_targets) >= 2:
                        # Confirmed junction if composite PK or composite UNIQUE covers >= 2 FK cols,
                        # or all non-PK columns are FKs
                        pk_covers_fks = len(info["pks"] & fk_col_set) >= 2
                        uniq_covers_fks = any(len(u & fk_col_set) >= 2 for u in info["unique_composite"])
                        mostly_fks = len(fk_col_set) >= max(2, len(info["columns"]) - 1)
                        if pk_covers_fks or uniq_covers_fks or mostly_fks:
                            many_to_many.append({
                                "junction_table": tname,
                                "left_table": distinct_targets[0],
                                "right_table": distinct_targets[1],
                                "cardinality": "M:N",
                                "relationship_label": "Many-to-Many",
                                "via_columns": list(fk_col_set),
                            })

            connected_tables = fk_source_tables | fk_target_tables
            standalone_tables = [n["table_name"] for n in nodes if n["table_name"] not in connected_tables]

            return {
                "connection_id": cfg["id"],
                "connection_name": cfg["name"],
                "database_name": cfg["database_name"],
                "table_count": len(nodes),
                "relationship_count": len(edges),
                "many_to_many_count": len(many_to_many),
                "standalone_count": len(standalone_tables),
                "has_foreign_keys": len(edges) > 0,
                "nodes": nodes,
                "edges": edges,
                "many_to_many": many_to_many,
                "standalone_tables": standalone_tables,
            }
        finally:
            conn.close()
