"""Templates, visual styles and voices offered in the UI.

Styles and templates are written as English briefs for the model; names and descriptions are
what users see. Each style's swatch is used by the frontend to draw a preview.
"""
import json
from pathlib import Path

from pydantic import BaseModel

from . import config, music


class Style(BaseModel):
    id: str
    name: str
    description: str
    swatch: list[str]          # preview colors (background first)
    brief: str                 # design direction given to the model
    renderer: str = "html"     # html | blender (photorealistic) | puppet (animated 3D characters, dramas only)


class SampleBrand(BaseModel):
    name: str = ""
    slogan: str = ""
    call_to_action: str = ""
    colors: list[str] = []


class Template(BaseModel):
    id: str
    category: str
    name: str
    description: str
    style_id: str
    aspect_ratio: str
    shots: int
    pacing: str                # calm | standard | fast
    tone: str
    example: str               # sample idea shown in the composer
    structure: str             # narrative structure given to Claude
    audience: str = ""
    cover: str = ""            # preview image served by the frontend
    kind: str = "narrated"     # narrated | drama
    brand: SampleBrand = SampleBrand()
    storyboard: dict | None = None   # complete, ready-to-edit storyboard (loaded from template_storyboards/)


STYLES = [
    Style(id="realistic", name="真实 3D", description="Blender 建模与光线追踪，接近实拍，制作时间较长",
          swatch=["#2B2622", "#C79A5B", "#7C8B6F", "#E8DCC8", "#8A4B2D"], renderer="blender",
          brief="Photorealistic 3D: real-scale sets with scanned props and materials, natural or studio light, "
                "shallow depth of field, slow cinematic camera moves. It must read as live-action footage."),
    Style(id="comic", name="漫画剧场", description="线条利落的漫画人物与光影场景，适合短剧和故事",
          swatch=["#F4E9DC", "#D94F4F", "#2F4B7C", "#F2B84B", "#2A2433"],
          brief="Modern webtoon / anime drama: clean confident dark outlines of varying weight, cel shading with one shadow "
                "tone and a rim light, expressive large eyes, natural head-to-body ratio of about 1:6.5, detailed hair shapes "
                "with highlights; painted-looking interiors and streets with perspective, layered depth, warm key light against "
                "cool shadows, mood set by light and colour."),
    Style(id="anime", name="二次元动漫", description="日系动画质感，明亮大眼睛与通透光影",
          swatch=["#EAF3FB", "#4C7BD9", "#FF8FA3", "#FFD166", "#2B2D42"],
          brief="Japanese TV-anime look: thin precise dark-brown outlines, clean flat colours with one crisp cel shadow and soft gradient light, large luminous "
                "eyes with layered highlights, small nose and mouth, glossy hair with angular strands and a light band; airy painted backgrounds "
                "with big skies, sun flares and coloured shadows (blue-violet instead of grey)."),
    Style(id="flat", name="扁平插画", description="干净的几何形状与柔和配色，通用耐看",
          swatch=["#F3F6FB", "#3D5AFE", "#FFB74D", "#26A69A", "#263238"],
          brief="Flat vector illustration from simple geometric shapes, no outlines, soft shadows "
                "made of darker flat tones, generous whitespace, friendly rounded forms."),
    Style(id="isometric", name="等距 2.5D", description="等距视角的小场景，适合产品与流程",
          swatch=["#EEF1F8", "#5B6CFF", "#2EC4B6", "#FF9F1C", "#1D2140"],
          brief="Isometric 2.5D illustration on a 30-degree grid: blocks, devices and buildings "
                "with three-tone shading (top light, left mid, right dark), clean diorama scenes."),
    Style(id="papercut", name="剪纸层叠", description="纸张层叠与投影，温暖有手作感",
          swatch=["#F6E7D2", "#C8553D", "#588B8B", "#F28F3B", "#2D3142"],
          brief="Layered paper-cut look: stacked organic shapes with soft drop shadows between "
                "layers, subtle paper grain via SVG noise, gentle parallax between layers."),
    Style(id="ink", name="水墨国风", description="宣纸留白、墨色晕染与印章红",
          swatch=["#F2EEE3", "#1F1F1F", "#6B6B6B", "#B83B30", "#8FA39A"],
          brief="Chinese ink-wash (shuimo) aesthetic: rice-paper background, ink strokes and "
                "washes built from blurred SVG paths, mountains and mist, a red seal accent, "
                "vertical calligraphic titles in Noto Serif CJK SC, slow contemplative motion."),
    Style(id="neon", name="赛博霓虹", description="暗色背景上的发光线条与网格",
          swatch=["#0D0B1E", "#FF2E97", "#00E5FF", "#7C4DFF", "#F5F3FF"],
          brief="Cyberpunk neon: deep indigo background, glowing strokes using layered "
                "drop-shadows, perspective grid floor, scanlines, glitch accents on transitions."),
    Style(id="swiss", name="瑞士极简", description="网格排版、大字号与强烈色块",
          swatch=["#FFFFFF", "#111111", "#E30613", "#F2F2F2", "#9E9E9E"],
          brief="Swiss International typographic style: strict grid, oversized bold type, "
                "asymmetric layouts, large flat color blocks, kinetic typography as the main "
                "visual, crisp linear motion."),
    Style(id="datajournal", name="数据新闻", description="图表为主角，严谨清晰",
          swatch=["#FAFAF7", "#1B4965", "#5FA8D3", "#EE6C4D", "#293241"],
          brief="Data-journalism explainer: charts are the hero (bars, lines, maps, unit "
                "charts), precise axes and labels, annotations that draw on, numbers counting up, "
                "restrained palette with one highlight color for the key insight."),
    Style(id="memphis", name="孟菲斯波普", description="撞色、波点与几何碎片，活泼年轻",
          swatch=["#FFF4E0", "#FF6B6B", "#4ECDC4", "#FFE66D", "#1A1A2E"],
          brief="Memphis pop design: clashing bright colors, squiggles, dots, zigzags and "
                "confetti shapes, thick black outlines, bouncy elastic motion."),
    Style(id="lineart", name="线条手绘", description="单线描边动画，像在白板上作画",
          swatch=["#FFFFFF", "#222831", "#3A86FF", "#FFBE0B", "#E5E5E5"],
          brief="Single-weight line-art drawn on screen: SVG strokes animated with "
                "stroke-dashoffset like a whiteboard explainer, minimal spot color fills."),
    Style(id="pixel", name="复古像素", description="8-bit 像素与游戏感",
          swatch=["#1B1B3A", "#F7D354", "#E84855", "#3BCEAC", "#FFFFFF"],
          brief="Retro 8-bit pixel art: everything drawn on a coarse pixel grid with "
                "image-rendering pixelated canvas, limited 8-color palette, stepped motion, "
                "game UI elements such as HP bars and dialog boxes."),
    Style(id="blueprint", name="科技蓝图", description="工程蓝图、线框与标注",
          swatch=["#0B3D91", "#FFFFFF", "#7FB3FF", "#FFD166", "#06245C"],
          brief="Engineering blueprint: deep blue background with a fine grid, white wireframe "
                "drawings, dimension lines and callouts that draw on, monospace annotations."),
    Style(id="glass", name="玻璃拟态", description="柔光渐变与磨砂玻璃卡片，现代科技感",
          swatch=["#101828", "#7F56D9", "#36BFFA", "#F670C7", "#F9FAFB"],
          brief="Modern glassmorphism: soft blurred gradient orbs in the background, frosted "
                "glass cards with backdrop-filter, thin light borders, smooth floating motion, "
                "polished product-launch feel."),
]

TEMPLATES = [
    # Marketing
    Template(id="product-launch", category="营销推广", name="新品发布", style_id="glass",
             aspect_ratio="16:9", shots=6, pacing="standard", tone="自信、令人期待",
             description="悬念开场、亮点逐一揭晓，结尾行动号召",
             example="发布一款主打 7 天续航的智能手表 Aurora Watch",
             structure="Teaser hook with the product silhouette; the problem it solves; reveal; "
                       "three key features each with a big number or icon; social proof or "
                       "availability; end card with brand, slogan and call to action.",
             audience="关注智能穿戴的年轻上班族",
             brand=SampleBrand(name="Aurora Watch", slogan="一次充电，陪你一周", call_to_action="现已开启预约")),
    Template(id="app-demo", category="营销推广", name="App 功能演示", style_id="flat",
             aspect_ratio="9:16", shots=6, pacing="fast", tone="轻快、实用",
             description="手机界面动效演示核心功能，适合应用商店与信息流",
             example="一款记账 App：拍小票自动记账、预算提醒、月度报表",
             structure="Pain-point hook; phone mockup UI appears; one feature per shot shown as "
                       "animated UI (taps, cards sliding, charts filling); recap of benefits; "
                       "download call to action with app name.",
             audience="想要轻松记账的年轻人",
             brand=SampleBrand(name="小账本", slogan="拍一下，账就记好了", call_to_action="应用商店搜索「小账本」")),
    Template(id="promo", category="营销推广", name="促销活动", style_id="memphis",
             aspect_ratio="9:16", shots=4, pacing="fast", tone="热烈、紧迫",
             description="限时优惠、价格冲击与倒计时",
             example="双十一全场 5 折，前 1000 名送礼盒",
             structure="Explosive hook with the offer; price drop animation with strikethrough; "
                       "what's included and the deadline with a countdown; urgent call to action.",
             audience="价格敏感的线上购物用户",
             brand=SampleBrand(name="优选好物", slogan="一年一次，全场五折", call_to_action="立即抢购")),
    Template(id="brand-story", category="营销推广", name="品牌故事", style_id="papercut",
             aspect_ratio="16:9", shots=6, pacing="calm", tone="真诚、温暖",
             description="从初心到愿景的叙事，建立情感连接",
             example="一家坚持手工烘焙 20 年的社区面包店",
             structure="Origin moment; the founder's belief; craft and details; the people it "
                       "serves; milestones; brand promise and logo end card.",
             audience="注重品质与温度的社区居民",
             brand=SampleBrand(name="麦田面包坊", slogan="二十年，只做一件事", call_to_action="欢迎来店里坐坐")),
    # Education
    Template(id="science", category="知识科普", name="科普讲解", style_id="flat",
             aspect_ratio="16:9", shots=5, pacing="standard", tone="清晰、好奇",
             description="提出问题、拆解原理、总结要点",
             example="为什么天空是蓝色的？",
             structure="Curious question as the hook; everyday observation; the mechanism step by "
                       "step with labeled diagrams; a surprising fact; one-sentence summary.",
             audience="对自然现象好奇的中学生"),
    Template(id="kids", category="知识科普", name="儿童启蒙", style_id="memphis",
             aspect_ratio="16:9", shots=4, pacing="calm", tone="活泼、可爱、简单",
             description="拟人化角色和简单句子，适合 3-8 岁",
             example="认识四季：春夏秋冬各有什么变化",
             structure="A cute mascot greets the viewer; one simple idea per shot with big "
                       "friendly visuals; a tiny quiz or repetition; cheerful goodbye. Use very "
                       "short sentences children understand.",
             audience="3 到 8 岁的小朋友和家长"),
    Template(id="history", category="知识科普", name="历史故事", style_id="ink",
             aspect_ratio="16:9", shots=6, pacing="calm", tone="厚重、娓娓道来",
             description="时间线推进，人物与事件串联",
             example="张骞出使西域与丝绸之路的开辟",
             structure="Atmospheric opening with the era and place; context; key events along an "
                       "animated timeline or map; turning point; legacy and why it matters today.",
             audience="喜欢历史的大众观众"),
    Template(id="tutorial", category="知识科普", name="操作教程", style_id="lineart",
             aspect_ratio="16:9", shots=5, pacing="standard", tone="耐心、直接",
             description="分步骤演示，每步一个要点",
             example="三步学会手冲咖啡",
             structure="What you will learn and what you need; one numbered step per shot with a "
                       "clear diagram; common mistake to avoid; recap of all steps.",
             audience="想在家做咖啡的新手"),
    # Data
    Template(id="annual-report", category="数据报告", name="年度总结", style_id="datajournal",
             aspect_ratio="16:9", shots=6, pacing="standard", tone="专业、振奋",
             description="关键数字、增长曲线与里程碑",
             example="公司 2026 年度：营收增长 48%，用户突破 1000 万",
             structure="Year title card; headline metric counting up; growth chart; breakdown by "
                       "segment; milestones timeline; thank-you and outlook.",
             audience="公司员工、投资人与合作伙伴",
             brand=SampleBrand(name="星辰科技", slogan="一起走得更远", call_to_action="")),
    Template(id="data-insight", category="数据报告", name="数据洞察", style_id="datajournal",
             aspect_ratio="1:1", shots=4, pacing="standard", tone="客观、有洞见",
             description="一个核心结论，用图表讲清楚",
             example="中国新能源车渗透率十年变化",
             structure="State the surprising insight; the chart that proves it, built up "
                       "progressively; the driver behind it; what it means next.",
             audience="关注行业趋势的商业读者"),
    Template(id="news-brief", category="数据报告", name="新闻快讯", style_id="swiss",
             aspect_ratio="9:16", shots=4, pacing="fast", tone="中立、简洁",
             description="标题冲击、要点罗列、来源注明",
             example="今日科技要闻：三条你需要知道的消息",
             structure="Bold headline; one news item per shot with a key number or quote; "
                       "source line; follow call to action.",
             audience="通勤路上刷手机的科技爱好者",
             brand=SampleBrand(name="科技早知道", slogan="", call_to_action="关注，每天三分钟")),
    # Social
    Template(id="knowledge-card", category="社交短视频", name="知识卡片", style_id="swiss",
             aspect_ratio="9:16", shots=5, pacing="fast", tone="干货、利落",
             description="竖屏大字排版，一屏一个知识点",
             example="提高专注力的 4 个方法",
             structure="Hook title promising value; one tip per shot as big kinetic typography "
                       "with a small supporting icon; save-and-share call to action.",
             audience="想提升效率的职场人",
             brand=SampleBrand(name="效率研究所", slogan="", call_to_action="收藏，转发给需要的人")),
    Template(id="quote", category="社交短视频", name="金句海报", style_id="ink",
             aspect_ratio="9:16", shots=3, pacing="calm", tone="治愈、有力量",
             description="意境画面配一句好话",
             example="关于坚持的一句话",
             structure="Atmospheric scene; the quote appears line by line; signature and gentle "
                       "closing image.",
             audience="需要一点鼓励的年轻人"),
    # Corporate
    Template(id="company-intro", category="企业宣传", name="公司介绍", style_id="isometric",
             aspect_ratio="16:9", shots=6, pacing="standard", tone="可信、专业",
             description="我们是谁、做什么、为什么选择我们",
             example="一家为中小企业提供云财务软件的 SaaS 公司",
             structure="Mission statement; the problem in the market; what we do shown as an "
                       "isometric workflow; proof points (customers, numbers); team or culture; "
                       "contact end card.",
             audience="中小企业主与财务负责人",
             brand=SampleBrand(name="云账通", slogan="让财务简单一点", call_to_action="预约免费演示")),
    Template(id="recruiting", category="企业宣传", name="招聘宣传", style_id="memphis",
             aspect_ratio="9:16", shots=5, pacing="fast", tone="有活力、真诚",
             description="团队氛围、岗位亮点与福利",
             example="招聘前端工程师：远程办公、弹性工时",
             structure="We're hiring hook; what the team builds; role highlights; perks as "
                       "playful icons; how to apply.",
             audience="有 3 年以上经验的前端工程师",
             brand=SampleBrand(name="星辰科技", slogan="一起做有意思的产品", call_to_action="投递简历：jobs@example.com")),
    Template(id="event-invite", category="企业宣传", name="活动邀请", style_id="neon",
             aspect_ratio="16:9", shots=4, pacing="standard", tone="隆重、期待",
             description="主题、嘉宾、时间地点与报名",
             example="2026 AI 开发者大会，11 月 20 日上海",
             structure="Event name reveal; theme and highlights or speakers; date, venue and "
                       "agenda; register call to action.",
             audience="AI 开发者与技术管理者",
             brand=SampleBrand(name="AI 开发者大会 2026", slogan="", call_to_action="扫码报名")),
    # Festive
    Template(id="festival", category="节日祝福", name="节日祝福", style_id="papercut",
             aspect_ratio="9:16", shots=3, pacing="calm", tone="喜庆、温馨",
             description="节日元素与祝福语，可加品牌落款",
             example="中秋节祝福：月圆人团圆",
             structure="Festive scene with the holiday's symbols; the greeting appears with "
                       "celebratory motion; warm closing with optional brand signature.",
             audience="客户、朋友与家人"),
]

# Polly neural voices (cmn-CN has a single neural voice)
# Amazon Polly voices. Mandarin voices designed for this app (voices/voices.json) are put in front of them below.
# The first voice of a language and gender is its default.
VOICES = [
    {"id": "Zhiyu", "name": "知语（普通话·女·标准）", "language": "zh-CN", "polly_language": "cmn-CN", "gender": "female"},
    {"id": "Hiujin", "name": "晓晴（粤语·女）", "language": "yue-CN", "polly_language": "yue-CN", "gender": "female"},
    {"id": "Ruth", "name": "Ruth（美式·女）", "language": "en-US", "polly_language": "en-US", "gender": "female"},
    {"id": "Joanna", "name": "Joanna（美式·女）", "language": "en-US", "polly_language": "en-US", "gender": "female"},
    {"id": "Danielle", "name": "Danielle（美式·女）", "language": "en-US", "polly_language": "en-US", "gender": "female"},
    {"id": "Matthew", "name": "Matthew（美式·男）", "language": "en-US", "polly_language": "en-US", "gender": "male"},
    {"id": "Stephen", "name": "Stephen（美式·男）", "language": "en-US", "polly_language": "en-US", "gender": "male"},
    {"id": "Gregory", "name": "Gregory（美式·男）", "language": "en-US", "polly_language": "en-US", "gender": "male"},
    {"id": "Amy", "name": "Amy（英式·女）", "language": "en-GB", "polly_language": "en-GB", "gender": "female"},
    {"id": "Arthur", "name": "Arthur（英式·男）", "language": "en-GB", "polly_language": "en-GB", "gender": "male"},
    {"id": "Kazuha", "name": "Kazuha（日语·女）", "language": "ja-JP", "polly_language": "ja-JP", "gender": "female"},
    {"id": "Takumi", "name": "Takumi（日语·男）", "language": "ja-JP", "polly_language": "ja-JP", "gender": "male"},
    {"id": "Seoyeon", "name": "Seoyeon（韩语·女）", "language": "ko-KR", "polly_language": "ko-KR", "gender": "female"},
    {"id": "Lea", "name": "Léa（法语·女）", "language": "fr-FR", "polly_language": "fr-FR", "gender": "female"},
    {"id": "Remi", "name": "Rémi（法语·男）", "language": "fr-FR", "polly_language": "fr-FR", "gender": "male"},
    {"id": "Vicki", "name": "Vicki（德语·女）", "language": "de-DE", "polly_language": "de-DE", "gender": "female"},
    {"id": "Daniel", "name": "Daniel（德语·男）", "language": "de-DE", "polly_language": "de-DE", "gender": "male"},
    {"id": "Lucia", "name": "Lucía（西语·女）", "language": "es-ES", "polly_language": "es-ES", "gender": "female"},
    {"id": "Sergio", "name": "Sergio（西语·男）", "language": "es-ES", "polly_language": "es-ES", "gender": "male"},
    {"id": "Camila", "name": "Camila（葡语·女）", "language": "pt-BR", "polly_language": "pt-BR", "gender": "female"},
    {"id": "Thiago", "name": "Thiago（葡语·男）", "language": "pt-BR", "polly_language": "pt-BR", "gender": "male"},
]

# Narrators that suit the bundled templates; the rest use the default voice of the storyboard's gender
TEMPLATE_VOICES = {
    "real-product": "warm-male", "real-coffee": "gentle-female", "real-interior": "luxury-female", "real-tea": "elegant-female",
    "real-dessert": "lively-female", "real-nature": "doc-male", "real-moon": "doc-male", "real-voyage": "epic-male",
    "product-launch": "tech-male", "app-demo": "lively-female", "promo": "promo-male", "brand-story": "warm-male",
    "science": "young-male", "kids": "kids-female", "history": "doc-male", "tutorial": "teacher-female",
    "annual-report": "business-male", "data-insight": "news-female", "news-brief": "news-female",
    "knowledge-card": "young-male", "quote": "elegant-female", "company-intro": "business-male", "recruiting": "girl-female",
    "event-invite": "business-male", "festival": "gentle-female", "travel-guide": "gentle-female",
    "restaurant-menu": "lively-female", "real-estate": "luxury-female", "course-promo": "teacher-female",
    "product-compare": "young-male", "customer-case": "business-male", "onboarding": "teacher-female",
    "project-pitch": "business-male", "how-it-works": "tech-male", "safety-training": "teacher-female",
    "public-service": "elegant-female", "recipe": "lively-female", "fitness": "gentle-female", "book-summary": "elegant-female",
    "bedtime-story": "sleep-female", "wedding-invite": "gentle-female",
}
# Music and, where the whole template plays in one kind of place, ambience
TEMPLATE_SOUND = {
    "real-product": ("tech", ""), "real-coffee": ("warm", "room"), "real-interior": ("calm", "room"), "real-tea": ("chinese", "birds"),
    "real-dessert": ("romantic", "room"), "real-nature": ("calm", "birds"), "real-moon": ("mysterious", "space"),
    "real-voyage": ("epic", "ocean"), "product-launch": ("tech", ""), "app-demo": ("upbeat", ""), "promo": ("upbeat", ""),
    "brand-story": ("warm", ""), "science": ("mysterious", ""), "kids": ("playful", ""), "history": ("chinese", ""),
    "tutorial": ("warm", ""), "annual-report": ("tech", ""), "data-insight": ("tech", ""), "news-brief": ("tech", ""),
    "knowledge-card": ("playful", ""), "quote": ("tender", ""), "company-intro": ("upbeat", ""), "recruiting": ("upbeat", ""),
    "event-invite": ("tech", ""), "festival": ("chinese", ""), "travel-guide": ("upbeat", ""), "restaurant-menu": ("playful", ""),
    "real-estate": ("warm", ""), "course-promo": ("upbeat", ""), "product-compare": ("tech", ""), "customer-case": ("warm", ""),
    "onboarding": ("upbeat", ""), "project-pitch": ("tech", ""), "how-it-works": ("tech", ""), "safety-training": ("tech", ""),
    "public-service": ("tender", ""), "recipe": ("playful", ""), "fitness": ("upbeat", ""), "book-summary": ("tender", ""),
    "bedtime-story": ("calm", "night"), "wedding-invite": ("romantic", ""),
}
# Voices of an earlier release, still named in saved jobs and drafts
_VOICE_ALIASES = {"Serena": "gentle-female", "Vivian": "lively-female", "UncleFu": "doc-male", "Dylan": "young-male",
                  "Eric": "promo-male"}

_CATALOG_DIR = Path(__file__).parent
TEMPLATES.extend(Template.model_validate(t) for t in json.loads(
    (_CATALOG_DIR / "additional_templates.json").read_text(encoding="utf-8")))
for _name in ("drama_templates.json", "realistic_templates.json"):       # shown first
    TEMPLATES[:0] = [Template.model_validate(t) for t in json.loads((_CATALOG_DIR / _name).read_text(encoding="utf-8"))]
if not config.RENDER_POOLS:
    STYLES[:] = [s for s in STYLES if s.renderer != "blender"]
    TEMPLATES[:] = [t for t in TEMPLATES if t.style_id in {s.id for s in STYLES}]
if not config.TTS_POOLS:      # Polly has one Mandarin voice, too few for a conversation
    TEMPLATES[:] = [t for t in TEMPLATES if t.kind != "drama"]
_STORYBOARDS = _CATALOG_DIR / "template_storyboards"
for _t in TEMPLATES:
    _f = _STORYBOARDS / f"{_t.id}.json"
    if _f.exists():
        _t.storyboard = json.loads(_f.read_text(encoding="utf-8"))
        _t.storyboard.setdefault("voice", TEMPLATE_VOICES.get(_t.id, ""))
        if not _t.storyboard.get("music"):
            _t.storyboard["music"], _place = TEMPLATE_SOUND.get(_t.id, ("warm", ""))
            for _s in _t.storyboard["shots"]:
                _s.setdefault("ambience", _place)

if config.TTS_POOLS:      # spoken by Qwen3-TTS on a GPU (tts_agent.py)
    VOICES[:0] = [{**{k: v[k] for k in ("id", "name", "group", "description", "gender", "role") if k in v},
                   "language": "zh-CN", "engine": "qwen"}
                  for v in json.loads((_CATALOG_DIR / "voices" / "voices.json").read_text(encoding="utf-8"))]

for _v in VOICES:
    _v["sample"] = f"/voice-{_v['id']}.mp3"      # recorded by scripts/voice_samples.py

# Offered in the short-drama studio only: they need characters
DRAMA_STYLES = [
    Style(id="toy3d", name="3D 潮玩", description="Q 版潮玩人物，圆润可爱，光线追踪质感", renderer="puppet",
          swatch=["#8FB3BD", "#E2492F", "#2B2B33", "#E8B04A", "#F4DCC8"],
          brief="Animated collectible-figure look (designer blind-box toys, but alive): 1:2.8 head-to-body (make_doll head 0.50), big smooth heads with large printed eyes, small bodies 1.3-1.5 m tall, "
                "satin vinyl skin, soft fabrics, chunky rounded sets with rich materials, warm studio-quality light, shallow depth of field."),
    Style(id="cel3d", name="3D 三渲二", description="动漫线稿加平涂的立体人物，修长利落，接近国漫和日漫", renderer="puppet",
          swatch=["#F7F1E6", "#1D1A26", "#E5402F", "#2F7FA6", "#F2C14E"],
          brief="High-class anime series made in 3D: elegant slender people of about 4.5 heads (make_doll height 1.65, head 0.37), flat two-tone cel shading with crisp ink lines, dynamic hair, "
                "clear plain colours with one strong accent, painted-looking sets, dramatic light and colour, bold camera angles."),
    Style(id="film3d", name="3D 动画电影", description="家庭动画电影质感：立体五官、发丝和布纹，光影柔和", renderer="puppet",
          swatch=["#9DB5B2", "#D8BC94", "#7A3E2B", "#36445E", "#F6D9C6"],
          brief="Contemporary 3D animated feature film: about 1:3.8 head-to-body (make_doll height 1.60, head 0.42), stylised people with expressive large eyes, modelled noses, soft skin, combed hair and "
                "woven cloth; believable but simplified sets, cinematic light with a clear key and coloured rim, gentle depth of field."),
    Style(id="ink3d", name="3D 水墨", description="立体的水墨动画：淡墨晕染、毛笔勾线、宣纸留白", renderer="puppet",
          swatch=["#F3ECDD", "#2B2B2E", "#8A8F94", "#B5392B", "#4F6F64"],
          brief="Chinese ink-wash animation in three dimensions: slender figures in thinned ink with brush outlines on rice paper, much empty white space, distant mountains and roofs dissolving into mist, "
                "near-black to pale grey with a single accent of cinnabar or indigo. Calm wide pictures, slow camera, few props."),
    Style(id="clay3d", name="3D 黏土定格", description="手捏黏土小人，指纹和压痕清晰，一格一格地动", renderer="puppet",
          swatch=["#E9C9A0", "#C9653B", "#6F8F63", "#5B4636", "#F3E9D8"],
          brief="Stop-motion film with hand-modelled clay puppets (make_doll height 1.30, head 0.52, body_width 1.25): fat rounded forms with dents and fingerprints, small glossy bead eyes, warm earthy "
                "colours, crooked table-top sets of clay, wood and card, warm lamp light, shallow depth of field. Humour through timing."),
    Style(id="felt3d", name="3D 羊毛毡", description="毛茸茸的羊毛毡玩偶和布艺布景，温暖治愈", renderer="puppet",
          swatch=["#F1E7D6", "#D98E73", "#8FA38A", "#6E7F9C", "#4B3F3A"],
          brief="Stop-motion film with needle-felted wool dolls (make_doll height 1.30, head 0.52): soft plump fuzzy figures with small bead eyes, clothes of felt with visible stitches, sets of felt, "
                "cotton wool, thread and wood, muted natural colours with one warm accent, soft window light."),
] if config.RENDER_POOLS else []
# Of the character library only: modelled on the GPU of modeling.py (humans.py), not yet cast in dramas
HUMAN_STYLES = [
    Style(id="real3d", name="写实国漫", description="接近真人的国漫电影质感：真实皮肤、发丝和布料，真人动作", renderer="human",
          swatch=["#EFE9E1", "#1E7F86", "#2A2524", "#D9A58B", "#31485A"],
          brief="Near-photorealistic Chinese 3D animated film: real proportions, fine skin, single hairs, woven and embroidered cloth. Costume drama."),
] if config.MODEL_QUEUE_URL or config.LOCAL_GPU else []
STYLE_BY_ID = {s.id: s for s in [*STYLES, *DRAMA_STYLES, *HUMAN_STYLES]}
TEMPLATE_BY_ID = {t.id: t for t in TEMPLATES}
VOICE_BY_ID = {v["id"]: v for v in VOICES}
# What the model chooses from: "-alt" voices are second takes of a style, offered to users only
# and "role" voices play characters in short dramas
CASTING = [v for v in VOICES if not v["id"].endswith("-alt") and not v.get("role")]
AMBIENCE = [{"id": id, "name": name} for id, name in {
    "rain": "下雨", "storm": "暴风雨", "wind": "风声", "ocean": "海浪", "stream": "溪流", "night": "夜晚虫鸣", "birds": "鸟鸣",
    "city": "街道", "room": "安静室内", "office": "办公室", "fire": "炉火", "space": "深空低鸣", "underwater": "水下", "train": "列车"}.items()]
MUSIC = [{"id": id, "name": mood.name, "sample": f"/music-{id}.mp3"} for id, mood in music.MOODS.items()]


def is_realistic(style_id: str) -> bool:
    return style_id in STYLE_BY_ID and STYLE_BY_ID[style_id].renderer == "blender"


def is_puppet(style_id: str) -> bool:
    """3D characters who act (studio3d.py)."""
    return style_id in STYLE_BY_ID and STYLE_BY_ID[style_id].renderer == "puppet"


def is_human(style_id: str) -> bool:
    """Realistic people (humans.py)."""
    return style_id in STYLE_BY_ID and STYLE_BY_ID[style_id].renderer == "human"


def in_blender(style_id: str) -> bool:
    return is_realistic(style_id) or is_puppet(style_id)


def find_voice(voice_id: str) -> dict | None:
    return VOICE_BY_ID.get(voice_id) or VOICE_BY_ID.get(_VOICE_ALIASES.get(voice_id, ""))


def describe_voices(voices: list[dict]) -> list[dict]:
    """What the model needs to cast a narrator."""
    return [{key: v[key] for key in ("id", "name", "description", "language", "gender") if key in v} for v in voices]
