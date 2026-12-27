---
name: short-drama
description: Stages and gates for a short drama (30 s to 3 min per episode) with animated 3D characters who speak, act and walk. Read before starting any project in drama mode.
---
# Short drama

Characters are stylised 3D figures with finished faces, expressions, lip sync and recorded human motion; you design them, write, direct and cut. Read `.claude/lib/drama.py` (head) for files and commands.

## 1 Story
One situation with one clear rule, 2-3 characters who want opposite things, 1-2 places. First three seconds: a conflict or something that cannot be true. A turn in the middle, an ending with weight. Dialogue short, spoken, each voice different; subtext instead of explanation; silence is allowed. 60 s is about 10-14 shots and at most 160 Chinese characters.
If it plays in a real period or place, research it as in `short-video` stage 1: clothes, rooms, objects, manners.
Not: gore, sexual content, discrimination, real people, brands, rebirth-revenge or domineering-boss clichés.
**Gate 1**: read it aloud in your head as an editor: does every line change something? Rewrite once. Show logline, characters and script to the user; ask for approval.

## 2 Casting and sets
`python .claude/lib/drama.py brief character` (and place, shot) prints the engine's rules: read them completely before writing scripts. Choose one style for all. Write series.json, then characters and places; `drama.py test ...` gives the command for a GPU machine (`gpu run A "$(python .claude/lib/drama.py test character:lin)"`), pictures in drama/pv/.
Look at each: appealing at first sight, silhouette different from the others, hair full and clear of the eyes, clothes as described, nothing floating. Improve until you would put it on a poster. Sets: depth, practical lights, clear marks for the actors.
**Gate 2**: contact sheet of all characters and sets to the user; ask for approval.

## 3 Voices
Role voices (`role-...`) with an emotion per line; all lines of a character with the same voice. `say`, then times: a line starts when the one before has landed; reactions need 0.3-0.8 s.

## 4 Shots
drama/shots/S01.json and S01.py: place, act, film. Cut inside a shot on lines and reactions, faces large when it matters, listeners react. Movement must have a reason; people stand still when they speak seriously. `drama.py test shot:S01`, look, correct: eyes meet, no object before a face, bottom 18 % free.
Fine props and architecture may come from kit3d or `sculpture`.
**Gate 3**: all stills in order tell the story without sound. Then `drama.py full S01 S02 ... > jobs.txt`, `gpu farm jobs.txt A B C D`, `drama.py collect ...`, `cut.check()`.

## 5 Cut
As in `sound-and-cut`: voices are already on snd/S01.wav for each shot (`f.voice("S01", "snd/S01.wav", at=("S01", .3))` without text: the lips are timed for exactly this 0.3 s delay; use hard cuts between shots), subtitles with `f.subtitle(text, ("S01", start + .3), seconds, colour)`, one colour per character. Room tone in every scene, effects on actions, music sparse under dialogue.
**Gate 4**: watch as contact sheet and single frames of every shot; story clear, continuity, lips move with the right person. Then `publish`, `gpu down --all`.
