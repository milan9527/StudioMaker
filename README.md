# StudioMaker — 用 Amazon Bedrock 生成视频

输入要求 → **所选模型** 组织故事线、分镜、视觉风格与配音方案 → **Qwen3-TTS**（普通话）或 **Amazon Polly**（其他语言）配音 →
为每个镜头**编写动画代码**（HTML 动画，或 Blender 三维场景）→ 无头 Chromium 或 GPU 光线追踪逐帧渲染 →
模型看画面**审片并修改** → ffmpeg 烧录字幕、拼接成片 → 加上程序生成的**配乐、环境声和音效**。

功能变化见 [更新记录](CHANGELOG.md)。

画面全部由模型生成的代码绘制（程序化视频，思路同 Remotion / Manim），不使用视频生成模型。
动态图形、知识讲解、数据可视化等用 HTML 动画；照片级写实画面用 Blender 三维场景（见「真实 3D」），不适合人物、动物、烟火和飞溅液体；有人物和对白的故事用「短剧」，角色是动画形象。

## 选择模型

在网页创作输入框下方的「模型」菜单选择模型。「一句话成片」和模板分镜都支持选择。任务会保存模型，重试时沿用原选择；旧版本保存的模型 ID（Opus 5.5、GPT-6.3）自动对应到当前模型。Claude 拒答时自动改用 Opus 5 重试一次。Opus 5.6 要求账号允许 30 天数据保留。旧任务和未指定模型的请求默认使用 Claude Opus 5.6。

| 模型 | Bedrock 模型 ID | Bedrock Runtime 接口 |
|---|---|---|
| Claude Opus 5.6 | `anthropic.claude-opus-5-6` | Messages |
| GPT-6.2 Astra | `openai.gpt-6.2-astra` | Responses |

`GET /api/catalog` 的 `models` 返回可选模型列表。自动成片 `POST /api/jobs/automatic` 传 `output.model`（以及 `output.look`：`auto` 由模型判断、`animation` 图形动画、`realistic` 真实 3D），手动生成分镜 `POST /api/storyboard` 传 `model`，提交分镜制作 `POST /api/jobs` 传 `settings.model`，值均为表中的模型 ID。

默认区域为 `us-east-1`，`ASTRA_REGION` 默认沿用 `CLAUDE_REGION`。服务调用时使用带 `us.` 前缀的美国跨区域推理配置，账号需获准访问所选模型。Astra 未开通时会提示权限错误，可改选 Claude 重新提交。

## 架构

![StudioMaker 架构图](docs/architecture.png)

可编辑的矢量图：[docs/architecture.svg](docs/architecture.svg)。

图中是 `infra/`（CDK）部署的结构。用 `scripts/deploy_aws.py` 部署时没有 GPU 部分，模型调用经过 AgentCore 转发，区别见「部署」。

一条视频的制作流程：

```mermaid
flowchart LR
  idea["输入要求"] --> plan["模型规划<br/>故事线、分镜、风格、音色"]
  plan --> voice["全片配音<br/>决定镜头时长"]
  plan --> look{"画面"}
  look -->|动画| html["每个镜头<br/>编写 HTML 动画"]
  html --> chrome["CPU：Chromium 逐帧渲染"]
  chrome --> check["关键帧审片<br/>不满意则修改重渲染"]
  look -->|真实 3D| set["全片共用布景<br/>预览并自审"]
  set --> scene["每个镜头<br/>编写 Blender 场景"]
  scene --> still["GPU：静帧试渲染<br/>审片修改"]
  still --> trace["GPU：逐帧光线追踪"]
  voice --> html
  voice --> scene
  check --> edit["混音、字幕、拼接成片"]
  trace --> edit
```

- 所有服务用 IAM 角色访问 Bedrock、AgentCore 和存储，不保存密钥。
- 渲染报错、空白或静止的画面会发回模型修复，最多 2 次；各镜头并行制作。
- ALB 是 **internal**，只允许 CloudFront origin-facing 前缀列表访问，不暴露公网。
- 前端与 API 同域，无 CORS。
- **用户登录**：Amazon Cognito 托管登录页 + OAuth2 授权码 + PKCE；API 校验 Cognito access token
  （签名、issuer、client_id、过期）。任务按用户隔离（DynamoDB `by_owner` 索引），每人最多同时渲染 3 个视频。
- 持有 CloudFront 成片或缩略图完整链接的人无需登录即可查看。S3 桶禁止公开访问，CloudFront 对媒体桶只有 `media/*` 的读取权限。
- 每个镜头的 HTML 和片段存 S3 `work/`（7 天过期），失败重试只重做失败镜头。
- ECS Worker 根据 SQS 中待领取的消息数扩容。只有待领取和处理中的消息数连续 5 分钟都为 0，才会缩容至 0，避免中断渲染或审片。

## 功能

- **一句话成片**：无需选择模板，直接描述要求或粘贴素材，系统自动整理叙事结构，编写分镜和旁白，
  选择视觉风格、画幅、语言、配音员、语速与字幕，再完成视频制作。可以在要求里指定这些内容，包括“无旁白”。
  网页和 Android 均可使用；输出面板可选择分辨率、帧率和制作精度。
  提交后立即进入后台队列，关闭页面仍继续制作，在作品库查看进度；失败可重试，已保存的方案和完成镜头会保留。
- **短剧**：多角色对白，没有旁白。角色有自己的外形、声音和情绪，说话时口型与录音同步（见「短剧」）。
- **47 个完整模板**，覆盖营销推广、知识科普、数据报告、社交短视频、企业宣传、节日祝福、
  本地生活、生活出行、教育培训、公益倡导、文化阅读、真实影像和短剧，支持关键词搜索与分类筛选。
  选中即载入完整项目：示例创意、受众、示例品牌、全部选项，以及写好的分镜（标题、设计规范、每个镜头的画面与旁白），
  用户替换文字和品牌后即可渲染；也可以改创意后让模型按模板结构重写分镜。示例中的品牌与数据均为虚构。
  新增旅行攻略、餐饮门店、房产空间介绍、课程招生、产品选型对比、客户案例、新员工入职、项目路演、
  技术原理动画、信息安全培训、环保公益、家常食谱、久坐活动提醒、读书分享、儿童睡前故事、婚礼邀请。
- **真实影像（真实 3D 风格）**：8 个模板（质感产品大片、咖啡与晨光、家居空间实景、东方茶席、甜品美食特写、山野自然、月球漫步、大航海时代），
  用 Blender 建模和光线追踪做出接近实拍的画面。也可以在一句话成片的「画面」菜单选择「真实 3D」（选「自动」时根据描述里的「真实感」「实拍质感」等判断），或在模板编辑里选择「真实 3D」风格。
- **14 种视觉风格**：真实 3D、漫画剧场、扁平插画、等距 2.5D、剪纸层叠、水墨国风、赛博霓虹、瑞士极简、数据新闻、孟菲斯波普、线条手绘、复古像素、科技蓝图、玻璃拟态；或交给模型决定。
- **画面**：画幅 16:9 / 9:16 / 1:1、镜头数、目标时长、节奏、目标受众、语气。
- **声音**：旁白开关（关闭后由画面文字叙述）、10 种语言、73 个可试听的音色（40 个普通话旁白音色、12 个普通话角色音色和 21 个 Polly 音色）、语速 70–140%、字幕开关与字号。
- **配乐与音效**：所有类型的视频都有，12 种配乐情绪、14 种环境声、37 种音效，可关闭或指定配乐（见「配乐、环境声与音效」）。
- **品牌**：名称、口号、行动号召、最多 5 个品牌色，结尾自动加品牌落版。
- **输出**：720p / 1080p、24 / 30 fps、制作精度（标准：effort medium 不审片；精细：high + 审片 1 轮；极致：xhigh + 审片 2 轮）。
- **编辑与作品库**：可编辑分镜和设计规范、时间线显示每个镜头时长和渲染进度、作品播放 / 下载 / 删除、失败镜头重试。
- 模板与风格定义在 `backend/studiomaker/catalog.py`，扩展场景元数据在 `backend/studiomaker/additional_templates.json`，
  模板分镜在 `backend/studiomaker/template_storyboards/<id>.json`，
  图标在 `frontend/icons.js`。新增或修改模板后运行 `python -m scripts.generate_template_storyboards <id>`（在 backend/ 下）
  重新生成分镜，审核后重新部署。

## 一句话成片示例

> 给小学生做一支 45 秒的光合作用科普动画。先用一个问题开场，再解释阳光、水和二氧化碳的作用。
> 使用活泼的扁平插画，竖屏，普通话配音，带字幕。

创作页默认进入空白的「一句话成片」，输入要求后点击「自动生成视频」。用户可以看到生成的故事线、风格、配音选择和逐镜头进度。
需要模板时，点击「选择模板」并选中一个场景，才会载入示例和分镜；编辑后再渲染，也可点击「返回一句话成片」继续自动制作。
刷新页面、返回或再次点击「创作」都会进入空白状态，不自动恢复任何旧草稿。
已提交的任务继续在后台制作，可在「作品」中主动打开查看；模板草稿可在模板页点击「继续上次模板编辑」恢复。
输出规格默认收起，点击输入框下方的「1080p · 精细」可调整分辨率、帧率和制作精度。
有旁白时，视频实际时长由语音长度决定；目标时长为近似值。

自动任务 API：`POST /api/jobs/automatic`，请求示例：

```json
{
  "idea": "给孩子讲一个 30 秒的小兔睡前故事，剪纸风格，温柔的普通话配音",
  "output": {"resolution": "1080p", "fps": 30, "quality": "fine"}
}
```

`output` 还可以传：`kind`（`auto`、`narrated` 旁白视频、`drama` 短剧）、`look`（`auto`、`animation`、`realistic`）、`voice`（旁白音色）、
`music`（`auto`、`off` 或配乐编号）、`sounds`（是否加音效和环境声）。可选值见 `GET /api/catalog`。

返回 HTTP 202 和任务对象，之后通过 `GET /api/jobs/{id}` 查询。
状态依次为 `queued → planning → rendering → composing → done`；失败进入 `failed`，
通过 `POST /api/jobs/{id}/retry` 重试。规划前 `storyboard.shots` 为空，规划后保存完整方案。

## 短剧工作台

「短剧」页面用来做单集或连续短剧：策划 → 造型 → 剧本 → 配音 → 镜头抽卡 → 审片 → 成片。画面全部由程序生成，不使用视频生成模型。有 10 种剧情风格，画风有漫画、二次元、水墨、剪纸、扁平和六种 3D（潮玩、三渲二、动画电影、水墨、黏土定格、羊毛毡）。业内调研、设计取舍和实现说明见[短剧模块设计](docs/short-drama-module.md)，故事写法见[短剧创作单](docs/short-drama-guide.md)。

需要快速做一条时，仍可以在一句话成片里选择「短剧」，流程如下。

## 短剧

在一句话成片的「类型」里选择「短剧」，或使用「短剧」分类的 6 个模板（久别重逢、职场反转、午夜悬疑、家的味道、合租喜剧、古风江湖）。选「自动」时，要求里写明短剧、情景剧或人物对白才会做成短剧。

可以照着填的格式和完整例子见[短剧创作单](docs/short-drama-guide.md)。

1. **剧本**（`drama.py`）：模型写角色（外形、性别、音色）和分镜，每句台词标明谁说、什么情绪、说之前停顿多久。默认竖屏，6–10 个镜头、45–90 秒，没有旁白。
2. **角色造型**（`cast.py`）：每个角色画成一份 SVG 代码，并行设计，在造型表上检查站姿、动作和七种情绪后定稿，存为 `work/<任务>/cast.js`。所有镜头共用，保证同一个人前后一致。
3. **配音**（`narration.py`）：全片台词在 GPU 上一次生成。12 个角色音色各有七种情绪的录音（平静、开心、愤怒、悲伤、害怕、震惊、温柔），念台词时模仿对应的那一段。没有 GPU 时任务失败并可重试，不会用 Polly 代替，因为它只有一个普通话音色。
4. **口型**（`lipsync.py`）：从录音的响度和频谱算出每 1/30 秒的张嘴程度和嘴形宽窄，不依赖语言和文字。
5. **表演**（`stage.js`）：每个镜头的页面里已经有这些角色，模型只负责布景、站位、镜头和动作。口型、眨眼、呼吸、说话时的小动作和台词情绪由程序自动完成。
6. **字幕**：每个角色一种颜色，镜头之间直接切换。

网页和 Android 都可以修改角色的名字、外形和声音，以及每句台词的角色、情绪和内容，再重新渲染。短剧只用动画风格，不能用真实 3D。

## 模型库与导演

![模型库和建模工作台](docs/model-library.jpg)

- **模型库**：收人物、建筑、场景、道具、动植物和雕塑，任何项目都能用。每个模型带网页 3D 预览、渲染图、依据和授权说明，默认只有自己能用。
- **建模工作台**：写要求、传参考图，边聊边做。能转动模型、换光线、点选部位只改那一处，也能从当前角度渲染高清图。第一版约 10 分钟，每次修改几分钟。
- **自由创作**：像用 Claude Code 一样和智能体对话来做视频、短剧和任何画面。没有固定阶段，渲染时也能继续说话，过程和文件实时可见；可以选流程或团队（子代理），也可以存下自己的流程、技能、模版，连接外部工具（MCP）。页面 `/create.html`。
- **导演**（导航已由自由创作代替，页面 `/director.html` 仍可用）：自主工作的智能体，查资料、写脚本、建模、拍摄、配音、剪辑，中途让用户确认。新建项目时可以设定搜集资料的深度和范围、选用模型库里的模型。查到的资料先列成卡片，由用户勾选。
- **镜头板**：渲染正片前先出低清小样，按镜头排列。点任一镜头改时长、光线、机位、台词或顺序，机位可以在 3D 场景里选，只重做改过的镜头。

实现说明见 [director/README.md](director/README.md)。导演和工作台是单独的栈，用 `infra/deploy-director.sh` 部署。

## 配乐、环境声与音效

全部由程序计算生成，不使用采样或素材库，没有版权问题，也不需要 GPU。所有类型的视频共用：

- **音效**（`synth.py`）：转场、点击、敲门、玻璃碎裂等 37 种。由制作镜头的模型在代码注释里写明时间，例如 `sound: knock 1.20`，动画和 Blender 镜头写法相同，所以能对准画面动作。
- **环境声**（`synth.py`）：雨、海浪、虫鸣、街道、列车等 14 种，由分镜指定，相邻镜头相同时连续播放。
- **配乐**（`music.py`）：12 种情绪。按情绪确定调式、速度、和声与乐器，再由任务编号决定旋律，长度与视频一致，有开头和收尾。情节转折时可以换一种。
- **混音**（`soundtrack.py`）：成片拼好后统一加入。有人说话时，配乐和环境声自动压低；没有对白时恢复。

试听文件 `frontend/music-<编号>.mp3` 用 `python -m scripts.music_samples` 生成（在 `backend/` 下运行）。

## 真实 3D

选用「真实 3D」风格时，分镜、配音和剪辑仍由普通 Worker 完成，渲染交给 AgentCore Runtime 的 GPU 实例（Instances 计算类型）。先做一份全片共用的布景（`work/<任务>/set.py`）：模型把反复出现的场景、道具、材质和默认灯光写成函数，渲染预览并自审一次，之后各镜头都调用它，保证前后一致；失败重试时沿用同一份。然后每个镜头：

1. 模型调用共用布景，并根据 `backend/studiomaker/blender/kit.py` 提供的工具编写 Blender 场景脚本。
2. GPU 渲染 3 张静帧，模型审片并修改（标准 1 轮、精细 2 轮、极致 3 轮），确认后才渲染整段。
3. Cycles（OptiX）按输出分辨率和帧率逐帧光线追踪，Open Image Denoise 降噪，AgX 胶片色调。每像素采样数：标准 32、精细 64、极致 128。

一条 30–50 秒的视频通常需要 30–60 分钟，包括编写布景和场景脚本、审片，以及等待 GPU 启动。

### CPU 与 GPU 渲染对比

两者使用同一个渲染引擎（Blender Cycles），设置相同时肉眼看不出画质差别，差别在速度和成本。最初的版本用 16 核 ARM Fargate 渲染，后来全部改为 GPU。

2026 年 12 月 25 日在独立的 EC2 环境中实测，用线上的渲染镜像和 4 个成片镜头，1080p、64 采样（「精细」档），单位为秒/帧：

| 镜头 | CPU（c7i.4xlarge，16 vCPU） | G4（g4dn.2xlarge，T4） | G6（g6.2xlarge，L4） | G6e（g6e.2xlarge，L40S） |
|---|---|---|---|---|
| 海上帆船 | 21.0 | 3.1 | 1.1 | 0.6 |
| 苔藓微距 | 76.4 | 10.7 | 4.2 | 1.7 |
| 可颂 | 105.1 | 16.8 | 6.4 | 2.4 |
| 草莓 | 64.2 | 8.1 | 3.1 | 1.5 |
| **平均** | **66.7** | **9.7** | **3.7** | **1.5** |

按平均耗时推算，渲染一条 40 秒、30 fps 的视频（1200 帧）：

| | 单价（美元/小时） | 总渲染时长 | 4 个镜头并行时 | 渲染费用（美元） |
|---|---|---|---|---|
| CPU | 0.71 | 22 小时 | 5.6 小时 | 约 15.9 |
| G4 | 0.75 | 3.2 小时 | 48 分钟 | 约 2.4 |
| G6 | 0.98 | 1.2 小时 | 19 分钟 | 约 1.2 |
| G6e | 2.24 | 31 分钟 | 8 分钟 | 约 1.1 |

单价为 2026 年 12 月 us-east-1 按需价格。费用只算正式渲染，不含实例启动、试渲染、审片、AgentCore 管理费和模型调用。CPU 测的是 Intel，与 Worker 使用的 ARM 速度会有差异。

![同一帧在 CPU、G4、G6、G6e 上的渲染结果](docs/render-comparison.jpg)

- **画质**：抽查的画面中，四种设备与 G6 的结构相似度（SSIM）都在 0.998 以上，1 为完全相同。
- **机型选择**：线上优先用 G6e，速度最快，每条视频的费用与 G6 相近。G4 比 G6 慢约 2.6 倍，渲染费用约为两倍，因此没有采用；AgentCore 是否支持 G4 也未验证。
- **显存**：1080p 下 T4 最多占用约 2.6 GB。
- **CPU 降低画质提速**：改为 720p、24 采样再放大，约 7–19 秒/帧，但细节明显变糊。

最初的 CPU 方案与现在的 GPU 方案：

| | 最初的 CPU 方案（16 核 ARM） | 现在的 GPU 方案 |
|---|---|---|
| 分辨率 | 720p 渲染，放大到 1080p | 原生 1080p |
| 帧率 | 每秒渲染 12 帧，其余用运动插帧补足 | 按输出帧率逐帧渲染 |
| 约 40 秒的客厅视频 | 28 分钟后最快的镜头只完成 20%，测试中止 | 30 分钟完成，含建模和审片 |

HTML 动画仍用 CPU 渲染：画面简单，用 GPU 没有明显好处，也不必等待 GPU 启动或受缺货影响。

### 实现说明

- **GPU 会话**（`realistic.Renderer`）：布景预览和每个镜头各用一个会话、一台实例，各镜头并行，首次试渲染时启动（约 1.5–4 分钟），镜头完成或失败后立即删除会话并终止实例。Worker 异常退出时，闲置 15 分钟自动停机，最长 8 小时。
- **缺货切换**：按 g6e → g7 → g5 → g6 的顺序尝试四个容量池，覆盖 5 个可用区，45 分钟内都没有容量才报错。
- **镜像**：`backend/Dockerfile.render`（x86_64），全程只复制文件，可在 ARM 主机上直接构建。检测不到显卡时任务直接失败，不会退回 CPU。
- **素材**：101 个扫描模型、33 种扫描材质和 16 张实拍 HDRI，来自 [Poly Haven](https://polyhaven.com)（CC0）。清单和校验值在 `blender/assets.json`，
  构建镜像时下载。增删素材：修改 `backend/scripts/fetch_3d_assets.py` 中的名单，再运行 `python backend/scripts/fetch_3d_assets.py lock`。
- **安全**：模型写的是 Python，因此运行前用语法树白名单检查（`render3d.check_script`），运行时用 seccomp 禁止联网和访问其他进程，并且不传入 AWS 环境变量。
- **开关**：未设置 `RENDER_POOLS` 时隐藏该风格和模板。用 `scripts/deploy_aws.py` 部署的站点没有配置，因此不显示。
- **排查**：渲染日志在 `/aws/bedrock-agentcore/runtimes/studiomaker_render_*`；向运行时发送 `{"op": "diagnose"}` 可查看容器内的显卡状态。

## 配音

- **普通话**：Qwen3-TTS（Apache-2.0，`backend/tts_agent.py`、`Dockerfile.tts`），在 AgentCore GPU 实例上一次性生成全片旁白。有 20 种风格、40 个定制音色：每个音色是一段用 Qwen3-TTS VoiceDesign 按文字描述生成的录音（`backend/studiomaker/voices/<音色>.flac`），模型照着它念，所以声音始终是同一个人。名称、分组、描述和录音文字在 `voices.json`。
- **自动选音**：没有指定音色时，由模型按内容从音色描述中挑选，模板则使用 `catalog.TEMPLATE_VOICES` 里配好的音色。
- **备用**：按 g6 → g5 → g7 → g6e 的顺序找空闲机型，10 分钟内没有 GPU 或生成失败时整片改用 Polly。
- **其他语言**：Amazon Polly，有 generative 音色的用新引擎，否则用 neural。
- **角色音色**：短剧使用的 12 个音色在 `voices.json` 里带有 `role` 和 `takes`，平静的录音是 `<音色>.flac`，其他情绪是 `<音色>.<情绪>.flac`。
- **选择与试听**：网页和 Android 的「选择配音」列出全部音色，可逐个试听；「一句话成片」传 `output.voice`，指定后视频语言随音色而定。
- 试听文件是 `frontend/voice-<音色>.mp3`。新增或更换音色后，在 `backend/` 下运行 `python -m scripts.voice_samples [音色 ...]` 重新录制（需设置 `TTS_POOLS` 和 `MEDIA_BUCKET`）。
- 未设置 `TTS_POOLS` 时不显示 Qwen 音色，全部使用 Polly。

## 部署

两种方式都部署到 us-east-1，各自创建独立的资源，选一种即可：

| | CDK（`infra/`） | 脚本（`scripts/deploy_aws.py`） |
|---|---|---|
| 真实 3D、普通话定制音色 | 支持 | 不支持，相关选项自动隐藏，配音用 Polly |
| 调用 Bedrock 模型 | API 和 Worker 直接调用 | 经 AgentCore Runtime 转发 |
| 网络 | 独立 VPC，私有子网 + NAT | 默认 VPC，公网 IPv4 出站 |
| Android 构建 | 支持（CodeBuild） | 不支持 |
| 石窟漫游入口 | 隐藏（素材未发布到该站点） | 显示 |

### CDK

需要 ARM64 主机、Docker 和 Node.js，账号需已开通所用的 Bedrock 模型，并有 g6e、g7、g5、g6 实例的 EC2 配额。

```bash
cd infra && npm install
npx cdk deploy StudioMaker     # 输出 Url 和 UserPoolId
```

「3D 角色」的建模 GPU 是单独的栈 `StudioMaker-Gpu`，用 `infra/deploy-gpu.sh` 部署。它要用主栈的网络和存储桶，主栈又要读取它的地址，所以新账号分三步：先给主栈加 `-c modelling=off` 部署，再部署 GPU 栈，最后正常部署一次主栈。
GPU 栈需要先在 ECR 准备好基础镜像（标签 `studiomaker-gpu-base`，内容见 `backend/gpu_lab/Dockerfile`），并把模型权重放进它的数据盘。不需要这个功能时一直用 `-c modelling=off` 即可。

首次部署要构建并推送三个镜像，其中配音镜像解压后约 12 GB。正在制作的任务受保护，部署会等它们完成后再替换旧 Worker。
拉取基础镜像返回 403 时，通常是本机的 `public.ecr.aws` 登录已过期，执行 `docker logout public.ecr.aws` 后重试。

### 脚本

`scripts/deploy_aws.py` 使用 boto3 直接创建或更新资源，无需 CloudFormation。
在具备 AWS 部署权限的 Linux ARM64 主机上运行，需能执行 `sudo docker`。使用默认 VPC 和 us-east-1a、us-east-1b 的默认子网，需有公网出口。
先确认目标账号和 Bedrock 模型权限。脚本会复用名为 `studiomaker` 的资源并更新角色策略、桶策略、CloudFront 分配及登录配置，建议为此应用使用独立环境。

```bash
aws sts get-caller-identity
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
.venv/bin/python -u scripts/deploy_aws.py
```

部署脚本构建 ECS 与 AgentCore 两个 ARM64 镜像，推送到 ECR，并输出站点地址和 Cognito 用户池 ID。
ECS 的 `AGENT_RUNTIME_ARN` 指向模型服务。AgentCore 容器和本地开发环境保持该变量为空，直接访问 Bedrock。
ECS 发起模型调用时请求 SSE 流。AgentCore 立即响应，生成期间每 10 秒发送一次心跳，并通过 `/ping` 报告 `HealthyBusy`。最后一个 `data` 事件携带完整结果或错误。若只收到心跳就断开，任务会标记失败，可在作品库中重试。
只发布网页时可用以下命令同步静态文件和 Cognito 回调地址。

```bash
PYTHONPATH=scripts .venv/bin/python -c 'from deploy_aws import frontend; frontend("<CloudFront 域名>")'
```

### 创建用户

默认关闭自助注册。管理员可用真实邮箱创建用户，Cognito 将发送临时密码，用户首次登录时修改。

```bash
aws cognito-idp admin-create-user --region us-east-1 --user-pool-id <UserPoolId> \
  --username alice@example.com --user-attributes Name=email,Value=alice@example.com Name=email_verified,Value=true
```

## 本地验证

```bash
.venv/bin/pip install -r backend/requirements.txt httpx
PYTHONPATH=backend .venv/bin/python -m unittest discover -s backend/tests -v
node --input-type=module --check < frontend/app.js
.venv/bin/python scripts/check_frontend.py
```

回归测试使用模拟模型、队列和存储，覆盖模型选择、自动任务、规划/渲染失败恢复、输出选项、配音匹配、
模板完整性、并发数量限制与用户隔离，不创建云端任务。
浏览器测试需要安装 Playwright Chromium（`.venv/bin/playwright install chromium`），
使用模拟 API 检查模板搜索、模式切换、任务恢复与手机布局，截图输出到 `data/verification/`。

## 调优（Worker 环境变量）

| 变量 | 默认 | 说明 |
|---|---|---|
| `CLAUDE_EFFORT` | `high` | 生成分镜的推理强度（渲染强度由前端"制作精度"决定） |
| `MAX_PARALLEL_SHOTS` | `4` | 同时制作的镜头数。CDK 部署为 6，脚本部署为 2 |
| `RENDER_POOLS`、`TTS_POOLS` | 空 | GPU 渲染和配音的运行时与容量池，由 CDK 设置；为空时关闭对应功能 |
| `SERIES_TABLE` | `studiomaker-series` | 短剧工作台的 DynamoDB 表，由 CDK 设置 |
| `MAX_FIX_ATTEMPTS` | `2` | 渲染报错后让模型修复的次数 |

## 成本与耗时

- 按用量计费的项目包括 Bedrock 推理、AgentCore 运行时及其 EC2 GPU 实例、Polly、渲染任务、存储及流量。每个镜头通常需要 1 次编写和 1 次审片，修复会增加调用。
- 普通动画视频约 10–20 分钟，普通话配音会因 GPU 启动增加约 5 分钟；真实 3D 视频约 30–60 分钟。GPU 缺货时更久。
- 3D 短剧更久：实测一集 64 秒、10 个镜头、1080p 标准档，从一句话到成片约 100 分钟，包括自动重拍；线上一集 40 秒、9 个镜头约 46 分钟。
- 真实 3D 每条视频的 GPU 费用约 3–5 美元（4 个镜头、约 40 秒，按实例按需价估算），不含 AgentCore 管理费和模型调用。渲染或配音结束后立即释放实例。
- 持续计费的有内部 ALB 和常驻 API 任务，CDK 部署另有 NAT 网关，脚本部署另有公网 IPv4。Worker 空闲时缩到 0，再次提交任务会有冷启动时间。
- 停用时需清理云资源。CDK 部署可执行 `npx cdk destroy`，媒体桶、任务表和用户池会保留；脚本部署没有一键销毁功能。注意保留需要的成片和任务记录。
