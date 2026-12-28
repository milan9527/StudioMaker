---
name: sound-and-cut
description: Voice-over, music, ambience, effects, subtitles, captions and the final cut of a film. Read before recording voices or cutting.
---
# Sound and cut

- `say --voices` lists voices; documentary: doc-male-alt, epic-male, elegant-female. One call for all lines. Then plan the cut from the real lengths: every shot is as long as its line plus air; leave 1-2 shots without words.
- `film/edit.py` with the class Film of `.claude/lib/cut.py` (read its head). `f.plan()` first: no overlapping lines, no missing frames. Previews stand in for frames, so cut before you render, and render exactly the lengths of the cut.
- Dissolves of 0.4-0.6 s within a chapter, 1-1.5 s between chapters, hard cuts on rhythm (lists, heads). First 5 seconds decide.
- Music follows the story: at most three moods, changes hidden under dissolves. Ambience for each place, louder near water. Voice always on top (ducking is built in).
- Captions `label=`: what it is and what it is based on. `mark` stays: films with AI help carry a visible mark.
- Run the cut on this machine: `python film/edit.py` (a 2-minute film takes about 4 minutes).
