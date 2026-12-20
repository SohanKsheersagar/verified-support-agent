"""Local commerce adapter. Constrain every customer read to its authenticated owner."""

import json
import time
from datetime import datetime, timezone, timedelta

from app.commerce.records import Line
from app.settings import ROOT

PROFILES = ("C01", "C02", "C04", "C05")


def today():
    return datetime.now(timezone.utc).date()


def seed_store(db):
    anchor = today()

    def date(days):
        return (anchor - timedelta(days=days)).isoformat()

    for order in json.loads((ROOT / "data/store.json").read_text()):
        key = order["id"]
        inserted = db.execute(
            """INSERT INTO orders VALUES (?,?,?,?,?) ON CONFLICT(id) DO NOTHING""",
            (key, order["customer"], order["membership"], date(order["age"]), "USD"),
        )
        if not inserted.rowcount:
            continue
        for number, line in enumerate(order["lines"], 1):
            line_id = f"{key}-{number}"
            delivered = date(line["delivered"]) if "delivered" in line else None
            status = line.get("status", "Delivered")
            db.execute(
                """INSERT INTO order_lines VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (
                    line_id,
                    key,
                    line["item"],
                    line["qty"],
                    line["cents"],
                    int(line.get("final_sale", False)),
                    "Parcel " + str(number),
                    status,
                    delivered,
                    None if status == "Processing" else f"TRK-{line_id}",
                ),
            )
            if "refund" in line:
                case = "R-" + line_id
                db.execute(
                    """INSERT INTO service_cases(id,line_id,kind,quantity,reason,state,fee_cents,
                    policy_version,created) VALUES (?,?, 'return',1,'damaged','inspected',0,'RET-v1',?)""",
                    (case, line_id, time.time() - 86400 * 5),
                )
                db.execute(
                    "INSERT INTO refunds VALUES (?,?,?,?,?)",
                    ("RF-" + line_id, case, line["cents"], line["refund"], date(3)),
                )


def lines(db, customer_id, order_id=None, line_id=None, lock=False):
    sql = """SELECT l.*,o.membership,o.placed,o.currency FROM order_lines l
           JOIN orders o ON o.id=l.order_id WHERE o.customer_id=?"""
    params = [customer_id]
    if order_id:
        sql += " AND o.id=?"
        params.append(order_id)
    if line_id:
        sql += " AND l.id=?"
        params.append(line_id)
    sql += " ORDER BY o.placed DESC,l.id"
    if lock and db.postgres:
        sql += " FOR UPDATE OF l"
    rows = db.all(sql, params)
    if not rows:
        return []
    indexed = {row["id"]: row for row in rows}
    for row in rows:
        row["cases"] = []
    cases = db.all(
        """SELECT s.line_id,s.id,s.kind,s.quantity,s.state,s.fee_cents,
                     r.status AS refund_status,r.cents AS refund_cents,r.updated
                     FROM service_cases s JOIN order_lines l ON l.id=s.line_id
                     JOIN orders o ON o.id=l.order_id LEFT JOIN refunds r ON r.case_id=s.id
                     WHERE o.customer_id=? ORDER BY s.created""",
        (customer_id,),
    )
    for case in cases:
        if case["line_id"] in indexed:
            indexed[case["line_id"]]["cases"].append(case)
    return [Line.model_validate(row).model_dump() for row in rows]
