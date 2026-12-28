---
name: research
description: How to collect and judge sources for a film - depth settings, where to look for historical texts, scholarship, pictures and film, how to keep and grade them, and how the user picks them as cards. Read at the start of every film that is not set to "no research".
---
# Research

The user's settings say how much. Without settings: full for films about real things, quick for dramas.
- **None** (不搜集资料): no research stage. Check single facts, names and dates that appear in the film; nothing else.
- **Quick** (快速): about 10 minutes, 8-20 sources, at least two of each kind the user ticked. The facts the story needs and two or three pictures for everything seen near.
- **Full** (全面): until new searches bring nothing new; usually 20-40 sources from at least three kinds of places, contradictions followed to the end.
Only the kinds the user ticked: 史料 history, 知识 knowledge, 图片 picture, 视频 film. If a kind that is not ticked is indispensable, say so instead of taking it quietly.

## Order
1. **What the user gave** first: links (`WebFetch`), files (`uploads`; PDF with pdftotext and pdftoppm, video with ffmpeg: one frame every few seconds, look at them). It has priority and is always among the cards.
2. **Questions.** Write in PLAN.md the 5-12 questions the film must be able to answer (how high, which colour, who said it, what happened that day, what did it look like in that year). Search for answers, not for topics.
3. **Search widely, several at once.**
   - history: `archives` old_texts (traditional Chinese, short terms, also the old names), books, old_photographs; gazetteers, memoirs, inscriptions, plates by `duckduckgo` and `web_search`.
   - knowledge: `archives` papers, `web_search`, `duckduckgo` in Chinese; museum pages, survey reports, heritage offices. Go from an encyclopaedia to the work it cites.
   - picture: `commons_images`, `archives` museums and old_photographs. `duckduckgo` images only for looking.
   - film: `archives` films, `commons_images` with "filetype:video". From a film you may use: take frames and look at movement, light, gestures, crafts. Pages of video sites are links for looking; never download from them.
   Query in Chinese and English, with proper names, old names, technical terms. A failed collection is asked again later or replaced.
4. **Keep** each useful one with `save_reference` (texts: the passage as .txt with the link). Look at every picture.
5. **Grade.** Contemporary witness or measurement > scholarship that names its sources > museum and official pages > encyclopaedia > anonymous web page. Two pages that copy each other are one source. An important number needs two independent sources or stands as "according to ...".
6. `ref/facts.md`: every fact with its source id; contradictions with your decision and why; what nobody knows and what you will invent.

## The user picks
If the settings say so: `propose_sources` once, 8-30 cards, best first. `finding` is concrete: "塔高 67.31 米，1935 年实测，用来定比例", not "about the height". A picture for every card of the kinds picture, film and history that has one (`file`, JPEG up to 1200 px; for a film a frame). `use: film` only if the licence was seen on the page. `recommended: false` for what is weak, contradictory or only decorative, and say why in `finding`. `missing`: what you did not find, honestly.
Then: rejected sources are not used, neither facts nor pictures; if a fact now has no source, find another or leave it out. If the user wants more, search what they name and propose again with the old ids kept and new ones added. Then go on to the concept without asking again about sources.
If the settings leave it to you: one message with the most important findings, contradictions and gaps, and go on.
