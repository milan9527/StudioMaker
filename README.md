# StudioMaker — 用 Amazon Bedrock 生成视频

输入要求 → **所选模型** 组织故事线、分镜、视觉风格与配音方案 → **Qwen3-TTS**（普通话）或 **Amazon Polly**（其他语言）配音 →
为每个镜头**编写 HTML/CSS/SVG/Canvas 动画代码** → 无头 Chromium 逐帧渲染 →
模型看关键帧**审片并修改** → ffmpeg 烧录字幕、拼接成片。

画面全部由模型生成的代码绘制（程序化视频，思路同 Remotion / Manim），不使用视频生成模型。
动态图形、知识讲解、数据可视化等用 HTML 动画；照片级写实画面用 Blender 三维场景（见「真实 3D」）。不适合人物、动物、烟火和飞溅液体。

## 选择模型

在网页创作输入框下方的「模型」菜单选择模型。「一句话成片」和模板分镜都支持选择。任务会保存模型，重试时沿用原选择；旧版本保存的模型 ID（Opus 5.5、GPT-6.3）自动对应到当前模型。Claude 拒答时自动改用 Opus 5 重试一次。Opus 5.6 要求账号允许 30 天数据保留。旧任务和未指定模型的请求默认使用 Claude Opus 5.6。

| 模型 | Bedrock 模型 ID | Bedrock Runtime 接口 |
|---|---|---|
| Claude Opus 5.6 | `anthropic.claude-opus-5-6` | Messages |
| GPT-6.2 Astra | `openai.gpt-6.2-astra` | Responses |

`GET /api/catalog` 的 `models` 返回可选模型列表。自动成片 `POST /api/jobs/automatic` 传 `output.model`（以及 `output.look`：`auto` 由模型判断、`animation` 图形动画、`realistic` 真实 3D），手动生成分镜 `POST /api/storyboard` 传 `model`，提交分镜制作 `POST /api/jobs` 传 `settings.model`，值均为表中的模型 ID。

默认区域为 `us-east-1`，`ASTRA_REGION` 默认沿用 `CLAUDE_REGION`。服务调用时使用带 `us.` 前缀的美国跨区域推理配置，账号需获准访问所选模型。Astra 未开通时会提示权限错误，可改选 Claude 重新提交。

## 架构（前后端分离）

```
                        ┌──────────────── CloudFront (HTTPS, 单域名) ────────────────┐
浏览器 ───────────────► │ /*        → S3 前端桶   (OAC，私有)                          │
                        │ /media/*  → S3 媒体桶   (OAC，私有)  成片 mp4 / 缩略图       │
                        │ /api/*    → VPC Origin → 内部 ALB → ECS Fargate「API」       │
                        └───────────────────────────────────────────────────────────┘
API (FastAPI) ── 手动模式生成可编辑分镜
     │  写任务 → DynamoDB          发消息 → SQS
     ▼
ECS Fargate「Worker」(按队列深度 0..3 自动伸缩，渲染中开启 Task Scale-in Protection)
  自动模式：根据原始要求生成故事线、分镜、风格和声音方案，保存后直接进入制作
  每个镜头并行：
     1. 配音 → 由旁白时长决定镜头时长
     2. 模型编写可逐帧定位的 HTML 动画（window.renderFrame(t) / CSS 动画）
     3. Playwright Chromium 逐帧截图 → ffmpeg 编码（断网沙箱）
        渲染报错 / 空白 / 静止 → 把错误发回模型修复（最多 2 次）
     4. 抽 4 张关键帧给模型审片 → 不满意则改代码重渲染（1 轮）
     5. ffmpeg 混音、烧录字幕、淡入淡出
  → 拼接成片上传 S3 媒体桶，状态写回 DynamoDB
```

- ECS API 和 Worker 都通过 IAM 调用 Bedrock AgentCore Runtime。AgentCore 将请求转发到所选 Bedrock 模型，返回分镜、动画代码或审片结果。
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
- **41 个完整模板**，覆盖营销推广、知识科普、数据报告、社交短视频、企业宣传、节日祝福、
  本地生活、生活出行、教育培训、公益倡导和文化阅读，支持关键词搜索与分类筛选。
  选中即载入完整项目：示例创意、受众、示例品牌、全部选项，以及写好的分镜（标题、设计规范、每个镜头的画面与旁白），
  用户替换文字和品牌后即可渲染；也可以改创意后让模型按模板结构重写分镜。示例中的品牌与数据均为虚构。
  新增旅行攻略、餐饮门店、房产空间介绍、课程招生、产品选型对比、客户案例、新员工入职、项目路演、
  技术原理动画、信息安全培训、环保公益、家常食谱、久坐活动提醒、读书分享、儿童睡前故事、婚礼邀请。
- **真实影像（真实 3D 风格）**：8 个模板（质感产品大片、咖啡与晨光、家居空间实景、东方茶席、甜品美食特写、山野自然、月球漫步、大航海时代），
  用 Blender 建模和光线追踪做出接近实拍的画面。也可以在一句话成片的「画面」菜单选择「真实 3D」（选「自动」时根据描述里的「真实感」「实拍质感」等判断），或在模板编辑里选择「真实 3D」风格。
- **13 种视觉风格**：真实 3D、扁平插画、等距 2.5D、剪纸层叠、水墨国风、赛博霓虹、瑞士极简、数据新闻、孟菲斯波普、线条手绘、复古像素、科技蓝图、玻璃拟态；或交给模型决定。
- **画面**：画幅 16:9 / 9:16 / 1:1、镜头数、目标时长、节奏、目标受众、语气。
- **声音**：旁白开关（关闭后由画面文字叙述）、11 种语言、21 个 Polly 神经语音、语速 70–140%、字幕开关与字号。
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

返回 HTTP 202 和任务对象，之后通过 `GET /api/jobs/{id}` 查询。
状态依次为 `queued → planning → rendering → composing → done`；失败进入 `failed`，
通过 `POST /api/jobs/{id}/retry` 重试。规划前 `storyboard.shots` 为空，规划后保存完整方案。

## 目录

| 路径 | 说明 |
|---|---|
| `frontend/index.html` `app.css` `app.js` | 静态前端（无构建步骤）：创作 / 模板 / 作品三个视图 |
| `backend/studiomaker/catalog.py` | 模板、视觉风格、配音员目录 |
| `backend/app.py` | API 服务 |
| `backend/worker.py` | SQS 消费者（渲染任务） |
| `backend/studiomaker/models.py`、`astra.py` | 模型目录与路由、GPT-6.2 Astra 客户端 |
| `backend/studiomaker/claude.py` | Bedrock Runtime 客户端（自适应思考、流式） |
| `backend/studiomaker/storyboard.py` | 分镜 + 设计规范（Pydantic 结构化输出） |
| `backend/studiomaker/director.py` | 自由输入的自动内容编排、风格与配音方案 |
| `backend/studiomaker/animator.py` | 镜头动画代码编写 / 报错修复 / 关键帧审片 |
| `backend/studiomaker/renderer.py` | Playwright 逐帧渲染 HTML → MP4 |
| `backend/studiomaker/tts.py` | Polly 配音 |
| `backend/studiomaker/compose.py` | ffmpeg 剪辑与字幕 |
| `backend/studiomaker/pipeline.py` / `store.py` | 任务编排 / DynamoDB 状态 |
| `backend/agent.py`、`backend/studiomaker/remote.py` | AgentCore 模型服务与 ECS 客户端 |
| `scripts/deploy_aws.py` | 直接调用 AWS API 部署网页与后端 |

## 真实 3D

选用「真实 3D」风格时，分镜、配音和剪辑仍由普通 Worker 完成，渲染交给 AgentCore Runtime 的 GPU 实例（Instances 计算类型）。先做一份全片共用的布景（`work/<任务>/set.py`）：模型把反复出现的场景、道具、材质和默认灯光写成函数，渲染预览并自审一次，之后各镜头都调用它，保证前后一致；失败重试时沿用同一份。然后每个镜头：

1. 模型调用共用布景，并根据 `backend/studiomaker/blender/kit.py` 提供的工具编写 Blender 场景脚本。
2. GPU 渲染 3 张静帧，模型审片并修改（标准 1 轮、精细 2 轮、极致 3 轮），确认后才渲染整段。
3. Cycles（OptiX）按输出分辨率和帧率逐帧光线追踪，Open Image Denoise 降噪，AgX 胶片色调。每像素采样数：标准 32、精细 64、极致 128。

L40S 实测 1080p、64 采样每帧约 0.8–2.4 秒，一条 30 秒的视频连同建模和审片约 15–45 分钟。

- **GPU 会话**（`realistic.Renderer`）：布景预览和每个镜头各用一个会话、一台实例，各镜头并行，首次试渲染时启动（约 1.5–4 分钟），镜头完成或失败后立即删除会话并终止实例。Worker 异常退出时，闲置 15 分钟自动停机，最长 8 小时。
- **缺货切换**：按 g6e → g7 → g5 → g6 的顺序尝试四个容量池，覆盖 5 个可用区，45 分钟内都没有容量才报错。
- **镜像**：`backend/Dockerfile.render`（x86_64），全程只复制文件，可在 ARM 主机上直接构建。检测不到显卡时任务直接失败，不会退回 CPU。
- **素材**：101 个扫描模型、33 种扫描材质和 16 张实拍 HDRI，来自 [Poly Haven](https://polyhaven.com)（CC0）。清单和校验值在 `blender/assets.json`，
  构建镜像时下载。增删素材：修改 `backend/scripts/fetch_3d_assets.py` 中的名单，再运行 `python backend/scripts/fetch_3d_assets.py lock`。
- **安全**：模型写的是 Python，因此运行前用语法树白名单检查（`render3d.check_script`），运行时用 seccomp 禁止联网和访问其他进程，并且不传入 AWS 环境变量。
- **开关**：未设置 `RENDER_POOLS` 时隐藏该风格和模板。`scripts/deploy_aws.py` 尚未包含 GPU 渲染，用它部署的站点不显示。
- **排查**：渲染日志在 `/aws/bedrock-agentcore/runtimes/studiomaker_render_*`；向运行时发送 `{"op": "diagnose"}` 可查看容器内的显卡状态。

## 配音

- **普通话**：Qwen3-TTS（Apache-2.0，`backend/tts_agent.py`、`Dockerfile.tts`），在 AgentCore GPU 实例上一次性生成全片旁白。有 20 种风格、40 个定制音色：每个音色是一段用 Qwen3-TTS VoiceDesign 按文字描述生成的录音（`backend/studiomaker/voices/<音色>.flac`），模型照着它念，所以声音始终是同一个人。名称、分组、描述和录音文字在 `voices.json`。
- **自动选音**：没有指定音色时，由模型按内容从音色描述中挑选，模板则使用 `catalog.TEMPLATE_VOICES` 里配好的音色。
- **备用**：按 g6 → g5 → g7 → g6e 的顺序找空闲机型，10 分钟内没有 GPU 或生成失败时整片改用 Polly。
- **其他语言**：Amazon Polly，有 generative 音色的用新引擎，否则用 neural。
- **选择与试听**：网页和 Android 的「选择配音」列出全部音色，可逐个试听；「一句话成片」传 `output.voice`，指定后视频语言随音色而定。
- 试听文件是 `frontend/voice-<音色>.mp3`。新增或更换音色后，在 `backend/` 下运行 `python -m scripts.voice_samples [音色 ...]` 重新录制（需设置 `TTS_POOLS` 和 `MEDIA_BUCKET`）。
- 未设置 `TTS_POOLS` 时不显示 Qwen 音色，全部使用 Polly。

## Android 客户端

以下步骤适用于已配置 Android 构建和登录的环境。网页部署脚本未配置 Android 应用客户端与 CodeBuild，默认隐藏 APK 下载入口。

`android/` 是原生 Kotlin + Jetpack Compose（Material 3）客户端，与网页端共用同一套 API 和 Cognito 用户池：

- 登录：AppAuth（OAuth2 授权码 + PKCE，Custom Tab 打开 Cognito 托管登录页），令牌用 Android Keystore 加密保存并自动刷新。
- 创作：一句话自动成片，或使用模板与分镜编辑；可查看故事线、配音方案、时间线与制作进度。
- 模板：关键词搜索、分类筛选、模板图标，选中即载入完整分镜。
- 作品：缩略图列表、下拉刷新、Media3 播放、下载到「影片/StudioMaker」、分享、删除。
- 最低 Android 10（API 29），目标 API 35。

构建：Android 构建工具没有 Linux arm64 版本，因此由 CodeBuild（x86）构建并用发布密钥签名
（密钥在 SSM Parameter Store `/studiomaker/android/*`，务必保留，否则无法发布升级版本）：

```bash
android/build.sh     # 打包源码 → CodeBuild → 签名 APK → 发布到 /media/app/StudioMaker.apk
```

下载地址：`https://<CloudFront 域名>/media/app/StudioMaker.apk`，版本信息在 `/media/app/latest.json`。
网页登录页有扫码下载卡片，登录后顶栏「Android 客户端」会弹出二维码。二维码是静态文件 `frontend/android-qr.svg`，
CloudFront 域名变化时运行 `.venv/bin/python scripts/make_android_qr.py https://<新域名>` 重新生成（需 `pip install segno`）。

## 部署到 us-east-1

`scripts/deploy_aws.py` 使用 boto3 直接创建或更新资源，无需 CloudFormation。保留的旧版 `infra/` 不参与此流程。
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
| `MAX_PARALLEL_SHOTS` | `2` | 部署时同时编写/渲染的镜头数（本地默认 4） |
| `MAX_FIX_ATTEMPTS` | `2` | 渲染报错后让模型修复的次数 |

## 成本与耗时

- 按用量计费的项目包括 Bedrock 推理、AgentCore 运行时、Polly、渲染任务、存储及流量。每个镜头通常需要 1 次编写和 1 次审片，修复会增加调用。
- 内部 ALB、常驻 API Fargate 任务及公网 IPv4 持续计费。任务通过公网 IPv4 出站，安全组限制入站。Worker 空闲时缩到 0，再次提交任务会有冷启动时间。
- 脚本未提供一键销毁功能。停用时需单独清理云资源，注意保留需要的 S3 成片和 DynamoDB 任务记录。
