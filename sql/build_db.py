# -*- coding: utf-8 -*-
"""把 data/external/records.csv 建模为维表/事实表，导入 SQLite。

records.csv 是给演示工具读的「拼好字符串」宽表（画像用 | 分隔、字段用 \\n 分隔），
直接入库没法 JOIN，也没法做数值聚合。本脚本做三件事：

1. 解析：把字符串列拆成真正的列（城市、等级、GMV、复购率……）；
2. 建模：拆成两张表 ——
     members          维表（每个会员 1 行：年龄段 / 城市 / 品类偏好 / 会员等级）
     monthly_records  事实表（每个会员每月 1 行：订单数 / 客单价 / GMV / 复购率……）
3. 入库：写入 data/external/shop.db（SQLite 单文件库，零配置）。

用法（在项目根目录）：
    python sql/build_db.py
可重复执行，库会被整体重建。

字段说明：
    rate 类字段（复购率/退货率）存的是百分数数值，如 23 表示 23%，方便 AVG 对比。
"""
import csv
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "data" / "external" / "records.csv"
DB_PATH = ROOT / "data" / "external" / "shop.db"


def parse_profile(raw: str) -> dict:
    """'25-34岁 | 深圳 | 数码3C偏好 | PLUS会员' -> 四个维度列。"""
    age, city, category, level = [x.strip() for x in raw.split("|")]
    return {"age_group": age, "city": city,
            "category_pref": category, "member_level": level}


def parse_kv(raw: str) -> dict:
    """'本月订单:13单\\n客单价:¥193...' -> {'本月订单': '13单', ...}。"""
    out = {}
    for line in raw.replace("\\n", "\n").split("\n"):
        if ":" in line:
            key, value = line.split(":", 1)
            out[key.strip()] = value.strip()
    return out


def to_number(raw: str) -> float:
    """'¥2,509' -> 2509.0；'23%' -> 23.0；'13单' -> 13.0；'3/8张' -> 3.0。"""
    raw = raw.split("/")[0]              # 优惠券核销 '3/8张' 取分子
    cleaned = "".join(ch for ch in raw if ch.isdigit() or ch == ".")
    return float(cleaned) if cleaned else 0.0


def load_rows() -> tuple[list[dict], list[dict]]:
    members, records = {}, []
    with open(CSV_PATH, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            mid = row["会员ID"]
            if mid not in members:                      # 维表去重
                members[mid] = {"member_id": mid, **parse_profile(row["会员画像"])}
            kv = parse_kv(row["消费概览"])
            after = parse_kv(row["售后与权益"])
            records.append({
                "member_id": mid,
                "month": row["时间"],                   # '2025-01'
                "orders": to_number(kv["本月订单"]),
                "unit_price": to_number(kv["客单价"]),
                "gmv": to_number(kv["月度GMV"]),
                "repurchase_rate": to_number(kv["复购率"]),
                "return_rate": to_number(after["退货率"]),
                "points": to_number(after["累计积分"]),
            })
    return list(members.values()), records


def main() -> None:
    members, records = load_rows()
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.executescript("""
        DROP TABLE IF EXISTS members;
        DROP TABLE IF EXISTS monthly_records;
        CREATE TABLE members (
            member_id     TEXT PRIMARY KEY,
            age_group     TEXT,
            city          TEXT,
            category_pref TEXT,
            member_level  TEXT
        );
        CREATE TABLE monthly_records (
            member_id       TEXT REFERENCES members(member_id),
            month           TEXT,
            orders          REAL,
            unit_price      REAL,
            gmv             REAL,
            repurchase_rate REAL,   -- 百分数，23 即 23%
            return_rate     REAL,
            points          REAL,
            PRIMARY KEY (member_id, month)
        );
    """)
    cur.executemany(
        "INSERT INTO members VALUES (:member_id, :age_group, :city, :category_pref, :member_level)",
        members)
    cur.executemany(
        "INSERT INTO monthly_records VALUES (:member_id, :month, :orders, :unit_price,"
        " :gmv, :repurchase_rate, :return_rate, :points)",
        records)
    con.commit()
    print(f"建库完成：{DB_PATH}")
    print(f"  members         {len(members)} 行（10 会员维度信息）")
    print(f"  monthly_records {len(records)} 行（10 会员 × 12 个月）")


if __name__ == "__main__":
    main()
