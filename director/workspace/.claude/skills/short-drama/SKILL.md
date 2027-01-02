---
name: short-drama
description: Stages and gates for a short drama (30 s to 3 min per episode) with 3D characters who speak and act, near-realistic or stylised. Read before starting any project in drama mode.
---
# Short drama

You design the characters, write, direct and cut. Two engines, never mixed in one film; choose before writing, because the story must fit what the people can do:
- **Realistic people** (skill `realistic-people`; read it now if you take it): the look of a Chinese 3D animation film. First choice for period stories of one to three grown-ups with long hair and robes that live from dialogue and looks: they walk in, stand, talk, listen, gesture. They cannot sit, run, fight, touch or handle things on camera.
- **Stylised figures** (`.claude/lib/drama.py`, read its head): finished faces, expressions, lip sync, recorded human motion. For everything else: today, children, old people, comedy, much movement, sitting, props in hands.
Whenever realistic people walk, greet or gesture, read `human-motion`: real skeleton, motion capture, measured.
For Chinese period, wuxia or myth stories also read `guofeng-drama` (what earlier films taught); before every gate `film-check`.
If the user names a style, that decides. Otherwise choose yourself and say which one and why at gate 1.

## 1 Story
One situation with one clear rule, 2-3 characters who want opposite things, 1-2 places. First three seconds: a conflict or something that cannot be true. A turn in the middle, an ending with weight. Dialogue short, spoken, each voice different; subtext instead of explanation; silence is allowed. 60 s is about 10-14 shots and at most 160 Chinese characters.
If it plays in a real period or place, research it (skill `research`, following the user's settings): clothes, rooms, objects, manners, how people spoke; real events and customs often give the better story.
Not: gore, sexual content, discrimination, real people, brands, rebirth-revenge or domineering-boss clichés.
**Gate 1**: read it aloud in your head as an editor: does every line change something? Rewrite once. Send logline, characters and the complete script to the user as text; ask for approval.

## 2 Casting and sets
(Realistic people: casting, sets, scenes as in their skill, gates as here; everything about drama.py below is for stylised figures.)
`python .claude/lib/drama.py brief character` (and place, shot) prints the engine's rules: read them completely before writing scripts. Choose one style for all. Write series.json, then characters and places; `drama.py test ...` gives the command for a GPU machine (`gpu run A "$(python .claude/lib/drama.py test character:lin)"`), pictures in drama/pv/.
Look at each: appealing at first sight, silhouette different from the others, hair full and clear of the eyes, clothes as described, nothing floating. Improve until you would put it on a poster. Sets: depth, practical lights, clear marks for the actors.
**Gate 2**: contact sheet of all characters and sets to the user; ask for approval.

## 3 Voices
Role voices (`role-...`) with an emotion per line; all lines of a character with the same voice. `say`, then times: a line starts when the one before has landed; reactions need 0.3-0.8 s.

## 4 Shots
drama/shots/S01.json and S01.py: place, act, film. Cut inside a shot on lines and reactions, faces large when it matters, listeners react. Movement must have a reason; people stand still when they speak seriously. `drama.py test shot:S01`, look, correct: eyes meet, no object before a face, bottom 18 % free.
Fine props and architecture may come from kit3d or `sculpture`.
Realistic people: real/scenes/S01.json, `perform`, `film ... stills`, then `film ... clip` lines for `gpu farm`. Give 30-40 % of the film to cutaways without people (the place, the object the story is about, weather), filmed with shoot3d from the same sets.
**Gate 3**: all stills in order tell the story without sound; then the moving draft on the board (skill `board`), and the user's changes to single shots until they press 渲染正片. Then (stylised) `drama.py full S01 S02 ... > jobs.txt`, `gpu farm jobs.txt A B C D`, `drama.py collect ...`, `cut.check()`.

## 5 Cut
As in `sound-and-cut`: voices are already on snd/S01.wav for each shot. Stylised: `f.voice("S01", "snd/S01.wav", at=("S01", .3))` without text, the lips are timed for exactly this 0.3 s delay. Realistic: `at=("S01", 0)`. Hard cuts between shots, subtitles with `f.subtitle(text, ("S01", start + .3), seconds, colour)`, one colour per character. Room tone in every scene, effects on actions, music sparse under dialogue.
**Gate 4**: watch as contact sheet and single frames of every shot; story clear, continuity, lips move with the right person. Then `show_board`, `publish`, `gpu down --all`.
