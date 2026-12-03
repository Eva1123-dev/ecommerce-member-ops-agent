# -*- coding: utf-8 -*-
"""执行 sql/queries.sql 里的每条查询并打印结果（演示/自测用）。

用法（在项目根目录）：
    python sql/build_db.py     # 先建库
    python sql/run_queries.py  # 再跑查询
"""
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "external" / "shop.db"
SQL_PATH = Path(__file__).with_name("queries.sql")


def split_queries(sql_text: str):
    """按分号切分，丢弃纯注释块，保留每条语句前的说明注释首行作为标题。"""
    for block in sql_text.split(";"):
        block = block.strip()
        if not block or all(line.startswith("--") or not line.strip() for line in block.splitlines()):
            continue
        title = next((line.lstrip("- ").strip() for line in block.splitlines()
                      if line.strip().startswith("--") and not line.strip().startswith("--    ")), "查询")
        yield title, block


def main() -> None:
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    for title, query in split_queries(SQL_PATH.read_text(encoding="utf-8")):
        print("=" * 70)
        print(f"▶ {title}")
        rows = con.execute(query).fetchall()
        if not rows:
            print("（无结果）")
            continue
        cols = rows[0].keys()
        widths = [max(len(str(c)), *(len(str(r[c])) for r in rows[:8])) for c in cols]
        print(" | ".join(str(c).ljust(w) for c, w in zip(cols, widths)))
        print("-+-".join("-" * w for w in widths))
        for r in rows[:8]:                                  # 每条只打印前 8 行
            print(" | ".join(str(r[c]).ljust(w) for c, w in zip(cols, widths)))
        if len(rows) > 8:
            print(f"... 共 {len(rows)} 行")


if __name__ == "__main__":
    main()
