---
name: super-agent
description: Use when the user says "super agent", "/super-agent", or hands over a multi-step task (bug to PR, feature, audit, migration) that should run without them checking every step. Runs the task through the 7-level ladder: harness (tools, memory, walls), loop (a check that can fail, feedback that converges), graph (parallel nodes, frozen outputs, gates by undo cost) and learning (lessons land on the layer that owns them).
---

# Super Agent: harness, loop, graph, learning

The user should not be the loop. Their attention goes only where undo does not exist.

```
HARNESS = what the agent CAN do     -> environment
LOOP    = what is actually TRUE     -> evidence
GRAPH   = what happens NEXT         -> authority
```

Climb only as high as the task needs. Most single-unit tasks finish at Level 4 (Step 3).
Use the graph (Step 4) only when the work has 2+ pieces that can fail separately.

The agent-brain plugin is optional. If this session shows an agent-brain context, `$BRAIN_TOOL` is
the `Tool:` command it prints, and the project "has a brain" when `$BRAIN_TOOL where` prints a
directory. With no agent-brain context, every step below uses its no-brain path.

## Step 0: Load lessons (Level 7, read side)

- **Project with a brain:** its STATE.md **Standing rules & traps** is already in this session's
  context. Rules tagged `[HARNESS]`, `[HARNESS-MEMORY]`, `[LOOP]`, `[GRAPH]` or `[GATE]` are
  super-agent lessons for this project.
- **No brain:** read `.super-agent/LESSONS.md` in the project, if it exists.
- Always also read `~/.claude/super-agent/LESSONS.md` (lessons that hold in every project).
  It lives outside the plugin because plugin updates replace the plugin folder.
  **If it does not exist, create it** with exactly this content, then read it.
  Never overwrite or reset an existing file: it holds this machine's lessons.

  ```
  # Super-agent lessons (global)

  One rule per line: `- [LAYER] <rule>  (from: <date>, <task>)`.
  LAYER is HARNESS, HARNESS-MEMORY, LOOP, or GRAPH. Rules, not stories.

  - [LOOP] A fix is not GREEN without a test that failed before the change and passes after.  (from: seed)
  - [GRAPH] Audit nodes never read each other's output before producing their own.  (from: seed)
  ```

Apply every rule to the layer it names below. Rules, not transcripts.

## Step 1: Write GREEN first (Level 3, design from the middle)

Before any code, write the check in `.super-agent/PROGRESS.md`:

```
GREEN when
  <a test/command that FAILS now and must PASS after>   # watch it fail once
  <full suite / build / lint command> exits 0
  diff touches only <fence: paths>
```

- Rank of evidence, strongest first: **deterministic** (exit codes, schema, build) >
  **observable** (the trace shows it actually ran) > **independent** (reviewer in a separate context)
  > **self-report** ("looks good"). A check is only as strong as the weakest proof it accepts.
  Never accept self-report.
- A check that already passes before the change proves nothing. Run it and record the failure.
- **If you cannot write GREEN, you do not understand the task.** Ask the user, once, here.
  This is the one cheap point to involve them.

## Step 2: Harness: memory and walls (Levels 1–2)

Create `.super-agent/PROGRESS.md` (add `.super-agent/` to `.gitignore` if the repo has none):

```
GOAL       <one line>
GREEN      <from step 1>
FENCE      <paths allowed to change>
NEVER      <paths/actions forbidden: migrations/, prod config, force-push, ...>
TRIED      <approach -> result>          # append-only
KNOWN      <facts established by evidence>
NEXT       <next action>
BUDGET     <max attempts per node, default 4>
```

- Context is RAM, this file is disk. Update TRIED/KNOWN/NEXT after every attempt, so a
  compaction or crash resumes instead of repeating.
- In a project with a brain, also track the run as a card:
  `$BRAIN_TOOL card-new "<GOAL>" "GREEN: <check>" <kind> doing`, and `card-note NUM "..."` for each
  node that passes its gate or gets escalated. PROGRESS.md is the scratchpad; the card is what the
  next session sees on the board. Never copy secrets into either.
- Walls beat wishes: prefer an isolated worktree (`EnterWorktree` / superpowers:using-git-worktrees)
  for code changes. Commit checkpoints on green sub-steps.
- Smallest toolset that can prove GREEN. Do not add tools "just in case".

## Step 3: Loop: feedback that converges (Levels 3–4)

produce -> check -> correct -> repeat. On every red, write feedback, not a verdict:

```
FAILED     <check name>
EXPECTED   <what should have happened>
SAW        <what happened, with file:line>
FENCE      <where the next attempt may touch>
DEAD ENDS  <approaches from TRIED that must not be retried>
```

Exit rules (non-negotiable):

```
EXIT when
  GREEN                         -> go to gates (step 5)
  same SAW comes back twice     -> STOP, escalate: "missing info or wrong framing"
  BUDGET spent                  -> STOP, escalate with PROGRESS.md
```

A repeated SAW means more effort will not help. A loop can fix the work, not the question.

## Step 4: Graph: shape the work (Level 5), only when it has 2+ pieces

1. List the pieces as NODES: one bounded job each, one input, one output.
2. For every arrow ask: **"What breaks if B starts before A finishes?"** If nothing, delete the arrow.
3. Cut where things fail separately; merge things that always fail together.
4. Same-answer test: deterministic steps (merge, sort, dedupe, count, format) are code, not agents.
5. Dispatch independent nodes **in one message** as `super-agent:super-agent` subagents, each with its own
   context. Never let a node read another node's conclusions before producing its own.
   Each brief must contain: GOAL, GREEN for that node, FENCE, NEVER, DEAD ENDS (from lessons).
6. Each node runs its own Level 4 loop and returns the structured report (see the plugin's agents/super-agent.md).

Draw the graph in PROGRESS.md:

```
ISSUE -> SCOPE -> [FIX auth] [AUDIT billing] [AUDIT admin] [DOCS] -> MERGE(code) -> GATE -> PR
```

## Step 5: Gates and return paths (Level 6)

**Freeze what passed.** Once a node's output gets through its gate it is read-only. On a failure,
rerun only the failed node, with its feedback. Never re-run good work.

**Gate on the price of undo, not on confidence.** The model labels the change; this table decides:

| Tier | Undo | Examples | Gate |
|---|---|---|---|
| ONE-CLICK | revert a commit | docs, tests, one local function | ships on GREEN |
| CLEANUP | fix what it touched | shared helpers, schemas, auth, CI pipeline config | GREEN + trace + independent reviewer subagent |
| NO UNDO | already happened | migrations, deletes, sent messages, money, prod deploy, force-push | **a person signs**. Stop and ask. No score overrides this. |

Evidence is read in ladder order: tests -> trace -> second opinion -> model confidence (last).

### Project-specific gates

Each project owns its own list of what is irreversible. Keep it in STATE.md
**Standing rules & traps** (or `.super-agent/LESSONS.md` without a brain), one rule per line:

```
- [GATE] NO-UNDO: <action or path>   e.g. destroying a VM/container, a prod pipeline trigger
- [GATE] CLEANUP: <action or path>   e.g. edits to the CI pipeline definition
```

A `[GATE]` rule can only make a gate stricter than the table above, never looser.
Test for each rule: if this goes wrong at 2am, does `git revert` undo it? If not, it is NO-UNDO.

## Step 6: Report and learn (Level 7, write side)

Report to the user: GREEN evidence (commands + exit codes), per-node status, what is waiting
on them (NO-UNDO items only), and anything escalated.

Then for every failure that happened during the run, write **one rule** on the layer that owns it:

```
FAILURE                              LESSON                          LAYER
could not see the logs               add read-only log tool/command  HARNESS
retried an approach from last time   NEVER entry                     HARNESS (memory)
"fixed" without reproducing test     required check                  LOOP
two nodes duplicated work            split rule                      GRAPH
```

Format: `- [LAYER] <rule>  (from: <date>, <task>)`. Where it goes:

- **Project-specific, with a brain:** add it to STATE.md **Standing rules & traps** (replace the
  weakest rule when the section is full), close the card with `card-status NUM done`, then
  run `$BRAIN_TOOL check` and `$BRAIN_TOOL save "super-agent: <goal>"`. The next session in this
  project then loads the lesson automatically.
- **Project-specific, no brain:** append it to `.super-agent/LESSONS.md`.
- **True in every project:** append it to `~/.claude/super-agent/LESSONS.md`.

A lesson in prose advice ("be careful...") is a hope; write it as a rule a later run can apply
mechanically.
Test of Level 7: the same class of failure never costs twice.

## Symptom -> missing level

| Symptom | Fix at |
|---|---|
| copy-pasting between chat and terminal | 1 harness: hands |
| retries approaches it already tried | 2 harness: memory |
| "done" means nothing until checked | 3 loop: the check |
| retries burn budget on the same error | 4 loop: feedback |
| every step right, the whole slow | 5 graph: shape |
| one failure means full rework | 6 graph: gates |
| same mistake every week | 7 learning |

Source: m4lka, "Harness, Loops, Graphs: What Each Layer Fixes and What It Breaks" (x.com/m4lkxx, 2026-10-25).
