---
name: no-prose
description: "Audit agent-facing prose, replace enforceable claims with executable checks, and prune the rest by blinded ablation. Use for /no-prose."
disable-model-invocation: true
---

# No prose

Audit unstructured agent-facing text in scope, replace enforceable rules with code, types, lints, or tests, and keep only prose that proves its value under blinded ablation.

Scope defaults to the repository root or to the paths the caller names. In a multi-host repo, inventory the active host's instruction and skill paths plus shared files. Include `AGENTS.md`, `CLAUDE.md`, `.agents/skills/**`, `.claude/**`, shared `skills/**`, and host-specific rules named by the active adapter. Do not assume the repository is Cursor-only.

For generated host projections, trace each copy to its canonical source. Audit and edit the source, then verify the projections instead of editing copies directly.

Do not meet a line or byte target by reflowing or bundling claims. Measure text and classify individual claims. A shorter diff is not evidence that prose was pruned.

## 1. Inventory and classify

List every unstructured agent-facing file in scope, including host instruction files, skills, rules, and architecture or spec docs. For multi-file audits, record each file's byte size and total bytes before and after edits. Classify each individual claim, not just whole files, into restates code or types, mechanically enforceable, or irreducible judgment call.

## 2. Enforce first and delete dead prose

Apply the [principle-encode-lessons-in-structure](../principle-encode-lessons-in-structure/SKILL.md) skill before ablating any prose.

1. Delete claims that restate code, types, package scripts, or rules an existing linter or compiler check already enforces.
2. Convert remaining mechanically enforceable claims in scope into types, typed APIs, lints whose error messages name the replacement, or tests. Verify each new check fails on a real violation, then delete the replaced prose completely. Never leave duplicate prose beside the check.
3. Never delete an operational, runtime, or security rule based on a speculative sketch for code you did not inspect or edit. Keep operational, risk, and policy guardrails until real enforcing code exists and passes verification.
4. Shrink always-on root files such as `AGENTS.md` and `CLAUDE.md` to concise survivors that checks cannot catch. Keep task-specific judgment calls in on-demand skills or path-scoped rules instead of moving them into always-on root files.

If zero prose survives Step 2, or if you are reviewing a single short file whose only survivors are concise unencodable operational or policy guardrails, stop here and reply concisely without adding an ablation section or byte-count ceremony. When the caller only asked for an audit and pruned files across multiple docs, close with a brief next-step pointer to Step 3 for the surviving prose instead of padding the reply with an unrun plan.

The short-file exception applies only when every survivor is an operational, risk, or policy guardrail. If any survivor is a style or quality judgment, run Step 3 before recommending that prose stay; if the evidence cannot be collected, report INCONCLUSIVE and do not claim the text earned promotion.

## 3. Run a blinded ablation eval on surviving prose

Follow the [Eval playbook](../poteto-mode/playbooks/eval.md) for blinding and grading hygiene whenever surviving prose remains to justify.

1. Pick 1 or 2 representative real tasks from the repository, each with an objective rubric and automated stress or probe tests.
2. Pre-register the prune rule before running any arm. For example, drop the larger text set unless its median beats the smaller set by at least 2 points with no probe regressions.
3. Run 3 fresh isolated replicates per condition on clean commits that differ only in the text under test:
   - Condition A has the full current instructions and skills.
   - Condition B has domain-only instructions.
   - Condition C has minimal root instructions only, with zero skills and zero extra docs.
4. Audit every run's raw transcript for actual file opens and leaks. Read only transcripts from the active workspace and host-provided transcript location. Distinguish files the agent actually opened from files merely present in its prompt, and flag cross-condition reads of git history, sibling branches, or other runs.
5. Grade blinded diffs and built artifacts only. Strip branch names, commit SHAs, and agent notes before grading. Score with automated probe tests plus a separate judge model from another vendor, counterbalancing order for pairwise comparisons. If the active host cannot provide an independent vendor, report the judge lane as unavailable and the comparison as INCONCLUSIVE; do not relabel a same-vendor judge as independent.

## 4. Report, prune by the rule, and encode failures

1. Report the scorecard across Conditions A, B, and C with medians, replicate spreads, probe pass rates, and byte sizes before and after.
2. List every doc and skill that was never opened, every leak or blinding defect found in transcripts or artifacts, and every case where extra text helped or hurt.
3. Delete every doc, rule, or skill that fails the pre-registered prune rule. Never rationalize keeping prose that missed the bar.
4. Convert every recurring failure mode seen across replicates into a test, type, or lint instead of adding new prose.
