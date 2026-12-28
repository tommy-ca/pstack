### Eval

**You own the experiment design. Plan, blind, run, synthesize.** Scale the design to the change: skip full evals for mechanical fixes, and use only the controls that can change the merge decision.

**Non-negotiables for blinding:**

- No `eval`, `test`, `judge`, `experiment`, `rubric`, `score`, `compare`, `benchmark`, `candidate`, or `arena` in any directory, file, or prompt the candidate sees.
- The candidate prompt looks like an organic user request. State the goal, not the meta.
- No chain-eliciting cues. Don't ask the candidate to list which skills, principles, or files they applied. Ask for design notes generally and grade chain-following from code shape, not self-report.
- Sanitize directory and slug names. Use project-shaped names a user might pick.
- Don't tell the candidate other candidates exist.
- The judge can know it's judging but sees outputs by sanitized label only, never by model name.
- When comparing two variants, use one judge pass and one scale. Blind the judge to each output's source.
- For pairwise scoring, swap A/B order across two passes. Count order flips as ties. Check whether winners are simply longer.

**Steps:**

1. **Frame and preregister.** Freeze the variants, tasks, grading checks, exclusion rule, and promote threshold before running. Pair the variant with an unmodified control on identical `(task, model)` cells. Add a negative-control task when the edit could over-trigger or bloat unrelated work. For multi-part edits, run an ablation with a minimal subset or leave-one-out. Define deterministic checks first. Write a 3-6 criterion rubric only for subjective dimensions, and keep it from candidates.
2. **Set up sanitized environments.** Use a separate working directory per candidate and variant. Plant the context an organic task would have, including a project skeleton and the skills the candidate would naturally read.
3. **Author organic prompts.** Use what a user would type, with no leakage of what's being measured. Pilot the baseline once to rule out ceiling or floor effects before scaling up.
4. **Spawn N parallel candidates** on different models per the **arena** skill's Phase B. Use the same prompt in each `(task, model)` cell. Run `k >= 2` independent trials per cell when stochastic variance could flip the verdict. Report spread or `pass^k`. Call gaps inside noise INCONCLUSIVE. Pick each candidate's model and reasoning effort from the active host's model-role map.
5. **Grade deterministically first, then spawn one blinded judge** from a vendor other than yours, per the **arena** skill's Phase C. Skip the judge when deterministic checks decide the outcome. Show the judge outputs by sanitized label and the subjective rubric only. Hide model names. If the active host cannot provide a judge from another vendor, report that lane as unavailable and the comparison as INCONCLUSIVE.
6. **Verify manipulation adherence and zero contamination from transcripts, not self-report.** Read each transcript only from the active workspace and the location named by the runtime or host adapter. Do not glob across other workspaces or users' home directories. Confirm treatment runs opened the variant. Confirm control runs did not read sibling variants, git history, or other runs. Grade chain-following from files actually read and output shape, not self-report. When runs drop or fail to follow the assignment, report intention-to-treat totals over all assigned runs before any per-protocol slice.
7. **Read every candidate output yourself** end to end. Compare it to the judge's verdict. Disagreement means a model is biased or the rubric is ambiguous. When output quality is human-read prose or judgment, include blinded baseline-vs-variant pairs so the operator can judge quality directly. Synthesize.

**Reply:** variant under test, checks and rubric, per-candidate notes, judge's verdict (if run), blinded pairs (when prose or judgment matters), your synthesis, and a recommendation for whether to promote, trim, or reject the variant.
