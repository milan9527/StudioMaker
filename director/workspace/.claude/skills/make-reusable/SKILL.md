---
name: make-reusable
description: How to turn what worked in this project into a flow, skill or template for the user's toolbox (save_reusable). Read when the user wants to use a way of working, a style or a whole film again.
metadata: {title: 存成可复用的流程, group: 流程, from: , summary: 把一次成功的做法整理成流程、技能或模版，存进工具箱，下个项目直接用。}
---
# Make it reusable

Agree with the user in one question what they want to keep, if it is not clear: the **flow** (how to go from an idea to a film), a **skill** (one thing: a look, a camera move, a kind of character), or a **template** (flow plus the scenes, styles, sounds of this film; the content is new each time).

1. Folder `.claude/skills/NAME/` (short latin name, not one that exists). `SKILL.md` begins with
   ```
   ---
   name: NAME
   description: what it does and when to read it, in one or two sentences (this line decides whether it is found)
   ---
   ```
2. Write for somebody who has not seen this project: when to use it, what the user has to give, the steps with their checks, exact commands and values that proved right, what went wrong and how to avoid it. In the user's language, under 200 lines. Leave out the story of how it came about.
3. Scripts, scene files, styles, sounds, example pictures go beside it (`scripts/`, `scenes/`, `assets/`). Replace names, texts and paths of this film by parameters; paths relative to `$PROJECT` or to the folder of the skill. Nothing that can be made again (frames, caches). No personal data, no keys, no files whose licence forbids it. At most 200 MB.
4. A flow that works with roles has them in `agents/ROLE.md` (fields name, title, description; then the prompt). They can be ticked when the flow is chosen.
5. Try it: read only the new folder and carry out its first steps with other content in `work/try/`. Correct what was missing.
6. `save_reusable`. The user puts it into the toolbox with one click on the card.
