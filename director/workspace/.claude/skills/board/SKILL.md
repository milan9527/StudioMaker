---
name: board
description: The board - the film shot by shot on the user's page. How to make a fast moving draft of the whole film before the expensive rendering, how to put it on the page, and how to carry out the user's changes to single shots. Read before filming (stage 4) and whenever a message begins with [逐镜修改].
---
# The board

The user changes a film shot by shot: they play each one, set length, light, camera, words, write wishes, and press "apply". Your part: a draft early, only what changed again and again, honest states.

## 1 Draft of the whole film
When models and voices exist and before any full render:
1. Moving drafts of all shots: kit3d `blender -b --factory-startup -P film/shots.py -- s01,s02,s03 draft` (several shots of one set in one call; spread the sets over the machines); stylised people `drama.py draft S01 .. > jobs.txt`, `gpu farm`, `drama.py collect`; realistic people `real.sh film S01 draft`. They land in dr/.
2. Sets for choosing cameras (kit3d shots only): `blender -b --factory-startup -P .claude/lib/bench.py -- stage scenes/x.blend` once for every set, again when the set changes. Dense grass and leaves are left out by themselves; tell the user that the film has them.
3. `film/edit.py` complete, with voices, music, captions, ending with `f.go({clip: what one sees, ...})`: one short phrase in the user's language for every clip ("木塔从老照片里升起"). `python film/edit.py draft` (under a minute).
4. Look at every draft (three frames of each): subject clear, no camera inside something, light tells the form. Correct first.
5. `show_board`. In a message: 2-3 lines, what the film does now, which two or three shots you would still change. Then stop and wait: no question, no rendering. The user presses "渲染正片" when they are content. In automatic mode go on yourself.

## 2 [逐镜修改]
The message carries data. Do every item, exactly, and nothing else:
- `shots.ID.seconds` new length: in shots.py and edit.py; words in it must still fit, otherwise say so. `look`: a name in shoot3d.LOOKS (for sets with their own lamps change these in the same sense). `moves`: closer farther left right higher lower around still slower faster: change the keys so that it is clearly visible (about a third of the way), subject still well framed. `camera.from`, `camera.to`: exactly these keys (p place, q target, lens; metres, Z up); only `from`: the shot begins there and keeps its kind of movement; if a wall or thing is in the way, take the nearest free place and say it. `lines.ID`: new words: record the line again with the same voice (`say`), empty = remove the line; then check the length of the shot. `note`: a wish in words.
- `drop`, `order`: clips out of the cut or in this order; voices and music follow; no gap, no line without its picture.
- `render: final`: after the changes render at full quality what is not final yet, cut, `show_board`, `publish`. Without it: a draft.
How:
1. Say in one line what you are about to do. Bring up a machine only if a picture changes: words, order, length of a card need none.
   New words need a voice machine, which may take minutes to start: start `nohup say ... > snd/say.log 2>&1 &` first of all and make the pictures meanwhile.
2. For a changed shot delete dr/ID, and fr/ID too (its frames no longer fit), make its draft again. Untouched shots keep their frames: never render them again.
3. `python film/edit.py draft` (or without draft when all is final), look at the changed shots and at the cuts before and after them, `show_board` with a note naming the changed shots.
4. One or two lines: what changed, what you had to decide. Then wait.
A change to a finished film: draft first, unless the user asked for final at once; then only these shots at full quality, new cut, `publish` again.
A small round should take 1-3 minutes. Keep one machine up while the user is working; it ends by itself after 20 minutes.

## Old films
A film made before the board existed: add `f.go({...})` to film/edit.py in place of `f.run(...)` (read the clips' content from PLAN.md and the shot list), run `python film/edit.py`; for sets run one `shots.py -- s01 still 0.5` so that film/cameras.json exists. No new rendering.
