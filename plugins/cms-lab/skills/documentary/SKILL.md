---
name: documentary
description: "Week 12: a guided session, one step at a time, in which the student films and edits a first cut of their desktop documentary from screen recordings. take.py records a browser take by clicking (Playwright's recorder writes every click as a line of Python) and replays it on video with a visible pointer, click rings, and labels; capture.py records the macOS desktop with the pointer and clicks; render.py turns cut.md, a Markdown edit list the student writes, into a captioned video, a .srt, and a small -share.mp4 to post. Works in ~/cms-lab/documentary, not in a repository."
---

# The documentary lab

Help the student film and edit their desktop documentary. Three scripts do
the mechanical work: `take.py` films the browser from a script, `capture.py`
films the desktop, and `render.py` cuts the footage from an edit list. The
student decides what is filmed, in what order, and with what words.

This is a guided session. Students have Claude Code but may be new to it, and
most have never edited video. Lead them through the steps below in order, one
at a time: say what is about to happen, ask for their choice, run it, show
them the result, ask what they see, and wait. The steps match the evening's
exercises T1 to T5, R1, and R2 on the class steps page.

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

## Start here

**Where the student is.** Before anything else, look at the lab folder and
tell the student, in two or three lines, what this session makes (a first cut
of a minute or two, filmed on Wikimedia Commons, which they post for the
critique) and how far they already are:

| If the folder has | They are at |
|---|---|
| no `takes/*.py` | Step 1 |
| a take but no `clips/<take>.webm` | Step 2 |
| a take clip but no desktop clip (`clips/desktop.*`) | Step 3 |
| clips, and `cut.md` with no rows | Step 4 |
| rows in `cut.md` but nothing in `out/` | Step 5 |
| a render, and no `frames/*-record.md` | Step 6 |
| `frames/*-record.md`, and no Hide box in `cut.md` | Step 7 |
| a render with Hide boxes | Step 8 |

Offer to resume at that step or to start again at Step 1, and let them choose.
A student who pastes a prompt from the steps page ("Record a take called
commons...") has chosen that step: go to it.

**One step at a time.** Each step below says what to tell the student before
running anything, what to ask, what to run, and what they should see. End
every step where it says **Stop here**: say in one line what the next step is
and wait for the student to say go. Never run two steps in one turn, and never
start a recording without telling the student first what will appear on their
screen and what they do to finish it.

## Step 1: T1, record a take by clicking

Tell the student: a take is a short browser shot recorded by clicking. When
you start the recorder, **two windows** open: a browser on Wikimedia Commons,
and Playwright's recorder, which writes a line of Python for each click,
typed word, and choice. They click through the site; closing the browser
window ends the take and saves it as `takes/<name>.py`.

Ask: **What will you search for on Commons?** Any subject of their own.
Suggest the route: search, click a result (a side panel opens), click **More
Details** for the file page, scroll to **Metadata**, click one category at the
foot of the page, then close the browser. Ask for a name for the take
(`commons` if they have none).

Run `.venv/bin/python take.py record <name> https://commons.wikimedia.org` in
the background and say: the windows are open; click through, then close the
browser, and tell me when you have.

When they say they are done, open `takes/<name>.py` and read it with them,
line by line in plain words ("this line types 'Dodge Hall' in the search
box"). Ask: what does this file record that a video of the same clicks would
not? (The element each click hit, in order: the script is a record of what
was clicked.)

**Stop here.** Next is Step 2, playing the take back on video.

## Step 2: T2, play it back, then change it

Tell the student: playing a take replays their clicks in a browser at
1920x1080 and films it into `clips/<name>.webm`, with a drawn pointer that
travels to each target, a yellow ring on each click, and, with labels, a line
of text for each action. It takes about as long as the take.

Run `.venv/bin/python take.py play <name> --labels`, then open the clip for
them (`open clips/<name>.webm` on macOS, `explorer.exe clips` in WSL).

Ask: what would you change? Offer two examples: a different search word, or
a three-second hold on the metadata (`page.wait_for_timeout(3000)` after the
scroll). Make the one change they choose in the take, show them the changed
line, and play it again. Ask them to compare the two clips.

If a replay stops, `take.py` names the line and keeps the video up to there as
`clips/<name>.failed.webm`; see "Pace on Wikimedia Commons" below.

**Stop here.** Next is Step 3, recording the desktop.

## Step 3: T3, record the desktop

Tell the student: a take can film only a browser it drives. A desktop capture
films their screen, with the real pointer and clicks, which is how they will
film Claude at work. They choose the windows to film, and only the area
around those windows is recorded, so the menu bar, the clock, the Dock, and
the rest of the desktop stay out of the file. It records for a set time and
stops by itself.

Ask: what will be on screen? Suggest the Commons page beside this terminal,
or their take open in an editor. Ask how long (one minute by default).

Clear the screen first, together: turn on Do Not Disturb (Control Centre,
Focus) so no notification slides in; close or minimise windows that are not
in the shot, above all mail, messages, and a Finder window on their files.

On macOS, before the first capture, tell them macOS may ask for Screen
Recording permission for the app this session runs in, and that they must
allow it, quit the app, and reopen it.

1. Run `.venv/bin/python capture.py --pick`. It lists the open windows with a
   number each. Show the list and ask which windows to film.
2. Tell the student their desktop picture is about to change, then run
   `.venv/bin/python capture.py --windows <numbers>`. It changes the desktop
   picture on every screen: black is what will be recorded, and amber,
   lettered "not recorded", is not. It also saves a still of exactly that
   area as `frames/region-preview.png`; open it for them.
3. `--windows` brings the chosen apps to the front, but the area records
   whatever is on top in it, so a window in front of the chosen ones is
   filmed. It names any such window ("In front of the area: ..."): have the
   student move or minimise it, and put the filmed windows side by side, not
   overlapping. Then ask them to look at the desktop and the still: is
   everything they want inside the black, and is anything private in it? The area is fixed once
   recording starts, so a window moved out of it is cut off. If they want a
   different area, run `--windows` again.
4. Run `.venv/bin/python capture.py --seconds 60 desktop` with a timeout of
   two minutes, and tell them to start now. When it ends, their own desktop
   picture comes back by itself. If anything stops it early, run
   `.venv/bin/python capture.py --restore-desktop`.

Inside WSL, give them the Windows steps under "Desktop capture" below instead
and wait for the file.

Open the clip for them. Ask: what does this show that no script could?

**Stop here.** Next is Step 4, the edit list.

## Step 4: T4, the edit list

Tell the student: the whole edit is a table in `cut.md`, one row per shot, in
the order the cut plays. Show them the columns (below, under "The edit list").

Ask: which clips, in what order, and what title? Fill `cut.md` with a title
row and their clips, Clip, In, and Out only. Leave every Caption empty and
the title text as they gave it. Open `cut.md` for them and ask them to write
each caption in their own words, in the file or by telling you the exact
words. Never suggest wording.

**Stop here.** Next is Step 5, rendering the cut.

## Step 5: T5, render, change a row, render again

Tell the student: rendering turns the table into a video. It checks the
table first and lists every problem by row; then it writes the cut, its
captions as a `.srt`, and a small `-share.mp4` to post.

Run `.venv/bin/python render.py` and open the new cut for them. Ask them to
watch it and pick one change: swap two rows, or trim a shot by two seconds.
Make it, render again, and point out that both renders are in `out/`. Ask:
what changed between the two?

**Stop here.** Next is Step 6, the first reading exercise.

## Step 6: R1, three images of one file page

Tell the student: the take will save three versions of the Commons file page:
the page as a person sees it, as the browser's software reads it, and the
file's own record. Add `save_three` to their take where the file page is on
screen (see "The reading exercises" below), play it again, and open the three
files in `frames/` side by side.

Ask the two questions, and let them answer in their own words: which of the
three would a search engine, a classifier, or a platform use? What does the
record say that the picture does not, and what does the picture show that
the record leaves out?

**Stop here.** Next is Step 7, reading their own desktop.

## Step 7: R2, what your recording says about you

Tell the student: you will read their desktop capture the way a platform
would, and they decide what to hide before posting.

Run `.venv/bin/python render.py sheet desktop.mov --every 3` (use the
capture's real name; add `--in` and `--out` for the part of the clip the cut
uses). It makes one image of stills every three seconds, each labelled with
its time, so nothing that passes through is missed. Read the whole sheet and
list everything you can infer about the person: names, apps, file paths, the
time, the institution, what they research. Ask: what would you not post?

For each thing they name, pull a full-size still at the time the sheet shows
(`render.py frames desktop.mov <time>`), measure it, and add a Hide box to that
shot's row, a little larger than the text. Before rendering, check the boxes
with `render.py frames desktop.mov <time> --show-hide`, which outlines every
Hide box in red; show the student and adjust until each box covers what it
should. Render, then make a sheet of the new cut
(`render.py sheet out/<new cut>.mp4 --every 3`) and ask whether anything is
still readable.

**Stop here.** Next is Step 8, posting the cut.

## Step 8: Post the cut

Tell the student which file to post, `out/<cut>-share.mp4`, and its size. Ask
them to play it once from start to finish and check every Hide box held. They
post it in the course discussion in a new thread titled with their name, with
one line on what their finished documentary will argue. Then take stock (the
last section below).

## Reference

### The commands

| Command | What it does |
|---|---|
| `.venv/bin/python take.py record <name> <url>` | Opens a browser and Playwright's recorder on the URL. Every click, typed word, and choice becomes a line of Python in `takes/<name>.py`, written live in the recorder's second window. Closing the browser ends the take. |
| `.venv/bin/python take.py play <name> --labels` | Replays the take with video on, into `clips/<name>.webm`, at 1920x1080. A drawn pointer travels to each target, a ring marks each click, and `--labels` adds a caption for each action ("click: Metadata"). `--pause 800` slows it down. |
| `.venv/bin/python capture.py --pick` | Lists the open windows, each with a number. |
| `.venv/bin/python capture.py --windows <n>,<n>` | Marks the area around those windows: the desktop picture turns black there and amber elsewhere, a still of the area goes to `frames/region-preview.png`, and the next capture records only that area. |
| `.venv/bin/python capture.py --seconds 60 <name>` | Records the macOS desktop, pointer and clicks shown, into `clips/<name>.mov`, only the marked area if there is one. It stops by itself after the given seconds and puts the desktop picture back. |
| `.venv/bin/python capture.py --restore-desktop` | Puts the desktop picture back, if a capture did not. |
| `.venv/bin/python render.py` | Checks `cut.md`, lists every problem by row before rendering anything, then writes `out/cut-<date>-<time>.mp4`, its `.srt`, and `-share.mp4`, a 720p copy small enough to post. Earlier renders stay in `out/`. |
| `.venv/bin/python render.py frames <clip> <time> [<time> ...]` | Saves stills from a clip in `clips/` into `frames/`, at the clip's own size. Give a path such as `out/cut-<date>-<time>.mp4` to take stills from a render. `--show-hide` outlines the clip's Hide boxes from `cut.md` in red. |
| `.venv/bin/python render.py sheet <clip> --every 3` | One image of stills every three seconds, each labelled with its time, to check a whole shot. |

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

### The edit list, `cut.md`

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

### Rules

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

### Pace on Wikimedia Commons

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

### Desktop capture: permission and Windows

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

### The reading exercises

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

### Posting

The file to post is `out/cut-<date>-<time>-share.mp4`. Tell the student its
size; a two-minute cut is usually well under 25 MB. Before posting, play it
once from start to finish and check every Hide box held.

### Finish by taking stock

Nothing is committed or pushed. Show the student what is in
`~/cms-lab/documentary/`: the takes, the clips, `cut.md`, and each render in
`out/`. To pick up later: `cd ~/cms-lab && claude`, then
`/cms-lab:documentary`.
