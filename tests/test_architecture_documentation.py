"""Pin the architecture guide to the current schema/profile/transport contract.

These tests are intentionally small and source-derived. They check that a reader
can find the current guide and that its factual, enumerable claims agree with
the files checked out on this exact PR head. They do NOT certify native execution,
JEV privacy, live API support, or the correctness of advisory admission.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.setup_pstack import resolve_profiles_dir

ARCH = ROOT / "docs" / "architecture" / "harness-adapters-and-jev-2026-10-20.md"


def _doc() -> str:
    return ARCH.read_text(encoding="utf-8")


def _relative_link_targets(text: str) -> list[str]:
    """Repository-relative link targets, skipping URLs, mail links, and anchors."""
    targets = []
    for match in re.findall(r"\]\(([^)]+)\)", text):
        if match.startswith(("http://", "https://", "mailto:", "#")):
            continue
        relative = match.split("#", 1)[0]
        if relative:
            targets.append(relative.removeprefix("./"))
    return targets


def test_architecture_is_linked_from_readme_and_porting_guide() -> None:
    root_readme = (ROOT / "README.md").read_text(encoding="utf-8")
    porting = (ROOT / "docs" / "guide" / "12-porting.md").read_text(encoding="utf-8")
    assert "./docs/architecture/harness-adapters-and-jev-2026-10-20.md" in root_readme
    assert "../architecture/harness-adapters-and-jev-2026-10-20.md" in porting
    assert "Historical Batch 2 acceptance matrix" in porting


def test_current_schema_inventory_matches_documented_schema_names() -> None:
    discovered = {p.name for p in (ROOT / "schemas").glob("*.schema.json")}
    documented = set(re.findall(r"`([a-z-]+\.schema\.json)`", _doc()))
    assert discovered == documented, (
        f"documented schema inventory drift: missing={discovered - documented}, "
        f"not shipped={documented - discovered}"
    )


def test_host_support_table_reflects_actual_profiles() -> None:
    table = dict(re.findall(
        r"^\|\s*`([a-z][a-z0-9:-]*)`\s*\|[^\n]*?\|\s*"
        r"`(candidate|mapped|packaged|verified|supported)`\s*\|",
        _doc(),
        re.MULTILINE,
    ))
    profiles = {
        json.loads(path.read_text(encoding="utf-8"))["host"]:
        json.loads(path.read_text(encoding="utf-8"))["support_state"]
        for path in resolve_profiles_dir(ROOT).glob("*.json")
    }
    assert table == profiles, f"documented host states must match live profile declarations: {table=} {profiles=}"
    package = json.loads((ROOT / "pstack.package.json").read_text(encoding="utf-8"))
    assert set(package["host_targets"]) <= set(table), "shipped targets missing from host table"


def test_current_pin_and_historical_architecture_pin_are_not_conflated() -> None:
    desc = json.loads((ROOT / "pstack.package.json").read_text(encoding="utf-8"))
    canonical = (ROOT / "UPSTREAM").read_text(encoding="utf-8")
    assert f"tree {desc['upstream_pin']}" in canonical
    assert desc["version"] == "0.15.51-preview.0"
    assert "ca782ed8b3c2c521cead8e1720d55c3a5dbf2347" in _doc()
    assert "0.15.48-preview.0" in _doc()


def test_documented_relative_links_resolve_within_repository() -> None:
    text = _doc()
    for match in re.findall(r"\]\(([^)]+)\)", text):
        if match.startswith(("http://", "https://", "mailto:", "#")):
            continue
        relative = match.split("#", 1)[0]
        if not relative:
            continue
        target = (ARCH.parent / relative).resolve()
        assert target.is_relative_to(ROOT.resolve()), f"documentation path escapes repository: {match}"
        assert target.exists(), f"architecture documentation references missing path: {match}"


def test_jev_implementation_caveats_remain_explicit() -> None:
    decision_source = (ROOT / "scripts" / "decision_adapter.py").read_text(encoding="utf-8")
    doc = _doc()
    assert "import urllib.request" in decision_source
    assert "urllib" in doc
    assert "default" in doc.lower() and "OFF" in doc
    assert "Choice-only" in doc
    # Every current high-risk JEV caveat must have an owner, rather than appearing
    # to be solved by this documentation change or by a historical closed issue.
    for issue in ("#658", "#659", "#660", "#663", "#664"):
        assert issue in doc


def test_localized_readmes_link_paths_that_exist() -> None:
    """A README link is a promise: a renamed or deleted guide fails here."""
    for name in ("README.md", "README.zh-CN.md"):
        readme = ROOT / name
        for relative in _relative_link_targets(readme.read_text(encoding="utf-8")):
            target = (readme.parent / relative).resolve()
            assert target.is_relative_to(ROOT.resolve()), f"{name} link escapes repository: {relative}"
            assert target.exists(), f"{name} links a missing path: {relative}"


def test_localized_readmes_agree_on_portable_authority_and_host_scope() -> None:
    """Both entry points link the portability guide and name every shipped host
    target in their descriptor paragraph, so a host the descriptor ships without
    a README update fails."""
    guide = "docs/architecture/harness-neutral-authority-2026-10-21.md"
    hosts = json.loads((ROOT / "pstack.package.json").read_text(encoding="utf-8"))["host_targets"]
    host_names = re.compile(rf"\b({'|'.join(map(re.escape, hosts))})\b", re.IGNORECASE)
    for name, anchor in (
        ("README.md", "The package descriptor currently targets"),
        ("README.zh-CN.md", "当前包描述符列出了"),
    ):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert guide in _relative_link_targets(text), f"{name} does not link the portability guide"
        paragraphs = [block for block in re.split(r"\n\s*\n", text) if anchor in block]
        assert len(paragraphs) == 1, f"expected one descriptor paragraph for {anchor!r} in {name}"
        named = {host.lower() for host in host_names.findall(paragraphs[0])}
        assert named == set(hosts), (
            f"{name} {anchor!r} paragraph names {sorted(named)}, descriptor ships {sorted(hosts)}"
        )
