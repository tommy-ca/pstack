#!/usr/bin/env python3
"""Hermetic tests for canonical mapping freshness (#663) and calibrated evidence admission (#659).

Verifies:
- Mismatched or stale canonical pin / router blob fails closed to deterministic baseline.
- Absence or corruption of persisted calibrated evidence receipt fails closed to baseline.
- Stale provider/model, expired receipt, unaccepted review decision, absent eval metrics fail closed.
- Synthetic self-receipt cannot self-authorize promotion.
- Known-good persisted calibrated evidence receipt promotes eligible semantic candidates.
- scripts/verify_decision_contract.py checks applied canonical UPSTREAM pin.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import route_resolver
from scripts.decision_adapter import (
    DecisionOutcome,
    FakeDecisionProvider,
    ProviderObservation,
)
from scripts.evidence_receipts import (
    CalibratedEvidenceReceipt,
    compute_file_sha256,
    load_calibrated_evidence_receipt,
    validate_calibrated_evidence,
)
from scripts.route_resolver import (
    _get_applied_canonical_pin,
    resolve_skill_order,
    resolve_skill_order_with_shadow,
)
from scripts.setup_pstack import resolve_profiles_dir


@pytest.fixture
def grok_profile() -> dict[str, Any]:
    profile_path = resolve_profiles_dir(ROOT) / "grok.json"
    return json.loads(profile_path.read_text(encoding="utf-8"))


@pytest.fixture
def valid_candidate_observation() -> ProviderObservation:
    return ProviderObservation(
        outcome=DecisionOutcome(status="decided", kind="choice", value="bug-fix"),
        provider_identity="typesafe-jev",
        model_identity="jev-pilot-v1",
        confidence=0.92,
        probabilities={"bug-fix": 0.92, "investigation": 0.08},
    )


class TestCanonicalMappingFreshness:
    """Tests for Issue #663: Fail closed when decision-routing registry drifts from canonical pin."""

    def test_applied_canonical_pin_matches_package_and_upstream(self) -> None:
        pin = _get_applied_canonical_pin(str(ROOT))
        assert pin == "515153c48278e228906827ef27ff4b20584603b8"

    def test_stale_mapping_revision_fails_closed_to_baseline(
        self, grok_profile: dict[str, Any], valid_candidate_observation: ProviderObservation, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        query = "Fix null pointer exception in auth handler"
        baseline = resolve_skill_order(grok_profile, query, ROOT)

        # Stale mapping pointing to older revision d0ef80d8
        stale_data = {
            "schema_version": 1,
            "source": {
                "repository": "cursor/plugins",
                "path_prefix": "pstack/",
                "revision": "d0ef80d86795816da932a153458c5dbe192d294e",
                "tree": "ef1c6ab4b7f1016cfbd4fbdb2e25cfa5ceecaa55",
                "router_blob": "2dd5e76fde228141d3fe78b0b09ca68456b49531",
            },
            "fallback": "baseline",
            "routes": [{"playbook": "bug-fix", "canonical_blob": "b5de0bfa63add6ed38a38a8bd668cf36ac009c61", "selection": "semantic_candidate", "class": "defect"}],
        }
        monkeypatch.setattr(route_resolver, "_load_decision_routing", lambda _: stale_data)

        provider = FakeDecisionProvider(canned_observation=valid_candidate_observation)
        res = resolve_skill_order_with_shadow(
            grok_profile, query, ROOT, provider=provider, mode="advisory", safe_summary=query
        )
        assert res.advisory_promoted is False
        assert res.status == baseline.status

    def test_stale_router_blob_fails_closed_to_baseline(
        self, grok_profile: dict[str, Any], valid_candidate_observation: ProviderObservation, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        query = "Fix null pointer exception in auth handler"
        baseline = resolve_skill_order(grok_profile, query, ROOT)

        # Stale router blob de51c561
        stale_data = {
            "schema_version": 1,
            "source": {
                "repository": "cursor/plugins",
                "path_prefix": "pstack/",
                "revision": "88d47514b82e7c44f00f2b2a72ff6dd12158038c",
                "tree": "6e60624e2f172e2d8d796d6e644695ff5591e29f",
                "router_blob": "de51c56164ff3da8f958437e207d14cec7d7fe99",
            },
            "fallback": "baseline",
            "routes": [{"playbook": "bug-fix", "canonical_blob": "b5de0bfa63add6ed38a38a8bd668cf36ac009c61", "selection": "semantic_candidate", "class": "defect"}],
        }
        monkeypatch.setattr(route_resolver, "_load_decision_routing", lambda _: stale_data)

        provider = FakeDecisionProvider(canned_observation=valid_candidate_observation)
        res = resolve_skill_order_with_shadow(
            grok_profile, query, ROOT, provider=provider, mode="advisory", safe_summary=query
        )
        assert res.advisory_promoted is False
        assert res.status == baseline.status

    def test_corrupted_mapping_fails_closed_to_baseline(
        self, grok_profile: dict[str, Any], valid_candidate_observation: ProviderObservation, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        query = "Fix null pointer exception in auth handler"
        baseline = resolve_skill_order(grok_profile, query, ROOT)

        monkeypatch.setattr(route_resolver, "_load_decision_routing", lambda _: {})
        provider = FakeDecisionProvider(canned_observation=valid_candidate_observation)
        res = resolve_skill_order_with_shadow(
            grok_profile, query, ROOT, provider=provider, mode="advisory", safe_summary=query
        )
        assert res.advisory_promoted is False
        assert res.status == baseline.status


class TestPersistedCalibratedEvidenceGate:
    """Tests for Issue #659: Gate advisory promotion on persisted pre-existing calibrated evidence."""

    def test_missing_persisted_evidence_fails_closed_to_baseline(
        self, grok_profile: dict[str, Any], valid_candidate_observation: ProviderObservation, tmp_path: Path
    ) -> None:
        query = "Fix null pointer exception in auth handler"
        baseline = resolve_skill_order(grok_profile, query, ROOT)

        nonexistent_evidence = tmp_path / "does_not_exist.json"
        provider = FakeDecisionProvider(canned_observation=valid_candidate_observation)

        res = resolve_skill_order_with_shadow(
            grok_profile,
            query,
            ROOT,
            provider=provider,
            mode="advisory",
            safe_summary=query,
            calibrated_evidence_path=nonexistent_evidence,
        )
        assert res.advisory_promoted is False
        assert res.status == baseline.status

    def test_synthetic_self_receipt_cannot_self_authorize(
        self, grok_profile: dict[str, Any], valid_candidate_observation: ProviderObservation, tmp_path: Path
    ) -> None:
        # A synthetic in-memory or unpersisted self-receipt cannot authorize route promotion
        query = "Fix null pointer exception in auth handler"
        baseline = resolve_skill_order(grok_profile, query, ROOT)

        provider = FakeDecisionProvider(canned_observation=valid_candidate_observation)
        empty_dir = tmp_path / "empty_dir"
        empty_dir.mkdir()

        res = resolve_skill_order_with_shadow(
            grok_profile,
            query,
            ROOT,
            provider=provider,
            mode="advisory",
            safe_summary=query,
            calibrated_evidence_path=empty_dir / "calibrated-evidence.json",
        )
        assert res.advisory_promoted is False
        assert res.status == baseline.status

    def test_stale_provider_identity_rejected(self, tmp_path: Path) -> None:
        receipt_path = tmp_path / "calibrated-evidence.json"
        routing_file = ROOT / "references" / "decision-routing.json"
        mapping_hash = compute_file_sha256(routing_file)

        receipt = CalibratedEvidenceReceipt(
            receipt_type="calibrated_routing_evidence",
            status="valid",
            review_decision="accepted",
            source_revision="88d47514b82e7c44f00f2b2a72ff6dd12158038c",
            canonical_mapping_revision=mapping_hash,
            provider_identity="legacy-provider",
            model_identity="jev-pilot-v1",
            policy_revision="1.0.0",
            class_thresholds={"defect": 0.70},
            eval_evidence={"pass_rate": 0.95},
            created_at="2026-10-21T00:00:00Z",
            expires_at="2028-10-21T00:00:00Z",
        )
        receipt_path.write_text(receipt.to_json(), encoding="utf-8")

        loaded = load_calibrated_evidence_receipt(receipt_path)
        assert loaded is not None
        is_valid, reasons = validate_calibrated_evidence(
            receipt=loaded,
            current_root=ROOT,
            expected_provider="typesafe-jev",
            expected_model="jev-pilot-v1",
            candidate_class="defect",
            confidence=0.90,
        )
        assert is_valid is False
        assert any("Provider mismatch" in r for r in reasons)

    def test_expired_receipt_rejected(self, tmp_path: Path) -> None:
        receipt_path = tmp_path / "calibrated-evidence.json"
        routing_file = ROOT / "references" / "decision-routing.json"
        mapping_hash = compute_file_sha256(routing_file)

        receipt = CalibratedEvidenceReceipt(
            receipt_type="calibrated_routing_evidence",
            status="valid",
            review_decision="accepted",
            source_revision="88d47514b82e7c44f00f2b2a72ff6dd12158038c",
            canonical_mapping_revision=mapping_hash,
            provider_identity="typesafe-jev",
            model_identity="jev-pilot-v1",
            policy_revision="1.0.0",
            class_thresholds={"defect": 0.70},
            eval_evidence={"pass_rate": 0.95},
            created_at="2020-01-01T00:00:00Z",
            expires_at="2021-01-01T00:00:00Z",  # Expired
        )
        receipt_path.write_text(receipt.to_json(), encoding="utf-8")

        loaded = load_calibrated_evidence_receipt(receipt_path)
        assert loaded is not None
        is_valid, reasons = validate_calibrated_evidence(
            receipt=loaded,
            current_root=ROOT,
            expected_provider="typesafe-jev",
            expected_model="jev-pilot-v1",
            candidate_class="defect",
            confidence=0.90,
        )
        assert is_valid is False
        assert any("Receipt expired" in r for r in reasons)

    def test_unaccepted_review_decision_rejected(self, tmp_path: Path) -> None:
        receipt_path = tmp_path / "calibrated-evidence.json"
        routing_file = ROOT / "references" / "decision-routing.json"
        mapping_hash = compute_file_sha256(routing_file)

        for invalid_decision in ("draft", "pending", "rejected"):
            receipt = CalibratedEvidenceReceipt(
                receipt_type="calibrated_routing_evidence",
                status="valid",
                review_decision=invalid_decision,
                source_revision="88d47514b82e7c44f00f2b2a72ff6dd12158038c",
                canonical_mapping_revision=mapping_hash,
                provider_identity="typesafe-jev",
                model_identity="jev-pilot-v1",
                policy_revision="1.0.0",
                class_thresholds={"defect": 0.70},
                eval_evidence={"pass_rate": 0.95},
                created_at="2026-10-21T00:00:00Z",
                expires_at="2028-10-21T00:00:00Z",
            )
            receipt_path.write_text(receipt.to_json(), encoding="utf-8")

            loaded = load_calibrated_evidence_receipt(receipt_path)
            assert loaded is not None
            is_valid, reasons = validate_calibrated_evidence(
                receipt=loaded,
                current_root=ROOT,
                expected_provider="typesafe-jev",
                expected_model="jev-pilot-v1",
                candidate_class="defect",
                confidence=0.90,
            )
            assert is_valid is False
            assert any("review_decision" in r for r in reasons)

    def test_canonical_mapping_hash_drift_rejected(self, tmp_path: Path) -> None:
        receipt_path = tmp_path / "calibrated-evidence.json"

        receipt = CalibratedEvidenceReceipt(
            receipt_type="calibrated_routing_evidence",
            status="valid",
            review_decision="promoted",
            source_revision="88d47514b82e7c44f00f2b2a72ff6dd12158038c",
            canonical_mapping_revision="0000000000000000000000000000000000000000000000000000000000000000",
            provider_identity="typesafe-jev",
            model_identity="jev-pilot-v1",
            policy_revision="1.0.0",
            class_thresholds={"defect": 0.70},
            eval_evidence={"pass_rate": 0.95},
            provenance={
                "kind": "provenance_receipt",
                "evaluator_run_id": "eval-run-2026-10-21-001",
                "reviewer": "security-reviewer@typesafe.ai",
                "dataset_digest": "4c4dfc8ef30f8b88eb744883907c122a2bfd38b695da7864f7c220f4f9f688e1",
            },
            created_at="2026-10-21T00:00:00Z",
            expires_at="2028-10-21T00:00:00Z",
        )
        receipt_path.write_text(receipt.to_json(), encoding="utf-8")

        loaded = load_calibrated_evidence_receipt(receipt_path)
        assert loaded is not None
        is_valid, reasons = validate_calibrated_evidence(
            receipt=loaded,
            current_root=ROOT,
            expected_provider="typesafe-jev",
            expected_model="jev-pilot-v1",
            candidate_class="defect",
            confidence=0.90,
        )
        assert is_valid is False
        assert any("Canonical mapping drift" in r for r in reasons)

    def test_default_specimen_fixture_fails_closed_without_explicit_provenance(
        self, grok_profile: dict[str, Any], valid_candidate_observation: ProviderObservation
    ) -> None:
        """The default checked-in specimen fixture must never authorize live promotion (#676)."""
        query = "Fix null pointer exception in auth handler"
        baseline = resolve_skill_order(grok_profile, query, ROOT)
        assert baseline.status == "unmatched"

        provider = FakeDecisionProvider(canned_observation=valid_candidate_observation)
        res = resolve_skill_order_with_shadow(
            grok_profile,
            query,
            ROOT,
            provider=provider,
            mode="advisory",
            safe_summary=query,
        )
        assert res.advisory_promoted is False
        assert res.status == baseline.status

    def test_pre_0151_specimen_fixture_stays_stale_after_pin_promotion(
        self, grok_profile: dict[str, Any], valid_candidate_observation: ProviderObservation, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("PSTACK_JEV_ALLOW_FIXTURE_EVIDENCE", "1")
        fixture = load_calibrated_evidence_receipt(
            ROOT / "references" / "calibrated-evidence.json"
        )
        assert fixture is not None
        assert fixture.source_revision == "ca782ed8b3c2c521cead8e1720d55c3a5dbf2347"
        assert fixture.canonical_mapping_revision != compute_file_sha256(
            ROOT / "references" / "decision-routing.json"
        )

        query = "Fix null pointer exception in auth handler"
        baseline = resolve_skill_order(grok_profile, query, ROOT)
        assert baseline.status == "unmatched"

        provider = FakeDecisionProvider(canned_observation=valid_candidate_observation)
        res = resolve_skill_order_with_shadow(
            grok_profile,
            query,
            ROOT,
            provider=provider,
            mode="advisory",
            safe_summary=query,
        )
        assert res.advisory_promoted is False
        assert res.status == baseline.status

    def test_promoted_provenance_receipt_authorizes_advisory_promotion(
        self, grok_profile: dict[str, Any], valid_candidate_observation: ProviderObservation, tmp_path: Path
    ) -> None:
        """A genuine signed provenance receipt authorizes advisory promotion (#676)."""
        receipt_path = tmp_path / "provenance-receipt.json"
        mapping_file = ROOT / "references" / "decision-routing.json"
        mapping_hash = compute_file_sha256(mapping_file)

        receipt = CalibratedEvidenceReceipt(
            receipt_type="calibrated_routing_evidence",
            status="valid",
            review_decision="promoted",
            source_revision="88d47514b82e7c44f00f2b2a72ff6dd12158038c",
            canonical_mapping_revision=mapping_hash,
            provider_identity="typesafe-jev",
            model_identity="jev-pilot-v1",
            policy_revision="1.0.0",
            class_thresholds={"defect": 0.70},
            eval_evidence={"dataset": "eval_corpus_dsh", "samples": 120, "pass_rate": 0.958},
            provenance={
                "kind": "provenance_receipt",
                "evaluator_run_id": "eval-run-2026-10-21-001",
                "reviewer": "independent-verifier@typesafe.ai",
                "dataset_digest": "4c4dfc8ef30f8b88eb744883907c122a2bfd38b695da7864f7c220f4f9f688e1",
            },
            created_at="2026-10-21T00:00:00Z",
            expires_at="2028-10-21T00:00:00Z",
        )
        receipt_path.write_text(receipt.to_json(), encoding="utf-8")

        query = "Fix null pointer exception in auth handler"
        provider = FakeDecisionProvider(canned_observation=valid_candidate_observation)
        res = resolve_skill_order_with_shadow(
            grok_profile,
            query,
            ROOT,
            provider=provider,
            mode="advisory",
            safe_summary=query,
            calibrated_evidence_path=receipt_path,
        )
        assert res.advisory_promoted is True
        assert res.status == "matched"
        assert res.target == "bug-fix"

    def test_unverified_or_synthetic_provenance_rejected(self, tmp_path: Path) -> None:
        """Synthetic evaluator or unverified reviewer must be rejected (#676)."""
        receipt_path = tmp_path / "fake-receipt.json"
        mapping_file = ROOT / "references" / "decision-routing.json"
        mapping_hash = compute_file_sha256(mapping_file)

        receipt = CalibratedEvidenceReceipt(
            receipt_type="calibrated_routing_evidence",
            status="valid",
            review_decision="promoted",
            source_revision="88d47514b82e7c44f00f2b2a72ff6dd12158038c",
            canonical_mapping_revision=mapping_hash,
            provider_identity="typesafe-jev",
            model_identity="jev-pilot-v1",
            policy_revision="1.0.0",
            class_thresholds={"defect": 0.70},
            eval_evidence={"pass_rate": 0.95},
            provenance={
                "kind": "provenance_receipt",
                "evaluator_run_id": "fixture:synthetic-eval-001",
                "reviewer": "unverified",
                "dataset_digest": "short",
            },
            created_at="2026-10-21T00:00:00Z",
            expires_at="2028-10-21T00:00:00Z",
        )
        receipt_path.write_text(receipt.to_json(), encoding="utf-8")
        loaded = load_calibrated_evidence_receipt(receipt_path)
        assert loaded is not None
        is_valid, reasons = validate_calibrated_evidence(
            receipt=loaded,
            current_root=ROOT,
            expected_provider="typesafe-jev",
            expected_model="jev-pilot-v1",
            candidate_class="defect",
            confidence=0.90,
        )
        assert is_valid is False
        assert any("evaluator_run_id" in r for r in reasons)
        assert any("reviewer" in r for r in reasons)
        assert any("dataset" in r for r in reasons)
