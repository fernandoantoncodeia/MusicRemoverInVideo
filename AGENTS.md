<!-- coding_guidelines -->
# MusicRemoverInVideo

## Commands

- Plan and track work with OpenSpec: `openspec list`, `openspec status --change <name> --json`, `openspec validate <change> --strict`.
- No build or test tooling exists yet. Add the commands here once the `add-vocal-only-video-cli` change introduces them.

## Be a colleague

Keep this file short and imperative. Re-read it after every edit and cut what is verbose, redundant or non-actionable.

Before asking a human to decide, explain the situation, each option's effect, its risk and your recommendation.

Treat a tool-call mechanics failure as a prompt to reshape the call and retry, not as a question for the user.

## Agent Tool Discipline

- Don't fork for a couple of tool calls whose results you need immediately to continue the turn — forking is for output you don't want in context, not synchronous quick lookups.
- Reserve forking/subagents for long-running research, verbose tool noise, or independent parallel investigation whose raw output you don't need to keep.
- Never call the Agent tool with placeholder values (subagent_type/description/prompt: "n/a") as a no-op. The call still executes and fails visibly.
- If you don't intend to spawn an agent, don't call the Agent tool at all.

## Architecture Docs Gate

- Keep four documents under `architecture/`: two references (`functional-architecture.md`, `technical-architecture.md`) and two append-only histories (`*-history.md`).
- Write references in present tense, organized by theme, describing the architecture as it is now. Never put dated decision entries (`### YYYY-MM-DD — …`) in a reference.
- Put every dated decision in the matching history document, append-only; never rewrite or reorder past entries.
- Treat the references as the live, canonical input to every proposal, spec and design session. Read them before authoring any of those artifacts.
- Pre-gate: before authoring a proposal, specs or design, confirm all four documents exist and are valid.
- If a reference is log-shaped, migrate it once: move entries verbatim into history, then rewrite the reference as a thematic description.
- Design-alignment gate: after design and before tasks, reconcile specs and design against the references. Append each decision to history, then interpret it into the reference.
- Interpret by adding a theme, amending in place, replacing or removing a stale statement, or "none" with a reason. Never append a log item to a reference.
- Post-apply gate: before archiving, re-run the reconciliation against what was actually implemented. Archive only on `outcome: "passed"` or a non-empty recorded waiver.
- Record each gate outcome in a per-change file with the stage, the history entries, and one interpretation per entry. Never self-waive.
- Keep one mermaid diagram in each reference: functional shows logical pieces and their dependencies; technical shows physical pieces and their links. Update both on every change.
- Enforce the gates mechanically with a checker script wired into a pre-archive hook. If the runtime has no confirmed hook, run the checker manually before each stage.
- Never modify installed or upstream OpenSpec files to add these gates; use project-owned scripts, skills or team thinking-points.

## Branch and worktree safety

- Never delete or recommend deleting a branch, worktree, stash or remote ref until its work is proven in the target: `git cherry -v` shows no `+` lines, or a full merge is done.
- Never delete a branch that holds tested or running code. A branch the running service was started from is live code: keep its checkout and ref until the target is deployed from and tested.
- A branch is not "superseded" because a sibling's subject or message sounds the same. Verify by content: run the branch-only tests against the target and diff behaviour.
- Never record a branch as merged with `git merge -s ours`, `-X ours` or any resolution that keeps one side's tree. Resolve the conflicts for real and review them.
- For "merge all and delete the rest": list each branch's unique commits (`git log <target>..<branch>`), merge each for real, run the full tests, then delete only branches reachable from the target.
- A destructive git step blocked by a permission check means verify, not rephrase. Stop, report what is unverified, and let the user decide.

## Bug Fix Validation Review

- For a bug/crash-fix OpenSpec change, review the fix against the real evidence once tasks.md is complete — before apply starts, not before archive.
- The depth follows the change's impact, not its size: no structural signal means a self-review in the delivery session; a structural change gets an independent reviewer.
- Structural signals: a new capability, a removed or renamed requirement, an architecture diagram change, a declared `structural: yes`, a core hazard file.
- Where a workflow harness sets the review level, follow it and never choose it yourself; never open a separate agent session for a self-review.
- An independent reviewer is tool-restricted per Subagent Containment, never a context-inheriting fork.
- Whatever the level, check against real evidence (crash reports, logs, tickets), not the design's own narrative.
- Score exactly four things: does it solve the reported problem, any collateral regressions, similar unaddressed occurrences elsewhere, and is the fix provable.
- Apply may not start while a finding is open; fix and re-review, or have a human explicitly waive it with a reason — never self-waive.
- Re-run the review once more after implementation, before archive, as a regression check against what was actually built.

## Build Error Feedback Loop

When the user reports a build error you caused, or a mistake you could repeat, first decide whether the rule is generic or project-specific, then route it to the correct surface.

### Generic rules (go to the central catalogue)

- Reuse the most-relevant existing curated category before creating a new one.
- Call the MCP tool `catalogue_addcontent(category="<cat>", body="<rule>")`; it stages to the proposed catalogue in the master repo.
- If no category fits, call `catalogue_addcategory(name="<derived>", trigger="<rule>", body="<starter>")`.
- Tell the user what you staged. Do NOT splice the rule into this AGENTS.md or into any curated file.

### Project-specific rules (stay in this AGENTS.md)

- Rules that apply only to this project do NOT go to the central catalogue.
- Surface the rule text so the user can paste it into a project-specific section here, then re-run `/update-agents`.

### Never

- Never hand-write a generic rule into this file outside `/update-agents`.
- Never edit `prompt-catalogue/curated/*.md` directly.
- Never embed consumer-facing prompt bodies in `.claude/skills/<name>/SKILL.md`.

## OpenSpec CLI Conventions

- Run `openspec` (OpenSpec 2.x standalone binary, no `npx`) non-interactively: pass `-y`, `--json` and `--no-interactive` where offered.
- Propose, apply and archive are separate, user-triggered steps. The propose skill stops after the planning artifacts; start apply only on a new user request.
- Archive through the `openspec-archive-change` skill. `openspec archive <change> -y` is the CLI fallback; its spec merge is in maintenance mode.
- Validate with `openspec validate <change> --strict`.
- Inspect with `openspec show <change> --json --deltas-only`.
- List with `openspec list`.
- Status with `openspec status --change <name> --json`.
- Never invent CLI flags; confirm with `openspec <sub> --help` first.
- Ask via `AskUserQuestion` only for ambiguity that changes scope, behavior or acceptance criteria. Assume and record minor details; never guess a change slug.

## Openspec Driven

- Every behavior-affecting change goes through OpenSpec: proposal + delta spec under `openspec/changes/<slug>` then `openspec archive`.
- Check `openspec/specs/` and `openspec/changes/` before starting a change to avoid duplicates and conflicts.
- Never hand-edit `openspec/specs/`. Only archive and `openspec-sync-specs` write there.
- Spec deltas use `### Requirement: <name>` headings with `#### Scenario: <name>` blocks containing `**WHEN**` and `**THEN**` clauses.
- Skip only for purely cosmetic, no-behavior-change tweaks.
- Batch any unspecced direct-prompt changes into one retroactive change before ending a session.
- Mirror OpenSpec edits to `.factory/` when the workflow targets both surfaces.
- Never modify installed or upstream OpenSpec skills, commands, schemas, or repositories. Keep framework-owned files updateable.
- Use supported OpenSpec and team trigger points for ownership, and project-owned Factory hooks, skills, commands, or scripts for delivery gates.
- Treat the `test` team point as a team review binding, not as a new artifact in the spec-driven schema.
- Any regression-suite failure found during a change's own regression check MUST be fixed within that change before archiving — never recorded as "pre-existing"/"out-of-scope" and left open.
- An unrelated failure still blocks archiving unless the user explicitly waives it with a recorded reason in the change's own artifacts — never self-waive.
- When a workflow judge exists, only the judge (or a human) may waive a review finding; the reviewer returns severity-rated findings with recommendations and never waives.
- The harness, not the model, writes the review record and computes proceed/fix/redesign/escalate_human.

## Security Sensitive Surface Guardrail

- Maintain an explicit list of security-sensitive files and functional areas, each marked core or ordinary; an unmarked entry counts as core.
- Core: a trust boundary or a secret. Ordinary: the rest of the list.
- Sensitive areas: auth/session gates, credential and secret storage, cryptography, data deletion, privacy consent, network trust boundaries.
- Any diff touching a listed file or area triggers a security review before the change ships.
- Depth follows the mark: an ordinary file gets a self-review in the delivery session; a core file or a structural change gets an independent reviewer.
- Where a workflow harness sets review levels, follow its level.
- An independent reviewer has no prior stake in the fix; every review checks real threats, not the author's own reasoning.
- Record the review's verdict explicitly; never let an open finding ship silently or be waived by the implementer.
- Keep the list current; treat a missing entry as a gap to close, not an oversight to ignore.

## Self-Documentation

- Treat doc source of truth as code. Update README and ADRs in the same PR as the schema or API change.
- Run OpenAPI generation on every build; commit the generated spec even if you do not commit the rendered HTML.
- Pin external doc links to a snapshot date; flag broken links as separate issues rather than silently dropping them.
- Keep ADRs short and dated; one decision per file. Status: proposed, accepted, superseded, deprecated. For Openspec-drive repos, ADRs MUST be linked to the matching specs.
- For OpenSpec-driven repos, link ADRs to the matching `openspec/changes/` slug so reviewers can find both.
- When applicable, document functional flows using mermaid sequence diagrams. For Openspec-drive repos, diagrams MUST be linked to the matching specs.

## Short And Imperative

- AGENTS.md is for AI agents, not documentation for a person. After any edit, re-read the whole file and cut anything verbose, redundant, or non-actionable.
- Prefer imperatives: "do X" not "consider doing X."
- Avoid prose paragraphs when a bulleted rule suffices.
- Each rule is one or two sentences.
- Soft cap 512 lines; hard cap 32 KiB.
- Before asking a human to decide, explain the situation, each option's effect, its risk, and your recommendation. Never ask with a one-line summary.

## Subagent Containment

- A prompt-only restriction on a subagent ("review-only, don't edit/write/spawn agents") is advisory, not enforced.
- A subagent inherits whatever tools its type grants regardless of prompt wording — `fork` inherits the caller's full toolset, including Edit/Write/Bash/Agent.
- Over a long or autonomous run with no human in the loop, a subagent may use tools it was told not to use.
- Never delegate a consequential, hard-to-reverse action to any subagent: archiving/finalizing a change, controlling a live service, `git push`, or writes outside its own project.
- Perform consequential actions yourself, gated on an explicit human go-ahead in that same turn — never on a subagent's own judgment that conditions were met.
- For a read-only/annotation-only task, use a tool-restricted agent definition, not `fork` or a full-access fresh agent — the boundary must come from tool access, not wording.
- Never trust a subagent's own "done"/"passed" summary for anything consequential — re-read the actual diff and rerun the actual tests yourself before acting on the claim.

## Tiered Regression Coverage

- Maintain a tiered regression suite: a fast minimum tier run on every change, and a comprehensive tier run before release cuts.
- Never let the everyday tier grow so heavy that it stops being run; push slow or full-matrix coverage to the release-only tier.
- Map every spec requirement to its covering tests and classify it Covered, Partial, or Not covered, with an aggregate coverage percentage.
- Treat coverage gaps as backlog items to close via a change proposal, not as informal notes.

## Tool Erratic Behaviour

A tool-call mechanics failure (malformed JSON, rejected params, schema validation error) is NOT a decision point.

- Retry immediately with a simpler, safer form (one large edit → several single edits) without asking the user.
- Only stop and ask after two materially different approaches have both failed.
- Do not attribute the failure to user intent. Treat the API contract as the source of truth and reshape the call.
- If a tool repeatedly rejects the same conceptual operation, change the abstraction (write a small script, switch tools), not the input.

## Mermaid Diagrams

- In `flowchart`/`graph` diagrams, wrap any node or edge label containing curly braces in double quotes; an unquoted `{` opens a rhombus node and yields a parse error or empty render.
- Never mix edge-label styles on one edge: use `A -- text --> B` or `A -->|text| B`, never both on the same edge.
- Combine a condition and an action into a single quoted label rather than chaining two label forms.
- Sequence diagrams are exempt from the brace rule; braces only break `flowchart` and `graph`.
- Render or lint a diagram before committing it; a broken diagram fails silently on most Markdown hosts.

## Python Project Hints
- Pick one dependency manager; do not mix pip, uv, poetry, and pip-tools in the same repo.
- Type-check with pyright or mypy, run with --strict on first pass; loosen per-module only with a justifying comment.
- Format and lint with ruff (rules in ruff.toml, not AGENTS.md). Black conventions are fine but ruff is the source of truth.
- Tests with pytest. Prefer per-file invocations: `pytest path/to/test_file.py -v` over full scans.
- Always activate a virtualenv before running Python; never touch the system interpreter.
- Pin Python in `pyproject.toml` (e.g. `requires-python = ">=3.11"`); do not pin every dependency to a fixed version.
- If pip is used with a requirements file, install each line individually using `cat <file> | xargs -n 1 pip install` on Unix.
- If pip is used with a requirements file, install each line individually using `Get-Content <file> | ForEach-Object { if ($_ -and $_ -notmatch '^\s*#') { pip install $_ } }` on PowerShell.

## Project-specific rules

- Run the full `pytest` (venv: `.venv\Scripts\python -m pytest`) on every software change. It includes the real validation of `sample/10_Min_Bis and Tris.mp4` (original vs transformed, real Demucs, GPU). Use `-m "not sample"` only for a quick loop, and run the full suite before reporting a change as done.
- Never skip or loosen the real validation (`scripts/validate_sample.py`) to make a change pass; fix the cause or ask.
- `sample/` is gitignored (175 MB video); never commit it.
- Keep README, INSTALL, USAGE, TESTING and the `--help` text in step with the behavior. Record architecture decisions in `architecture/*-history.md` and reflect them in the references; `python scripts/check_architecture_docs.py` must pass.

## When the embedded guidance drifts

Run `/update-agents` again to refresh this file from the central catalogue. Do not hand-edit spliced sections.
<!-- /coding_guidelines -->
