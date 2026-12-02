---
name: kickoff
description: "Use when a student wants to kick off, start, or plan their final project, or to fill their Notion page \"Research traces and tasks\" from the work they already have: their thesis, workflow map, sources, ledgers, and commits in the fleet repository folder attached to Cowork. Also use when they ask to set up a scheduled task that keeps that Notion page current."
---

# Kick off your final project

The student's final project has four parts, from the Final Project post on
Courseworks (14 November), due before 23 December: an **artifact** showing
their tool applied to a case study, the **workflow map** of how the tool was
developed, a **desktop video** of about five minutes, and a **published
marketplace** for their plugins. Their Notion page **Research traces and
tasks** (duplicated from the course template) holds four tables: Research
traces, Tasks, Weekly PPP, and Notes and decisions.

This skill turns what the student has already made this term into a plan
and a first set of traces on that page, then helps them schedule a task that
keeps it current. The student decides everything that goes on the page.
Work one step at a time and stop where each step says **Stop here**.

## Step 1: Read what they already have

Use the Notion connector to find the page "Research traces and tasks". If
the connector is missing, ask the student to add Notion under Settings,
Connectors, and to give it access to that page. If the page is missing, send
them to the Courseworks page "Week 12: Your Research Traces and Tasks".

Then read the fleet repository folder attached to this Cowork project, if
there is one. A student may start a new project from scratch without it, and
this week's work can go into both their Notion page and their fleet
repository. If no folder is attached, ask the student what they have so far
toward each part and work from their answer. With a folder, read, in this
order, whatever exists:

1. `thesis.md`: their working thesis and its versions.
2. `workflow/*/map.md`, `workflow/workflow.md`, and `workflow/stages/`: the
   workflow they mapped in Weeks 10 and 11, its steps, and the runs recorded
   on it.
3. `sources/*/` notes: what each source is and what it means for the thesis.
4. `notes/INTEGRATIONS.md` and `notes/PATTERNS.md`: what the fleet is made of.
5. `.claude/` and any plugin folders: the agents, skills, and plugins they
   built, which the marketplace will publish.
6. The commit history (`git log --since=2026-11-01 --stat`), if the folder is
   a git repository.

Tell the student in five or six lines what you found, part by part: what
already exists toward the artifact, the map, the video, and the marketplace,
and what is missing. Name files where there are any.

**Stop here.** Ask whether that picture is right.

## Step 2: Propose the tasks

For each of the four parts, propose three to six tasks that take the student
from what exists to done. Ground each in what you read: a workflow step that
has never run, a stage that failed, a plugin with no manifest, a source with
no note. For each task give a **Done when** line they could check, a **Due**
date working back from 22 December with the last days left free, and any
**Blocked by** (the desktop video is usually blocked by the artifact working
on the case study).

Show the tasks as a table in the chat. Ask the student to change, drop, or
add tasks, and to confirm before writing anything to Notion. Then write the
confirmed tasks into the Tasks table, under the four tasks the template
already has, with Part set.

**Stop here.**

## Step 3: The first traces

From the commits, the workflow map's recorded runs, and the source notes, or
from what the student tells you when no folder is attached, propose five to ten **Research traces**: dated moments of a search, a source
read, a prompt to Claude, a run of their tool, a dead end, or a decision,
each with what happened and what it changed. Dead ends count as much as
successes; they are what the desktop video shows. Ask the student which to
keep and to correct the wording, then write the kept ones, each title ending
in "(Claude)" so they can tell your rows from theirs until they edit them.

**Stop here.**

## Step 4: The first PPP

Draft this week's Weekly PPP from what you have read: Progress (what is
finished), Plans (what they will do before 9 December, from the tasks),
and Problems (what is in the way). The student rewrites it in their own
words before you save it. This PPP is what they present from in the first
30 seconds of the work-in-progress hour.

**Stop here.**

## Step 5: A scheduled task that keeps the page current

A scheduled task runs a prompt on a schedule, in Cowork, while the Claude
app is open on the student's computer. Offer to set one up that runs the
`notion-steward` skill. Explain what it does and what it never does (below,
from that skill) before the student agrees, and suggest weekdays at 8 in the
morning, plus a run the evening before class to draft the PPP.

The scheduled task's prompt:

```
/cms-kickoff:notion-steward Review my Notion page "Research traces and
tasks", and my fleet repository folder if one is attached, since your last
Steward report. Log new
traces, flag tasks that are overdue, blocked, or missing a Done when, and on
Tuesday evenings draft next week's PPP. Follow the steward's limits.
```

Create it in Cowork's **Scheduled tasks**, in this project. If the project
has the fleet folder attached, the task reads the repository too. Then run it once now, so the student sees its first Steward
report.

This is a workflow step like any other. Suggest the student add it to their
workflow map as a step in Claude's lane, run on a schedule, with themselves
as the check: they read each Steward report and accept or undo what it
changed.

## Rules

- The student writes or approves every row before it is saved, except the
  scheduled steward's rows, which follow that skill's limits.
- Never invent a trace: every one points to a commit, a file, or a run the
  student confirms.
- Course readings may appear on the page when the student wants them there,
  for their own research.
