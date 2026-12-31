"""Story genres of the short-drama studio: what drives each one, what every episode must deliver, and how it usually fails."""
from pydantic import BaseModel


class Genre(BaseModel):
    id: str
    name: str
    description: str            # shown to users
    styles: list[str]           # drawing styles that suit it, best first
    music: str
    example: str                # sample idea
    drive: str                  # how pressure builds, for the writer
    deliver: str                # what an episode has to give the viewer
    avoid: str


GENRES = [
    Genre(id="suspense", name="悬疑怪谈", description="一个不对劲的细节，一步步收窄的生路", styles=["cel3d", "comic", "anime", "film3d"], music="tense",
          example="末班地铁上只剩女孩和一位老爷爷，妈妈在电话里说：别说话，你旁边座位上没有人",
          drive="A rule or fact that cannot be true; safe options, time and trust shrink step by step. The viewer sees the same clues as the hero.",
          deliver="One piece of the truth is settled and a new, worse question follows from it.",
          avoid="Darkness and noise instead of a threat; explaining the mystery in speeches; gore."),
    Genre(id="folklore", name="国风志怪", description="妖怪、灯影、旧约定，东方奇谈", styles=["cel3d", "ink3d", "toy3d", "comic", "ink"], music="chinese",
          example="长安上元夜，女捉妖师提着一盏只照影子的铜灯，走进西市尽头的灯铺",
          drive="One clear supernatural rule with a visible sign; an old debt or promise; who is human and who is not.",
          deliver="The rule is used in a way nobody expected and changes who we trust.",
          avoid="Lists of powers and ranks; magic that solves everything; long lore."),
    Genre(id="family", name="家庭温情", description="没说出口的爱，被一个旧物件说破", styles=["film3d", "felt3d", "comic"], music="tender",
          example="儿子嫌奶奶总寄咸菜，春节回家却看见一本写满他口味的旧本子",
          drive="Duty and pride pull against love; small daily objects carry what people do not say.",
          deliver="Someone understands something about another person and acts differently because of it.",
          avoid="Shouting matches; villains; illness used only for tears."),
    Genre(id="comedy", name="轻喜剧", description="小误会一路升级，最后翻个大跟头", styles=["toy3d", "clay3d", "comic", "flat"], music="playful",
          example="冰箱里的蛋糕少了一块，室友认真审问每个人，最后发现是自己梦游吃的",
          drive="A trivial goal pursued far too seriously; each fix makes it worse.",
          deliver="A complete joke with set-up, escalation and a reversal the characters deserve.",
          avoid="Jokes about looks or groups of people; explaining the joke."),
    Genre(id="youth", name="校园青春", description="第一次勇敢，第一次说真话", styles=["cel3d", "anime", "film3d", "comic"], music="warm",
          example="转学生每天在黑板角落写一句暗号，直到有一天有人回了一句",
          drive="A secret, a dare or a deadline at school; the fear of being seen as one really is.",
          deliver="A character dares something small and real, with a consequence.",
          avoid="Minors in romance beyond innocent friendship; bullying shown as entertaining."),
    Genre(id="workplace", name="职场成长", description="把事做成，靠本事赢得尊重", styles=["toy3d", "comic", "clay3d", "flat"], music="upbeat",
          example="发布会前十分钟演示机坏了，全场只有实习生敢拆开它",
          drive="A concrete task with a clock; a mistake, a missing resource, someone who doubts; skill is shown, not claimed.",
          deliver="A checkable result, and a change in who gets listened to.",
          avoid="A secret boss who solves everything; humiliation as reward."),
    Genre(id="wuxia", name="古装江湖", description="信物、旧案、一诺千金", styles=["ink3d", "cel3d", "comic", "ink", "toy3d"], music="chinese",
          example="雨夜客栈，少年打听十年前的旧案，老掌柜擦着酒杯说：你爹没死，他只是不想见你",
          drive="An oath, a token and people who each know a different part; manners hide threats.",
          deliver="A hidden identity or alliance comes into the open through a decision.",
          avoid="Fights the animation cannot show; titles instead of character."),
    Genre(id="xuanhuan", name="玄幻神话", description="山海神兽、上古传说，一个凡人站到神面前", styles=["film3d", "cel3d", "ink3d", "comic"], music="epic",
          example="钟山下一百天没有天亮，提灯的女孩独自上山，要叫醒那条睁眼就是白昼的龙",
          drive="One old power with one clear law, taken from the ancient text; a small human with a simple need stands before it. Scale against smallness.",
          deliver="The human wins by an act, not by force, and the world visibly changes.",
          avoid="Levels, ranks and treasures; battles of light beams; long names and lore; gods who explain themselves."),
    Genre(id="scifi", name="科幻寓言", description="一项新技术，照出人心", styles=["cel3d", "film3d", "anime", "comic"], music="mysterious",
          example="公司发给每人一副能听见谎话的耳机，第一个摘下它的是老板",
          drive="One invention with one rule and one price; people want it for understandable reasons.",
          deliver="The rule bites someone we like, and we would have done the same.",
          avoid="Technical explanations; world-ending stakes in a one-minute episode."),
    Genre(id="fable", name="童话寓言", description="小动物与小人物的温暖道理", styles=["felt3d", "clay3d", "toy3d", "papercut"], music="playful",
          example="影子商店里，小狐狸想用自己的影子换一件最暖和的大衣",
          drive="A simple wish and three attempts; the world has clear, playful rules.",
          deliver="A gentle turn that shows the point through an action, not a moral.",
          avoid="Preaching; frightening images; sarcasm."),
    Genre(id="history", name="历史传奇", description="大时代里，一个人的一次选择", styles=["ink3d", "comic", "cel3d", "ink", "film3d"], music="epic",
          example="敦煌藏经洞前，年轻的抄经人必须在天亮前决定带走哪一卷",
          drive="A real period with accurate daily detail; a choice between two things worth keeping.",
          deliver="The choice is made and costs something.",
          avoid="Invented deeds of real people; modern slang; distorting historical facts."),
]
GENRE_BY_ID = {g.id: g for g in GENRES}
