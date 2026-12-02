"""Exclude withdrawn donation records from every batch they appear in.

The donation point retracts trial-wash records by donation number. The same
physical item may have been renumbered and scattered across several batches,
so each registry entry carries the donation number plus every known alias.
"""


def entry_ids(entry):
    return {entry["donation_id"], *entry["aliases"]}


def exclude(rows, registry):
    """Remove withdrawn records; every other row keeps its place.

    Returns the surviving rows together with the basis of the exclusion for
    the run report: which registry entries applied and which record IDs were
    removed.
    """
    record_ids = {row["id"] for row in rows}
    removed, applied = set(), []
    for entry in registry:
        hits = entry_ids(entry) & record_ids
        if hits:
            applied.append(str(entry["id"]))
            removed |= hits
    kept = [row for row in rows if row["id"] not in removed]
    basis = {
        "applied_retraction_ids": sorted(applied),
        "removed_record_ids": sorted(removed),
        "source_rows": len(rows),
        "effective_rows": len(kept),
    }
    return kept, basis
