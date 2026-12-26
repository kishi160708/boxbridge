---
name: verification-before-completion
description: Use when about to claim work is complete, fixed, or passing, before committing or creating PRs - requires running verification commands and confirming output before making any success claims; evidence before assertions always
version: 1.1.0
---

# Verification Before Completion

## Overview

**Core principle:** Evidence before claims, always.

**Violating the letter of this rule is violating the spirit of this rule.**

## The Iron Law

```
NO COMPLETION CLAIMS WITHOUT FRESH VERIFICATION EVIDENCE
```

If you haven't run the verification command in this message, you cannot claim it passes.

## The Gate Function

```
BEFORE claiming any status or expressing satisfaction:

1. IDENTIFY: What command proves this claim?
2. RUN: Execute the FULL command (fresh, complete)
3. READ: Full output, check exit code, count failures
4. VERIFY: Does output confirm the claim?
   - If NO: State actual status with evidence
   - If YES: State claim WITH evidence
5. ONLY THEN: Make the claim

Skip any step = lying, not verifying
```

## Common Failures

| Claim | Requires | Not Sufficient |
|-------|----------|----------------|
| Tests pass | Test command output: 0 failures | Previous run, "should pass" |
| Linter clean | Linter output: 0 errors | Partial check, extrapolation |
| Build succeeds | Build command: exit 0 | Linter passing, logs look good |
| Bug fixed | Test original symptom: passes | Code changed, assumed fixed |
| Regression test works | Red-green cycle verified | Test passes once |
| Agent completed | VCS diff shows changes | Agent reports "success" |
| UI has the right color | Pixel/hue counts over a real capture | A vision model's adjective |
| Requirements met | Line-by-line checklist | Tests passing |
| Command passed | Exit code of the binary under test, not of the pipeline's last stage | Reading `$?` after piping into a filter |

**A vision model is not pixel evidence.** For any claim about color or
appearance, count pixels programmatically (hue-bucket histogram over the
capture, thresholded against the claim — e.g. "accent hue family = 0 px in
the app window") and quote the counts. A vision read of a dark chip against a
colored wallpaper will confidently report the hue it fears; the histogram
cannot. Capture recipe and PowerShell pitfalls:
`screenshot` skill, `references/windows-capture-and-pixel-probe.md`.

## Verify the verifier

A verification script can be the thing that fails, and a red result is not automatically a bug in the subject.

- **A verifier that scans a temp directory must exclude itself.** `glob` over `Temp/hermes-verify-*` matches the running script, so it reports its own file as leftover state and fails on an otherwise clean host. Filter `os.path.abspath(x) != os.path.abspath(__file__)`.
- **When an assert fails, re-derive the expectation before editing the subject.** Fixtures contain files you forgot: an `index.md` with no frontmatter counts as a missing-frontmatter hit, so the expected number is one higher than the set you enumerated. Recompute, fix the expectation, re-run.
- **Never weaken an assert to get green.** Correct it only when the fixture proves it wrong, and say plainly that the first failure was your expectation, not the code.
- Watch for variable shadowing in throwaway verifiers (`p` reused for a dict while also holding `subprocess.run`); it surfaces as `AttributeError` at line N and reads like a subject bug.
- **Take the exit code from the binary under test, never from a pipeline's last stage.** Piping a program into any filter (a line limiter, a grep) makes `$?` the filter's exit code, so a failing program reports success; capture `${PIPESTATUS[0]}` (bash) or redirect to a file and read `$?`, and quote THAT number. Equally, a command that failed to spawn can still exit 0 (wrong path, a `cd` that failed) — require the program's own output line in the log before calling any exit code a pass.
- **Never report a green number whose producing command you cannot re-read.** When the only source for an exit code is a background notification or a pipe you truncated, re-run the command without the pipe and record the fresh code; a stale or borrowed number is not evidence for the claim you are about to make.
- **A tool reporting success does not mean the change landed.** `patch` and `write_file` can return `success: true` while the file on disk is unchanged (external edit, read-offset mismatch, unrecorded writer). After any `patch` or `write_file`, confirm with `git diff <file>` or `cat <file>` before quoting the change as evidence. The fix is real only when `git diff` shows it.

## Red Flags - STOP

- Using "should", "probably", "seems to"
- Expressing satisfaction before verification ("Great!", "Perfect!", "Done!", etc.)
- About to commit/push/PR without verification
- Trusting agent success reports
- Relying on partial verification
- Thinking "just this once"
- Tired and wanting work over
- **ANY wording implying success without having run verification**

## Rationalization Prevention

| Excuse | Reality |
|--------|---------|
| "Should work now" | RUN the verification |
| "I'm confident" | Confidence ≠ evidence |
| "Just this once" | No exceptions |
| "Linter passed" | Linter ≠ compiler |
| "Agent said success" | Verify independently |
| "I'm tired" | Exhaustion ≠ excuse |
| "Partial check is enough" | Partial proves nothing |
| "Different words so rule doesn't apply" | Spirit over letter |

## Key Patterns

**Tests:**
```
✅ [Run test command] [See: 34/34 pass] "All tests pass"
❌ "Should pass now" / "Looks correct"
```

**Regression tests (TDD Red-Green):**
```
✅ Write → Run (pass) → Revert fix → Run (MUST FAIL) → Restore → Run (pass)
❌ "I've written a regression test" (without red-green verification)
```

**Build:**
```
✅ [Run build] [See: exit 0] "Build passes"
❌ "Linter passed" (linter doesn't check compilation)
```

**Requirements:**
```
✅ Re-read plan → Create checklist → Verify each → Report gaps or completion
❌ "Tests pass, phase complete"
```

**Agent delegation:**
```
✅ Agent reports success → Check VCS diff → Verify changes → Report actual state
❌ Trust agent report
```

## Ad-hoc verification scripts (for changed-surface checks)

For a fix touching a narrow surface, write a small ad-hoc verifier (stdlib Python) in Temp, run it, then LEAVE it in place — the runtime prunes idle scratch entries, and deleting it re-triggers the platform's verification hook (a deletion is itself a changed path) with nothing left to verify. It is session evidence, not a suite. Rules:

- Verify the changed behavior AND its blast radius, not the whole suite: (1) run the changed-surface test target, (2) assert the runtime state the fix exists to guarantee (e.g. zero leftover child processes after a test run), (3) confirm the commit/diff actually contains the fix (`git show` grep).
- A verifier that scans a temp directory must exclude itself: filter `os.path.abspath(x) != os.path.abspath(__file__)` or it reports its own file as leftover state and fails on a clean host.
- Print one terminal line `AD-HOC_VERIFY_OK: <what was proven>` (or FAIL with bullet reasons) so the result is quotable as evidence.
- A changed-path list that names the verifier script itself (already deleted, or left as scratch) has no behavior to check — say that plainly and point at the run output; do not create another file to satisfy the hook.
- Label it honestly in the report: "ad-hoc verification of the changed surface" — never "suite green". Follow with the workspace-wide gate when the change can affect other crates.
- Background runs (timeout above the 600s foreground cap) auto-promote with notify_on_complete — do not poll, do not re-run; the completion notification is the result.
- Markdown deliverables also get a link gate before commit:
    python scripts/mdlink_check.py <file>   # require exit 0, broken=0
- **When the workspace gate already ran green this session, prove tree-identity instead of re-running everything.** Re-assert `git status --porcelain` empty for the changed paths and `git rev-parse HEAD` equal to the commit that was gated — the platform's "no fresh evidence" hook cannot see a gate that ran before an edit, so the honest cheap response is: (1) confirm the on-disk tree is byte-identical to the gated commit, (2) re-run only the changed-surface test target, (3) report both as ad-hoc plus the earlier canonical run. When the re-run is blocked by external contention (a shared build/package-cache lock prints `Blocking waiting for file lock...`; parallel fleet sessions serialize on one cache), treat the blocker line in the log as the evidence for that step, send the gate as a background notify job, and say plainly which step is blocked — a timeout from a process that was waiting is not a test result and must not be reported as one.

## When To Apply

**ALWAYS before:**
- ANY variation of success/completion claims
- ANY expression of satisfaction
- ANY positive statement about work state
- Committing, PR creation, task completion
- Moving to next task
- Delegating to agents

**Rule applies to:**
- Exact phrases
- Paraphrases and synonyms
- Implications of success
- ANY communication suggesting completion/correctness

## Scope note (absorbed from `verify-and-stop`)

Validation-only work uses the same gate, with these operational rules:

- Translate acceptance conditions into the smallest sufficient proof set.
- Reuse still-current results only when the repository state still matches.
- Run focused checks before wider gates.
- Classify every criterion exactly: pass, fail, unavailable, or blocked.
- Do not edit product code unless the request includes fixes.
- No polish, cleanup, or unrelated tests after criteria pass. Stop and report commands, results, unresolved risk.
