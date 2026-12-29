from __future__ import annotations

import json
from pathlib import Path

from scripts.evidence_receipts import compute_file_sha256
from scripts.route_resolver import CLASS_CONFIDENCE_THRESHOLDS
from scripts.sync_from_upstream import pin


def current_mapping_specimen_fixture(root: Path, destination: Path) -> Path:
    receipt = json.loads(
        (root / "references" / "calibrated-evidence.json").read_text(encoding="utf-8")
    )
    receipt["source_revision"] = pin(root / "UPSTREAM")
    receipt["canonical_mapping_revision"] = compute_file_sha256(
        root / "references" / "decision-routing.json"
    )
    receipt["class_thresholds"] = dict(CLASS_CONFIDENCE_THRESHOLDS)
    receipt["provenance"]["evaluator_run_id"] = "fixture:test-only-current-mapping-gates"
    destination.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return destination
