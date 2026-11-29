# My cut

One row per shot, in the order the cut plays. Clip is a file in clips/, or `title:` and the text of a title card (its Out is its length). In and Out are m:ss; empty means the whole clip. Narration is a file in narration/, or empty. Caption is your text on screen. Hide is optional: x,y,w,h boxes to cover with a mosaic, separated by `;`. Render with `.venv/bin/python render.py`.

| Clip | In | Out | Narration | Caption | Hide |
|---|---|---|---|---|---|

<!-- An example row: | commons.webm | 0:02 | 0:14 | | Your caption here. | 40,20,600,80 | -->
