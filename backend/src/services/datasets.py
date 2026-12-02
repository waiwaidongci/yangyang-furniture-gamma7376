import hashlib
import json

from src.database import pool
from src.domain.contract import MIN_ROWS, normalize
from src.enums import RunState, Verdict
from src.errors import Problem
from src.models import audit, datasets, reviews, runs
from src.services import retractions


def prepare(data):
    try:
        rows = normalize([row.model_dump() for row in data.rows])
    except ValueError as error:
        raise Problem(422, "invalid_observations", str(error)) from None
    if len(rows) < MIN_ROWS:
        raise Problem(422, "insufficient_rows", f"This project requires at least {MIN_ROWS} observations.")
    checksum = hashlib.sha256(
        json.dumps(rows, sort_keys=True, separators=(",", ":"), allow_nan=False).encode(),
    ).hexdigest()
    return rows, checksum


def ingest(data, actor_id):
    rows, checksum = prepare(data)
    with pool.connection() as conn:
        item, created = datasets.insert(conn, data.name, checksum, rows, actor_id)
        if item["checksum"] != checksum:
            raise Problem(409, "dataset_name_conflict", "That name already identifies different observations.")
        if created:
            audit.record(conn, actor_id, "dataset.ingested", item["id"], {"rows": len(rows), "checksum": checksum})
    return item


def detail(dataset_id):
    with pool.connection() as conn:
        record = datasets.retrieve(conn, dataset_id)
    if record is None:
        raise Problem(404, "dataset_missing", "Observation batch was not found.")
    return {**record, "preview": record["rows"][:5]}


def list_batches(limit, offset):
    with pool.connection() as conn:
        return datasets.latest(conn, limit, offset)


def _batch_status(run, review, superseded):
    if run is None:
        return "no_run"
    if run["state"] != RunState.SUCCEEDED:
        return run["state"]
    if superseded:
        return "withheld_retraction"
    if review is None:
        return "pending_review"
    if review["verdict"] == Verdict.REJECT:
        return "rejected"
    return "approved"


def handoff_status(dataset_id):
    """Per-batch read-back of the handoff status and its basis."""
    with pool.connection() as conn:
        dataset = datasets.retrieve(conn, dataset_id)
        if dataset is None:
            raise Problem(404, "dataset_missing", "Observation batch was not found.")
        run = runs.latest_for_dataset(conn, dataset_id)
        review = reviews.retrieve(conn, run["id"]) if run else None
        report = (run or {}).get("report") or {}
        applied = set((report.get("retraction") or {}).get("applied_retraction_ids", []))
        withdrawn = [
            {
                "id": entry["id"],
                "donation_id": entry["donation_id"],
                "aliases": entry["aliases"],
                "reason": entry["reason"],
                "registered_by": entry["registered_by"],
                "registered_at": entry["created_at"],
                "matched_record_ids": entry["matched_record_ids"],
                "applied_in_latest_run": str(entry["id"]) in applied,
            }
            for entry in retractions.affecting_dataset(conn, dataset_id)
        ]
        superseded = bool(
            run and run["state"] == RunState.SUCCEEDED
            and any(not entry["applied_in_latest_run"] for entry in withdrawn)
        )
    status = _batch_status(run, review, superseded)
    run_block = None
    if run is not None:
        run_block = {
            "id": run["id"], "state": run["state"],
            "created_at": run["created_at"], "finished_at": run["finished_at"],
            "metrics": report.get("metrics"), "handoff": report.get("handoff"),
            "retraction": report.get("retraction"),
            "superseded": superseded, "publishable": status == "approved",
            "review": review,
        }
    return {
        "dataset_id": dataset["id"], "name": dataset["name"], "status": status,
        "retractions": withdrawn, "run": run_block,
    }
