from src.database import pool
from src.models import audit, retractions


def _item(row):
    return {
        "id": row["id"],
        "donation_id": row["donation_id"],
        "aliases": row["aliases"],
        "reason": row["reason"],
        "registered_by": row["registered_by"],
        "registered_at": row["created_at"],
    }


def _record_ids(conn, dataset_id):
    rows = conn.execute(
        "SELECT elem->>'id' AS rid FROM datasets d, jsonb_array_elements(d.rows) AS elem WHERE d.id=%s",
        (dataset_id,),
    ).fetchall()
    return {row["rid"] for row in rows}


def _impact(conn, ids):
    """Batches and runs currently holding any of the withdrawn record IDs."""
    matched, dataset_ids = set(), []
    for dataset in conn.execute("SELECT id FROM datasets ORDER BY created_at, id").fetchall():
        hits = _record_ids(conn, dataset["id"]) & ids
        if hits:
            dataset_ids.append(dataset["id"])
            matched |= hits
    run_ids = []
    if dataset_ids:
        run_ids = [row["id"] for row in conn.execute(
            "SELECT id FROM runs WHERE dataset_id = ANY(%s) ORDER BY created_at, id", (dataset_ids,),
        ).fetchall()]
    return {"dataset_ids": dataset_ids, "run_ids": run_ids, "matched_record_ids": sorted(matched)}


def register(data, actor_id):
    aliases = sorted(set(data.aliases))
    with pool.connection() as conn:
        row, created, added = retractions.register(conn, data.donation_id, aliases, data.reason, actor_id)
        item = _item(retractions.retrieve(conn, row["id"]))
        impact = _impact(conn, {item["donation_id"], *item["aliases"]})
        if created:
            audit.record(conn, actor_id, "retraction.registered", row["id"], {
                "donation_id": item["donation_id"], "aliases": item["aliases"],
                "affected_datasets": [str(dataset_id) for dataset_id in impact["dataset_ids"]],
                "affected_runs": [str(run_id) for run_id in impact["run_ids"]],
            })
        elif added:
            audit.record(conn, actor_id, "retraction.extended", row["id"], {
                "donation_id": item["donation_id"], "added_aliases": added,
                "affected_datasets": [str(dataset_id) for dataset_id in impact["dataset_ids"]],
                "affected_runs": [str(run_id) for run_id in impact["run_ids"]],
            })
    return {**item, "created": created, "affected": impact}


def list_retractions(limit, offset):
    with pool.connection() as conn:
        return [_item(row) for row in retractions.latest(conn, limit, offset)]


def affecting_dataset(conn, dataset_id):
    """Registry entries whose withdrawn IDs appear in this batch."""
    record_ids = _record_ids(conn, dataset_id)
    hits = []
    for row in retractions.registry(conn):
        matched = sorted({row["donation_id"], *row["aliases"]} & record_ids)
        if matched:
            hits.append({**row, "matched_record_ids": matched})
    return hits


def affecting_run(conn, run):
    """Withdrawals touching the run's batch that its computation did not apply.

    A run applies exactly the registry entries visible when it was claimed, so
    anything registered afterwards leaves its estimates invalidated.
    """
    report = run.get("report") or {}
    applied = set((report.get("retraction") or {}).get("applied_retraction_ids", []))
    return [
        entry for entry in affecting_dataset(conn, run["dataset_id"])
        if str(entry["id"]) not in applied
    ]
