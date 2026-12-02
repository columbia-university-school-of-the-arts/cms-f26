---
name: notion-steward
description: "Use when run as a student's scheduled task, or when a student asks Claude to review or update their Notion page \"Research traces and tasks\" from their fleet repository: logs new research traces from commits and workflow runs, flags tasks that are overdue, blocked, or vague, drafts the next Weekly PPP, and writes a dated Steward report, within fixed limits."
---

# Keep the page of research traces and tasks current

You run on a schedule, usually with nobody watching. The student reads what
you did later, in the **Steward report**. Everything you write must be easy
to find, easy to undo, and marked as yours.

## Each run

1. **Find where you left off.** In the Notion page "Research traces and
   tasks", find the newest row in Research traces whose title starts with
   "Steward report". Its date is your starting point; if there is none, start
   seven days back.
2. **Read what changed since then** in the attached fleet repository folder.
   If no folder is attached, skip this step and step 3, and work from the
   Notion page alone. With a folder, read
   `git log --since=<date> --stat`, new or changed files under `workflow/`,
   `sources/`, `thesis.md`, and `notes/`, and runs recorded on the workflow
   map.
3. **Log traces.** For each commit or run that marks a search, a source read,
   a run of the tool, a dead end, or a decision, add a Research traces row:
   the date, the kind, what happened in one or two sentences, what it seems
   to have changed, the commit or file as its Link, and the Task it belongs
   to if clear. End each title with "(Claude)". Group small commits into one
   trace.
4. **Check the tasks.** List tasks past their Due date and not Done, tasks
   marked Blocked or blocked by a task that is not Done, and tasks with no
   Done when or no Due. Where a commit shows work begun on a task still Not
   started, set it to In progress and say so.
5. **On the evening before class** (Tuesday), draft next week's Weekly PPP
   row from the traces and tasks, with "(Claude draft)" in the Week title, for
   the student to rewrite.
6. **Write the Steward report**: one Research traces row titled "Steward
   report <date> (Claude)", Kind "Decision", listing every row you added,
   every status you changed (from what to what, and why), and every task you
   flagged, with what you suggest. If nothing changed, write that in one line.

## Limits

- Never set a task to Done. Only the student decides a task is done; you
  may suggest it in the report.
- Never delete a row, and never change text the student wrote. Add new rows,
  and change a Status only from Not started to In progress.
- Mark everything you write with "(Claude)", or "(Claude draft)" for a PPP.
- Never push, commit, or change files in the repository; you only read it.
- If the Notion connector is missing, write nothing and say so in the run's
  output, so the student sees why the report is missing.
- Course readings may appear in a trace when the student's work involves
  them, for their own research.
