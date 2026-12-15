---
name: bakeoff
description: Run one task through several agent harnesses in parallel (Claude Code, Codex, Antigravity) and compare their results, time and token use.
disable-model-invocation: true
---

# Bakeoff

You are the orchestrator. Every **contestant** (one model in its own harness) gets the same prompt in its own **lane**, its isolated copy of every shared resource. You run nothing of the task yourself until the contestants are done; then you merge, verify and report. Per harness launch, model, MCP, permission and log details are in [`HARNESSES.md`](HARNESSES.md).

Default lineup, unless the user names others: Claude Opus in Claude Code, the strongest Codex model in Codex, the strongest Gemini model in Antigravity, all at the same effort level (`high`).

## 1. Brief

1. Pin down the task, its scope, and whether it only reads or also writes (code, data, files).
2. Create the run directory `/tmp/bakeoff/<run-id>/` (`<run-id>` = date plus a short slug).
3. Write `prompt.md`. Its first line is the marker `<!-- bakeoff:<run-id> -->`, which `stats.py` finds the sessions by. The prompt is self-contained: goal, scope, entry points, what the contestant may change, which tools to use, and a **fixed report format** (numbered findings or a summary of the change, plus "checked and passed" and "blockers"). A fixed format is what makes the reports mergeable.

Done when `prompt.md` would let a stranger do the task without asking anything.

## 2. Lanes

List every resource two contestants could fight over, and give each contestant its own:

- **Browser** (Chrome DevTools MCP): Chrome locks a profile per process ("browser is already running"). If the task needs a logged-in session, quit the Chrome holding the logged-in profile (`kill -TERM` its main process), copy the profile per contestant, delete `Singleton*` in each copy, and pass `--userDataDir=<copy>` through the contestant's MCP lane. The harness without a session override (Antigravity) keeps the original profile. Without a login, `--isolated` is enough.
- **Working tree**: tasks that write get one `git worktree` per contestant on its own branch. Read-only tasks share the checkout, and the prompt forbids changes.
- **Ports, databases, test suites**: anything stateful that runs concurrently (a dev server, a shared test database) gets one instance per lane, or the prompt tells contestants to leave it alone.
- **Your own tools**: release every resource you hold yourself (your browser session, a running server) before the launch.

Done when every contestant has a distinct value for every shared resource, and `git status` is recorded in `git-before.txt`.

## 3. Launch

Launch all contestants at once, each as a background command writing its report to `<name>.md` and errors to `<name>.err` or `<name>.log`. Then watch, without polling, until each lane's resources come up (e.g. one Chrome process per `user-data-dir`) and for the failure strings of each harness.

Done when every contestant either runs with its own resources or has failed.

## 4. Permissions

A contestant blocked on a permission either refuses silently (Claude Code), routes the request to its reviewer (Codex with `--approve-for-me`), or aborts with no output (Antigravity). On each block:

1. Find the exact tool it asked for, in its stderr or transcript.
2. If the tool fits the task and the lane (read-only for a read-only task), grant exactly that through the session-only flags and relaunch that contestant alone. Record the retry.
3. If it does not fit, or is destructive, ask the user. Granting everything (`--dangerously-skip-permissions` and the like) is the user's call, never yours.

Done when every contestant has delivered a non-empty report, or the user decided to drop it.

## 5. Merge and verify

1. Read every report in full.
2. Merge findings that are the same issue (same cause, even when named differently) into one **issue list**. Mark per contestant: found (with its own severity), missed, or contradicted (it claimed the opposite, e.g. listed the bug as passed).
3. Reproduce yourself every contradicted issue and every issue only one contestant found, ranked by severity, as far as time allows. Mark each as confirmed, refuted or unverified. For tasks that write code, run the project's checks in each worktree and diff the worktrees instead.
4. Check `git status` against `git-before.txt`. Any change a read-only contestant made is a finding about that contestant.

Done when every issue carries a mark per contestant and a verification state.

## 6. Report

1. Run `python3 <skill dir>/stats.py "bakeoff:<run-id>" --since <launch time>` for duration, requests, tool calls, peak context, output tokens, total input and cached share of every attempt, retries included. Missing values mean the harness does not log them: write "n/a" and never guess.
2. Report to the user:
   - the issue matrix (issue × contestant, with ✓, ✗ or "contradicted", and the verification state)
   - per contestant: issues found, issues only it found, contradictions, false findings
   - the stats table, with retries and their cost listed separately
   - which pair of contestants covers the most issues
   - caveats: one run per contestant, your own model grading itself, unverified issues
3. Leave the reports, logs and lanes in the run directory, and tell the user which lanes (profile copies, worktrees) can be deleted.

Done when the user can see, per issue, who found it and whether it is real, and per contestant, what it cost.
