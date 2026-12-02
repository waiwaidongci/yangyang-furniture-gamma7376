from uuid import uuid4

from psycopg.types.json import Jsonb


FIELDS = "id, donation_id, aliases, reason, created_by, created_at"
LISTING = """r.id, r.donation_id, r.aliases, r.reason, r.created_at, u.username AS registered_by"""


def register(conn, donation_id, aliases, reason, actor_id):
    """Insert a retraction; a repeated donation number merges new aliases."""
    created = conn.execute(
        f"""INSERT INTO retractions(id,donation_id,aliases,reason,created_by)
        VALUES (%s,%s,%s,%s,%s) ON CONFLICT(donation_id) DO NOTHING RETURNING {FIELDS}""",
        (uuid4(), donation_id, Jsonb(aliases), reason, actor_id),
    ).fetchone()
    if created:
        return created, True, list(aliases)
    row = conn.execute(
        f"SELECT {FIELDS} FROM retractions WHERE donation_id=%s FOR UPDATE", (donation_id,),
    ).fetchone()
    added = sorted(set(aliases) - set(row["aliases"]))
    if added:
        merged = sorted(set(row["aliases"]) | set(aliases))
        row = conn.execute(
            f"UPDATE retractions SET aliases=%s WHERE donation_id=%s RETURNING {FIELDS}",
            (Jsonb(merged), donation_id),
        ).fetchone()
    return row, False, added


def retrieve(conn, retraction_id):
    return conn.execute(
        f"""SELECT {LISTING} FROM retractions r
        LEFT JOIN users u ON u.id=r.created_by WHERE r.id=%s""",
        (retraction_id,),
    ).fetchone()


def latest(conn, limit, offset):
    return conn.execute(
        f"""SELECT {LISTING} FROM retractions r
        LEFT JOIN users u ON u.id=r.created_by
        ORDER BY r.created_at DESC, r.id DESC LIMIT %s OFFSET %s""",
        (limit, offset),
    ).fetchall()


def registry(conn):
    return conn.execute(
        f"""SELECT {LISTING} FROM retractions r
        LEFT JOIN users u ON u.id=r.created_by ORDER BY r.created_at, r.id"""
    ).fetchall()
