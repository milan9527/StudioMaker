"""The shared skills of the director as data for the page 经验库: frontend/skills.json. Run after a change to director/workspace/.claude/skills. --check: is it up to date?"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS, OUT, COVERS = ROOT / "director/workspace/.claude/skills", ROOT / "frontend/skills.json", ROOT / "frontend/skills"
FLOWS = ["short-video", "short-drama", "guofeng-drama", "team-production"]          # whole ways from idea to film: offered on the page 自由创作 (also in director/api/kit.py)
GROUPS = ["流程", "人物", "场景", "声音与剪辑", "检查"]
# skills written before this page existed: title, group, one sentence
OLDER = {
    "short-drama": ("短剧制作总流程", "流程", "从故事、选角、录音到分镜和剪辑的阶段与关卡，30 秒到 3 分钟的短剧都按它走。"),
    "short-video": ("短视频制作流程", "流程", "介绍、纪录、复原类短片怎么立意、查资料、建模、拍摄和剪辑。"),
    "research": ("查找史料与参考", "流程", "怎样找到可靠的史料、图片和影像，记录来源，并交给用户挑选。"),
    "board": ("镜头板", "流程", "把整部片子摆成一排镜头，逐镜修改，满意后再渲染正片。"),
    "realistic-people": ("写实人物", "人物", "能说话、有表情的写实人物：选角、新建、表演和拍摄。"),
    "kit3d": ("建筑与场景工具箱", "场景", "搭建中外建筑、园林、水面，以及打光和摄影的全部工具。"),
    "sculpture": ("图片变雕塑", "场景", "把一张清楚的图片变成立体的雕像、动物、纹样和器物。"),
    "model-bench": ("单个模型工作台", "场景", "一轮一轮打磨一个可重复使用的模型，并存入模型库。"),
    "sound-and-cut": ("声音与剪辑", "声音与剪辑", "旁白、配乐、环境声、字幕和最后的剪辑。"),
}


def read(folder):
    head, body = re.match(r"---\n(.*?)\n---\n(.*)", (folder / "SKILL.md").read_text(), re.S).groups()
    field = lambda k: (m := re.search(rf"^{k}: (.*)$", head, re.M)) and m.group(1).strip()
    meta = dict(re.findall(r"(\w+): (.*?)(?=, \w+: |\}$)", field("metadata") or ""))
    name, old = field("name"), OLDER.get(folder.name, (None, None, None))
    assert name == folder.name, f"{folder.name}: name is {name}"
    tools = sorted({t for t in re.findall(r"\.claude/lib/(\w+\.py)", body) if (SKILLS.parent / "lib" / t).exists()})
    item = {"name": name, "title": meta.get("title") or old[0] or name, "group": meta.get("group") or old[1] or "流程", "from": meta.get("from", ""),
            "summary": meta.get("summary") or old[2] or field("description"), "tools": tools, "body": body.strip()}
    if name in FLOWS:
        item["flow"] = True
        head_of = lambda f: dict(re.findall(r"^(\w+): (.*)$", f.read_text().split("---")[1], re.M))
        item["roles"] = [{"name": f.stem, "title": h["title"], "description": h["description"]} for f in sorted(folder.glob("agents/*.md"), key=lambda f: "writer director storyboard voice producer reviewer".find(f.stem)) if (h := head_of(f))]
    if (COVERS / f"{name}.jpg").exists():
        item["cover"] = f"/skills/{name}.jpg"
    assert item["group"] in GROUPS, item["group"]
    return item


def main():
    items = sorted((read(f.parent) for f in SKILLS.glob("*/SKILL.md")), key=lambda i: (not i["from"], GROUPS.index(i["group"]), i["name"]))
    text = json.dumps({"groups": GROUPS, "skills": items}, ensure_ascii=False, indent=1) + "\n"
    if "--check" in sys.argv:
        sys.exit(0 if OUT.exists() and OUT.read_text() == text else "frontend/skills.json is old: run python scripts/build_skills.py")
    OUT.write_text(text)
    print(OUT.relative_to(ROOT), len(items), "skills", *(f"{i['name']}（{i['title']}）" for i in items))


if __name__ == "__main__":
    main()
