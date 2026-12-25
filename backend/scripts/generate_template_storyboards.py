"""Regenerate the bundled, ready-to-edit storyboards for templates (all, or the ids given).

Run from backend/:  python -m scripts.generate_template_storyboards [template-id ...]
Review the output before committing: sample brands and figures are fictional placeholders.
"""
import json, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from studiomaker import catalog
from studiomaker.storyboard import Brand, Brief, generate_storyboard

out = Path(__file__).resolve().parent.parent / "studiomaker" / "template_storyboards"
only = set(sys.argv[1:])

def gen(t):
    t0 = time.time()
    brief = Brief(idea=t.example, template_id=t.id, style_id=t.style_id, aspect_ratio=t.aspect_ratio,
                  shots=t.shots, pacing=t.pacing, tone=t.tone, audience=t.audience, language="zh-CN", kind=t.kind,
                  brand=Brand(**t.brand.model_dump()))
    for attempt in range(3):
        try:
            sb = generate_storyboard(brief)
            break
        except Exception as e:
            print(t.id, "retry", e, flush=True); time.sleep(5)
    else:
        return t.id, "FAILED"
    if len(sb.shots) != t.shots or sb.aspect_ratio != t.aspect_ratio:
        print(t.id, f"WARNING shots={len(sb.shots)} aspect={sb.aspect_ratio}", flush=True)
    (out / f"{t.id}.json").write_text(json.dumps(sb.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")
    return t.id, f"{len(sb.shots)} shots, {time.time()-t0:.0f}s"

todo = [t for t in catalog.TEMPLATES if not only or t.id in only]
with ThreadPoolExecutor(6) as pool:
    for tid, res in pool.map(gen, todo):
        print(tid, res, flush=True)
