---
name: documentary
description: "Week 12: film and edit the student's desktop documentary from screen recordings. take.py records a browser take by clicking (Playwright's recorder writes every click as a line of Python) and replays it on video with a visible pointer, click rings, and labels; capture.py records the macOS desktop with the pointer and clicks; render.py turns cut.md, a Markdown edit list the student writes, into a captioned video, a .srt, and a small -share.mp4 to post. Works in ~/cms-lab/documentary, not in a repository."
---

# The documentary lab

Help the student film and edit their desktop documentary. Three scripts do
the mechanical work: `take.py` films the browser from a script, `capture.py`
films the desktop, and `render.py` cuts the footage from an edit list. The
student decides what is filmed, in what order, and with what words. Students
have Claude Code but may be new to it: say what each command does in one
sentence before running it.

## Where the work lives

`~/cms-lab/documentary/`, a plain local folder. Not the fleet repository: no
clone, commit, or push. Recordings can show a student's desktop, names, and
sources, and video does not belong in the repository. If Claude Code is not
running inside `~/cms-lab`, stop and give the student this line, then have
them rerun `/cms-lab:documentary`:

```sh
mkdir -p ~/cms-lab && cd ~/cms-lab && claude
```

The machine should already be ready: `/cms-lab:init` installs FFmpeg and
Python and sets this lab up. Check `ffmpeg -version`, `ffprobe -version`, and
`python3 --version` (3.10 or later). If any is missing, stop and send the
student to `/cms-lab:init`.

## First run: set up the lab

`/cms-lab:init` runs these same steps for its Week 12 rows, so the two never
disagree.

1. Copy `assets/lab/` beside this skill to `~/cms-lab/documentary/` only if
   that folder does not exist. On later runs, never overwrite the student's
   `takes/`, `clips/`, `narration/`, `out/`, or `cut.md`. If the folder's
   scripts are older than the plugin's, copy the new `take.py`, `capture.py`,
   `render.py`, and `pointer.js` only after the student agrees.
2. Make the folder's own Python environment and install Playwright, pinned:

   ```sh
   cd ~/cms-lab/documentary
   python3 -m venv .venv
   .venv/bin/python -m pip install -r requirements.txt
   .venv/bin/python -m playwright install chromium
   ```

   The last command downloads Chromium, about 150 MB, once per machine. Inside
   WSL, if it reports missing libraries, run
   `sudo .venv/bin/python -m playwright install-deps chromium` and repeat it.

Run every script with `.venv/bin/python` from `~/cms-lab/documentary`.

## The five commands

| Command | What it does |
|---|---|
| `.venv/bin/python take.py record <name> <url>` | Opens a browser and Playwright's recorder on the URL. Every click, typed word, and choice becomes a line of Python in `takes/<name>.py`, written live in the recorder's second window. Closing the browser ends the take. |
| `.venv/bin/python take.py play <name> --labels` | Replays the take with video on, into `clips/<name>.webm`, at 1920x1080. A drawn pointer travels to each target, a ring marks each click, and `--labels` adds a caption for each action ("click: Metadata"). `--pause 800` slows it down. |
| `.venv/bin/python capture.py --seconds 60 <name>` | Records the macOS desktop, pointer and clicks shown, into `clips/<name>.mov`. It stops by itself after the given seconds. |
| `.venv/bin/python render.py` | Checks `cut.md`, lists every problem by row before rendering anything, then writes `out/cut-<date>-<time>.mp4`, its `.srt`, and `-share.mp4`, a 720p copy small enough to post. Earlier renders stay in `out/`. |
| `.venv/bin/python render.py frames <clip> <time> [<time> ...]` | Saves stills from a clip in `clips/` into `frames/`, at the clip's own size. Give a path such as `out/cut-<date>-<time>.mp4` to take stills from a render. |

`take.py record` holds the terminal until the student closes the browser. Run
it in the background (`run_in_background`) and tell the student to close the
browser window when the take is done, then read `takes/<name>.py` with them:
it is the list of what was clicked, in order. Give `take.py play` and
`render.py` a timeout of ten minutes.

A take is an ordinary Python script, so the student changes it as text and
plays it again: a different search word, or `page.wait_for_timeout(3000)` to
hold a shot for three seconds. A take is code. Read a take someone else wrote
before playing it.

The recorder's window is 1280x800 so it fits a laptop screen; `play` always
films at 1920x1080. With `--labels`, typing into a password field shows
"type: (hidden)". Never sign in inside a take: the recorder writes whatever is
typed, a password included, into `takes/<name>.py`.

A site behind a sign-in needs a saved session:
`.venv/bin/python take.py login <url>` opens a browser to sign in, and the
session is kept in `.auth/`, which is never shared. Later takes load it.

## The edit list, `cut.md`

One row per shot, in the order the cut plays:

| Clip | In | Out | Narration | Caption | Hide |
|---|---|---|---|---|---|
| title: What a file page keeps | | 0:03 | | | |
| commons.webm | 0:02 | 0:14 | | | |
| desktop.mov | 0:05 | 0:20 | | | 40,20,600,80 |

- **Clip** is a file in `clips/`, or `title:` and the text of a title card,
  whose Out is its length.
- **In** and **Out** are times in the clip, `m:ss` or `m:ss.s`. Empty means
  the start or the end of the clip.
- **Narration** is a file in `narration/` (a voice memo works), or empty. A
  shot without narration is silent. A shot whose narration runs longer than
  its footage holds its last frame.
- **Caption** is the text burned into the shot and written to the `.srt`.
- **Hide** is optional: boxes `x,y,w,h` in the clip's own pixels, separated by
  `;`, covered for the whole shot with a coarse mosaic that leaves no letter
  readable. Draw each box a little larger than what it hides. A Retina capture is about 2880 pixels wide,
  so measure on a still from `render.py frames`.

Every shot is scaled to fit 1920x1080 at 30 frames a second, with black bars
where the shape differs.

## Rules

- **The student writes every caption and every title.** When asked to make
  `cut.md`, fill Clip, In, and Out, and leave Caption empty. Never draft a
  caption, even when asked to fill the table "completely"; offer to read
  theirs back instead.
- **The student chooses every shot.** Propose a cut only when asked, and say
  it is a proposal.
- **Ask before filming `corpus/` or `sources/`.** Course readings in
  `corpus/` are copyrighted and stay on the student's machine; a library
  source in `sources/` may be too. Filming a page of one puts it in a posted
  video. Before a take or capture that would show either folder, say so and
  ask.
- Say what each command does before running it, and show real errors. Do not
  invent a result or film something the student did not choose.

## Pace on Wikimedia Commons

Week 12 practises on Wikimedia Commons, a public site whose file pages carry
the picture, its metadata, its categories, and structured "depicts"
statements. Play one take at a time with the default pause. If Commons
answers slowly or with an error page, wait a minute rather than replaying in
a loop.

Two things on Commons trip a replay, both found while testing this lab:

- Clicking a search result opens a side panel, not the file page. The file
  page is the panel's "More Details" link, so a take clicks that too.
- Once text is typed, the search box becomes a different element, so a
  recorded `...get_by_role("searchbox", ...).press("Enter")` can wait forever.
  Replace that line with `page.keyboard.press("Enter")`.

When a take fails, `take.py play` names the line of the take that stopped and
keeps the video up to that point as `clips/<name>.failed.webm`. Watch its end
to see what was on screen, fix that line, and play again.

## Desktop capture: permission and Windows

On macOS, the first capture triggers a request for Screen Recording
permission for the app Claude Code runs in. Say so before the first run.
Until the student allows it (System Settings, Privacy & Security, Screen &
System Audio Recording, then quit and reopen the app), FFmpeg either records
black frames or waits and records nothing. `capture.py` handles both: it keeps
a black file as `clips/<name>.black.mov`, stops a capture that runs 30 seconds
past its length, and prints the permission steps either way. Give it a
timeout of its `--seconds` plus a minute. macOS's own recorder (Cmd-Shift-5, Options, Show Mouse
Clicks) is the fallback; its file goes in `clips/` like any other.

Inside WSL, FFmpeg cannot see the Windows desktop, and `capture.py` prints the
Windows steps and stops. The student records on the Windows side with Xbox
Game Bar (Win+Alt+R to start and to stop; it records one app window) or OBS
Studio (a Display Capture source records the whole screen), then copies the
file from `/mnt/c/Users/<them>/Videos/Captures/` into `clips/`.

## The reading exercises

**R1, three images of one file page.** Add these two lines to a take at the
point where a Commons file page is on screen, then play it again:

```python
    from take import save_three
    save_three(page, "commons")
```

The record is read from the page's markup, so it works whichever tab (File
information or Structured data) is open and wherever the page is scrolled;
the screenshot shows what is in the window at that moment.

`save_three` writes three files to `frames/`: `commons-screen.png` (the page
as a person sees it), `commons-aria.txt` (the accessibility snapshot: the
page as the browser's software reads it, roles and names, no pixels), and
`commons-record.md` (the file's own record: its metadata table, its
categories, and its "depicts" statements, one item per line, or "(not on
this page)" for any it lacks; many files have no "depicts" yet). Open the three side by side with the student. The two lines they
write in reply are theirs.

**R2, what a recording says about its maker.** Pull stills from the desktop
capture with `render.py frames desktop.mov 0:05 0:20 0:40`, then read them as
a platform would when the student asks: every name, app, file path, time,
institution, and research subject the frames give away. The student decides
what stays private; add a Hide box for each choice to that shot's row,
measured on the still, render again, and check the new render with
`render.py frames out/cut-<date>-<time>.mp4 <time>`, where the time is the
moment in the cut, which differs from the time in the clip.

## Posting

The file to post is `out/cut-<date>-<time>-share.mp4`. Tell the student its
size; a two-minute cut is usually well under 25 MB. Before posting, play it
once from start to finish and check every Hide box held.

## Finish by taking stock

Nothing is committed or pushed. Show the student what is in
`~/cms-lab/documentary/`: the takes, the clips, `cut.md`, and each render in
`out/`. To pick up later: `cd ~/cms-lab && claude`, then
`/cms-lab:documentary`.
