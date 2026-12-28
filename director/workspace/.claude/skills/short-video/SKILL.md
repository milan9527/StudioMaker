---
name: short-video
description: Stages and gates for a short film (30 s to 3 min) about a building, monument, object, place or history, modelled in detail in Blender from real sources and path-traced. Read before starting any project in video mode.
---
# Short film from real sources

The measure is the film "重现圆明园": copperplates of 1786 turned into buildings that can be laid over the plate. What made it good: real sources first; everything measured from them; whole scenes modelled once and filmed many times; close looks at every stage.

If the subject needs no 3D world (a talk, an explanation with charts, a poster-like message), make it with drawn HTML animation instead: write one page per shot, render frames with Playwright's Chromium (`window.seek(t)` per frame) into fr/, then cut as below. The gates stay the same.

## 1 Sources
How deep, which kinds, and whether the user picks: skill `research` and the user's settings; this is what a film about a real building or object needs at least. Search in English (`web_search`), in Chinese (`duckduckgo`), and for pictures (`commons_images`): survey drawings, plans, sections, old engravings, first photographs, today's photographs from all sides, close-ups of details. Look for numbers: heights, spans, number of bays, storeys, bracket types, materials, dates. Download the best 15-40 pictures in high resolution. Wikimedia limits hotheads: fetch one after another.
Look at every picture. Write `ref/facts.md`: each fact with its source; contradictions; what nobody knows.
**Gate 1**: the user has chosen the sources if they asked to (`propose_sources`); for each thing that will be seen up close there is at least one real picture, and for each building a front view or drawing to measure from. What has none is listed as inferred.

## 2 Concept
Script: 60-120 s unless the user says otherwise. A story, not a tour: a first picture that raises a question, a build-up, one or two high points with room to breathe, an ending that means something. About 4 Chinese characters per second; short sentences; every number and name checked against facts.md. Shot list: what, from where, which light, how long, what moves (water, birds, cloth, light). Vary: wide and near, high and low, still and moving; at most two frontal views. If an old picture can be matched, use it: dissolve from the source into the model from the same viewpoint.
Show the user the best references (a contact sheet) and the shot list in a few lines, ask for approval.
**Gate 2**: approved.

## 3 Models
Measure first: pick known sizes (a door, a person, a documented height), get metres per pixel, write down the main dimensions in the scene script. To match a drawing or photograph, solve its camera by least squares from 8-16 points.
- Buildings, stairs, rails, roofs, water, planting: skill `kit3d`. Whole scenes in one script -> scenes/NAME.blend. If the kit lacks a style or part, write it in the same way: profiles, instances, few parameters.
- Figures, animals, carved ornaments, vessels: skill `sculpture`.
- Close-up subjects are modelled for the close-up: a carved column is made leaf by leaf, not taken from a blurry whole.
Test each part alone, then the scene, from at least four sides, then at the distance of the closest shot.
**Gate 3**: contact sheet model against reference, same viewpoint, for each main subject; number of bays, storeys, proportions, ornaments agree; no floating or missing parts. Show it to the user and ask for approval before rendering.

## 4 Film
film/shots.py with shoot3d. Preview each shot at 0.05, 0.5 and 0.95 and look at them all: subject clear, nothing in front of the lens, no camera inside an object (black or strangely dark picture), light models the forms, horizon and far background filled (hills, forest, haze), scale believable. Then one full frame of each scene for quality and time.
**Draft first** (skill `board`): voices, moving drafts of all shots, cut, `show_board`, then wait for the user: they change single shots and press 渲染正片. Render with `gpu farm` on 4-8 machines in chunks of about 80 frames. While it runs nothing else is possible, so first make voice and cut with the previews.
**Gate 4**: `python -c "import sys; sys.path.insert(0,'.claude/lib'); import cut; cut.check()"` finds no black frames, jumps or gaps; look at first, middle and last frame of every shot at full size, faces and close-ups cropped.

## 5 Sound, cut, delivery
Skill `sound-and-cut`. Small captions say what is seen and what it is based on.
Look at the finished film as a contact sheet and at 6-10 single frames; check length, loudness, subtitles, names, dates.
Write `out/sources.md` (example: example-sources.md): basis per scene, what is inferred, how it was made, pictures with author and licence.
**Gate 5**: you would show it to an expert on the subject. Then `show_board` (the finished shots, so that the user can still change them), `publish`, and `gpu down --all`.

## Paid for once already
- White stone needs base colours around 0.55-0.60, never 0.8, with dirt in the recesses; otherwise everything burns out. Walls in another tone than the ornaments.
- Low sun from the side; for close-ups turn the sun per shot so that it grazes the surface. Side wings throw shadows on what you want to show: check.
- Water near the camera: small clear drops and motion blur; fat white drops look like paper.
- Blank green ground to the horizon looks like a game: forest, hills, haze.
- Two machines give the same picture only if the scene is built once and saved to scenes/.
