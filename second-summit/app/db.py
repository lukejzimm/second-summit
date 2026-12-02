"""Data access. PostgreSQL owns price and status; MongoDB owns descriptions."""
import logging

import psycopg
from psycopg.rows import dict_row
from pymongo import MongoClient
from pymongo.errors import PyMongoError

from . import config

log = logging.getLogger(__name__)
_mongo = None

ITEM_COLUMNS = """
    SELECT i.item_id, i.sku, i.name, i.price, i.status, i.acquired_on,
           c.category_id, c.name AS category
    FROM items i
    JOIN categories c ON c.category_id = i.category_id
"""


# ---------- PostgreSQL ----------

def pg_connect():
    """Open a short-lived, read-only connection."""
    return psycopg.connect(
        **config.PG_SETTINGS,
        connect_timeout=5,
        options="-c default_transaction_read_only=on -c statement_timeout=5000",
        row_factory=dict_row,
    )


def categories():
    with pg_connect() as conn:
        return conn.execute(
            "SELECT category_id, name FROM categories ORDER BY name"
        ).fetchall()


def featured_items(limit=6):
    with pg_connect() as conn:
        return conn.execute(
            ITEM_COLUMNS
            + " WHERE i.status = 'available'"
            + " ORDER BY i.acquired_on DESC, i.item_id LIMIT %s",
            (limit,),
        ).fetchall()


def search_items(text="", category_id=None, include_sold=False):
    clauses, params = [], []
    if not include_sold:
        clauses.append("i.status = 'available'")
    if category_id is not None:
        clauses.append("i.category_id = %s")
        params.append(category_id)
    if text:
        # Escape LIKE wildcards so a search for "%" means a literal percent sign.
        safe = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        clauses.append("(i.name ILIKE %s OR c.name ILIKE %s)")
        params += [f"%{safe}%"] * 2
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    with pg_connect() as conn:
        return conn.execute(
            ITEM_COLUMNS + where + " ORDER BY i.status, c.name, i.name", params
        ).fetchall()


def get_item(item_id):
    with pg_connect() as conn:
        return conn.execute(
            ITEM_COLUMNS + " WHERE i.item_id = %s", (item_id,)
        ).fetchone()


def insights():
    with pg_connect() as conn:
        stock = conn.execute("""
            SELECT count(*) FILTER (WHERE status = 'available') AS available,
                   count(*) FILTER (WHERE status = 'sold')      AS sold,
                   coalesce(sum(price) FILTER (WHERE status = 'available'), 0)
                       AS list_value
            FROM items
        """).fetchone()
        money = conn.execute("""
            SELECT coalesce(sum(si.sale_price), 0)          AS revenue,
                   coalesce(sum(si.sale_price - i.cost), 0) AS margin,
                   percentile_cont(0.5) WITHIN GROUP (ORDER BY
                       (s.sold_at AT TIME ZONE %s)::date - i.acquired_on
                   ) AS median_days
            FROM sale_items si
            JOIN sales s ON s.sale_id = si.sale_id
            JOIN items i ON i.item_id = si.item_id
        """, (config.TIMEZONE,)).fetchone()
        by_category = conn.execute("""
            SELECT c.name AS label,
                   count(i.item_id) FILTER (WHERE i.status = 'available') AS value
            FROM categories c
            LEFT JOIN items i ON i.category_id = c.category_id
            GROUP BY c.name
            ORDER BY value DESC, c.name
        """).fetchall()
        weekly = conn.execute("""
            SELECT date_trunc('week', s.sold_at AT TIME ZONE %s)::date AS week,
                   count(*) AS units,
                   sum(si.sale_price) AS revenue
            FROM sales s
            JOIN sale_items si ON si.sale_id = s.sale_id
            GROUP BY week
            ORDER BY week
        """, (config.TIMEZONE,)).fetchall()
        available_ids = [
            row["item_id"] for row in conn.execute(
                "SELECT item_id FROM items WHERE status = 'available'"
            )
        ]
    return {**stock, **money, "by_category": by_category,
            "weekly": weekly, "available_ids": available_ids}


# ---------- MongoDB ----------

def mongo():
    """One client per worker process, created on first use."""
    global _mongo
    if _mongo is None:
        if not config.MONGO_URI:
            raise PyMongoError("MONGO_URI is not set")
        _mongo = MongoClient(config.MONGO_URI, serverSelectionTimeoutMS=5000)
    return _mongo[config.MONGO_DATABASE]


def profiles(item_ids):
    """Return {item_id: profile}, or None if MongoDB cannot be reached."""
    try:
        cursor = mongo().gear_profiles.find(
            {"item_id": {"$in": list(item_ids)}}, {"_id": 0}
        )
        return {doc["item_id"]: doc for doc in cursor}
    except (PyMongoError, ValueError):
        # Log the error type only: messages can include connection details.
        log.error("MongoDB read failed", exc_info=False)
        return None


# ---------- Health ----------

def check_postgres():
    try:
        with pg_connect() as conn:
            conn.execute("SELECT 1 FROM items LIMIT 1")
        return True
    except psycopg.Error as err:
        log.error("PostgreSQL health check failed: %s", type(err).__name__)
        return False


def check_mongo():
    try:
        mongo().gear_profiles.find_one({}, {"_id": 1})
        return True
    except (PyMongoError, ValueError) as err:
        log.error("MongoDB health check failed: %s", type(err).__name__)
        return False
