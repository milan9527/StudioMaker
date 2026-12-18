# StudioMaker — 用 Amazon Bedrock 生成视频

输入要求 → **所选模型** 组织故事线、分镜、视觉风格与配音方案 → **Amazon Polly** 配音 →
为每个镜头**编写 HTML/CSS/SVG/Canvas 动画代码** → 无头 Chromium 逐帧渲染 →
模型看关键帧**审片并修改** → ffmpeg 烧录字幕、拼接成片。

画面全部由模型生成的代码绘制（程序化视频，思路同 Remotion / Manim），不使用视频生成模型。
适合动态图形、知识讲解、数据可视化、产品介绍、扁平/剪纸/线条插画风格；不适合照片级写实画面。

## 选择模型

在网页创作输入框下方的「模型」菜单选择模型。「一句话成片」和模板分镜都支持选择。任务会保存模型，重试时沿用原选择。旧任务和未指定模型的请求默认使用 Claude Opus 5.5。

| 模型 | Bedrock 模型 ID | Mantle 接口 |
|---|---|---|
| Claude Opus 5.5 | `anthropic.claude-opus-5-5` | Messages |
| GPT-6.3 Astra | `openai.gpt-6.3-astra` | Responses |

`GET /api/catalog` 的 `models` 返回可选模型列表。自动成片 `POST /api/jobs/automatic` 传 `output.model`，手动生成分镜 `POST /api/storyboard` 传 `model`，提交分镜制作 `POST /api/jobs` 传 `settings.model`，值均为表中的模型 ID。

默认区域为 `us-east-1`，`ASTRA_REGION` 默认沿用 `CLAUDE_REGION`。目录中列出的模型仍需账号获准访问。Astra 未开通时会提示权限错误，可改选 Claude 重新提交。

## 架构（前后端分离）

```
                        ┌──────────────── CloudFront (HTTPS, 单域名) ────────────────┐
浏览器 ───────────────► │ /*        → S3 前端桶   (OAC，私有)                          │
                        │ /media/*  → S3 媒体桶   (OAC，私有)  成片 mp4 / 缩略图       │
                        │ /api/*    → VPC Origin → 内部 ALB → ECS Fargate「API」       │
                        └───────────────────────────────────────────────────────────┘
API (FastAPI) ── 手动模式：所选模型 生成可编辑分镜
     │  写任务 → DynamoDB          发消息 → SQS
     ▼
ECS Fargate「Worker」(按队列深度 0..3 自动伸缩，渲染中开启 Task Scale-in Protection)
  自动模式：根据原始要求生成故事线、分镜、风格和声音方案，保存后直接进入制作
  每个镜头并行：
     1. Polly 配音 → 由旁白时长决定镜头时长
     2.模型编写可逐帧定位的 HTML 动画（window.renderFrame(t) / CSS 动画）
     3. Playwright Chromium 逐帧截图 → ffmpeg 编码（断网沙箱）
        渲染报错 / 空白 / 静止 → 把错误发回模型修复（最多 2 次）
     4. 抽 4 张关键帧给模型审片 → 不满意则改代码重渲染（1 轮）
     5. ffmpeg 混音、烧录字幕、淡入淡出
  → 拼接成片上传 S3 媒体桶，状态写回 DynamoDB
```

- ALB 是 **internal**，只允许 CloudFront origin-facing 前缀列表访问，不暴露公网。
- 前端与 API 同域，无 CORS。
- **用户登录**：Amazon Cognito 托管登录页 + OAuth2 授权码 + PKCE；API 校验 Cognito access token
  （签名、issuer、client_id、过期）。任务按用户隔离（DynamoDB `by_owner` 索引），每人最多同时渲染 3 个视频。
- 每个镜头的 HTML 和片段存 S3 `work/`（7 天过期），失败重试只重做失败镜头。

## 功能

- **一句话成片**：无需选择模板，直接描述要求或粘贴素材，系统自动整理叙事结构，编写分镜和旁白，
  选择视觉风格、画幅、语言、配音员、语速与字幕，再完成视频制作。可以在要求里指定这些内容，包括“无旁白”。
  网页和 Android 均可使用；输出面板可选择分辨率、帧率和制作精度。
  提交后立即进入后台队列，关闭页面仍继续制作，在作品库查看进度；失败可重试，已保存的方案和完成镜头会保留。
- **33 个完整模板**，覆盖营销推广、知识科普、数据报告、社交短视频、企业宣传、节日祝福、
  本地生活、生活出行、教育培训、公益倡导和文化阅读，支持关键词搜索与分类筛选。
  选中即载入完整项目：示例创意、受众、示例品牌、全部选项，以及写好的分镜（标题、设计规范、每个镜头的画面与旁白），
  用户替换文字和品牌后即可渲染；也可以改创意后让模型按模板结构重写分镜。示例中的品牌与数据均为虚构。
  新增旅行攻略、餐饮门店、房产空间介绍、课程招生、产品选型对比、客户案例、新员工入职、项目路演、
  技术原理动画、信息安全培训、环保公益、家常食谱、久坐活动提醒、读书分享、儿童睡前故事、婚礼邀请。
- **12 种视觉风格**：扁平插画、等距 2.5D、剪纸层叠、水墨国风、赛博霓虹、瑞士极简、数据新闻、孟菲斯波普、线条手绘、复古像素、科技蓝图、玻璃拟态；或交给模型决定。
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
| `backend/studiomaker/models.py`、`astra.py` | 模型目录与路由、GPT-6.3 Astra 客户端 |
| `backend/studiomaker/claude.py` | Bedrock Mantle 客户端（自适应思考、流式、拒答回退到 Opus 5） |
| `backend/studiomaker/storyboard.py` | 分镜 + 设计规范（Pydantic 结构化输出） |
| `backend/studiomaker/director.py` | 自由输入的自动内容编排、风格与配音方案 |
| `backend/studiomaker/animator.py` | 镜头动画代码编写 / 报错修复 / 关键帧审片 |
| `backend/studiomaker/renderer.py` | Playwright 逐帧渲染 HTML → MP4 |
| `backend/studiomaker/tts.py` | Polly 配音 |
| `backend/studiomaker/compose.py` | ffmpeg 剪辑与字幕 |
| `backend/studiomaker/pipeline.py` / `store.py` | 任务编排 / DynamoDB 状态 |
| `infra/` | CDK (TypeScript) 全部基础设施 |

## Android 客户端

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

## 部署

```bash
cd infra && npm install
npx cdk deploy StudioMaker          # us-east-1，输出 Url 和 UserPoolId
```

默认**关闭自助注册**（每个任务都消耗模型 token），由管理员创建用户，Cognito 会把临时密码发到用户邮箱，首次登录时修改：

```bash
aws cognito-idp admin-create-user --user-pool-id <UserPoolId> \
  --username alice@example.com --user-attributes Name=email,Value=alice@example.com Name=email_verified,Value=true
```

开放注册：`npx cdk deploy -c selfSignUp=true`。用户可在登录页"忘记密码"自助重置；MFA（TOTP）为可选。

部署前请在 Bedrock（us-east-1）开通所选模型的访问权限。只改前端时同样 `cdk deploy`。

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
| `MAX_PARALLEL_SHOTS` | `6` | 同时编写/渲染的镜头数 |
| `MAX_FIX_ATTEMPTS` | `2` | 渲染报错后让模型修复的次数 |

## 成本与耗时

- 只有模型 token 费用（+ Polly），没有按视频秒数计费。每个镜头约 1 次编写 + 1 次审片调用。
- effort=high 时编写一个镜头约 5–10 分钟，镜头并行；4 镜头 44 秒的视频实测约 14 分钟出片。
- 常驻成本：NAT Gateway ×1、内部 ALB、API Fargate 任务 ×1（Worker 空闲时缩到 0，首个任务冷启动约 3 分钟）。
- 媒体桶与任务表设为 RETAIN，`cdk destroy` 后需手动删除。
