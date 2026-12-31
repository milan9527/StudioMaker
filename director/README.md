# 导演：一句话做成一支片子

一个自主工作的智能体（Claude Agent SDK，由 Claude 驱动），自己查资料、写脚本、建模、拍摄、配音和剪辑，中途向用户确认两次，用户随时可以插话。

## 结构

| 部分 | 位置 | 说明 |
|---|---|---|
| 网页 | `frontend/director.html`、`director.js` | 新建项目、看进度、回答问题、插话、上传参考图 |
| API | `director/api/handler.py` | API Gateway + Lambda，Cognito 登录，检查项目归属，每 5 分钟续跑中断的项目 |
| 主控 | `director/agent/` | AgentCore Runtime（microVM，V2），一个项目一个 session |
| 工具与流程 | `director/workspace/.claude/` | Skills（阶段和关卡）、建模库、拍摄和剪辑库、`gpu`、`say` 命令 |
| GPU 工具 | `director/tools/` | 图像、雕塑粗坯、写实人物（`real.sh`）、素材，装在 EFS 上 |
| 基础设施 | `infra/lib/director-stack.ts` | 独立的栈，只引用主栈的网络、GPU 容量池、用户池和媒体桶 |

## 自由创作

像用 Claude Code 一样和智能体对话来做视频、短剧和任何画面。页面 `frontend/create.html`，项目 `mode: "free"`，跑在单独的 AgentCore Runtime `studiomaker_creator` 上（和导演共用镜像、EFS、GPU 和数据表）。

| 部分 | 位置 | 说明 |
|---|---|---|
| 智能体 | `agent/creator.py`、`agent/prompt-free.md` | 继承 `server.py` 的 `Director`。没有固定阶段；长任务放到后台，所以渲染时也能对话；可以中断、插话、续聊 |
| 实时线路 | `agent/live.py`，运行时的 `/ws` | 逐字输出、每一步的命令和结果、新文件的小图、渲染帧数。API 检查归属后签发一次性地址，浏览器直连；断了就回到轮询 API |
| 工具箱 | `api/kit.py` | 用户自己的流程、技能、模版（都是 Claude Code 技能格式）和外接工具（MCP）。文件存在 `kit/`（不对外），用到项目时复制进该会话的目录 |
| 流程和团队 | `workspace/.claude/skills/*` | 流程就是 skill。文件夹里有 `agents/*.md` 的流程带一个团队，页面上可以勾选角色，每个角色是一个子代理（见 `team-production`） |
| 选用 | `creator.py` 的 `_switch`，API 动作 `choose` | 自带的技能和工具（联网搜索、3D 和渲染、配音、模型库、镜头板）默认全开，用户可以逐项关掉，中途也能改。关掉的从项目目录里移走、工具被禁用；改动随用户的下一句话告诉智能体，不另花一轮。这是选用，不是安全边界 |
| 复用 | 工具 `save_reusable`，skill `make-reusable` | 把做成的一次整理成流程、技能或模版，用户点一下就进工具箱 |

本地开发：智能体、API 和页面都能在一台机器上连着真的模型跑，只把表和桶换成本地文件；离线测试在 `backend/tests/test_creator.py`、`test_free.py`。

## 模型库和工作台

- 建模项目（`mode: "model"`）和拍片项目用同一套 API、会话和 GPU，换一份提示（`agent/prompt-model.md`）和流程（skill `model-bench`）。页面在主站：`frontend/models.js`、`viewer.js`、`conversation.js`（和导演页面共用）。
- `lib/bench.py` 把场景打包成三样东西：完整的 `model.blend`（拍片用）、轻量的 `web.glb`（网页转动用，颜色烘焙到顶点，重复构件用实例）、四张渲染图。集合名就是用户能点选的部位名。
- 存入模型库时，API 把文件从项目目录复制到 `media/models/<随机 id>/`。项目选用模型时，API 检查归属后把清单写进该项目的分区，会话只读得到这份清单；人物从角色库复制进项目目录。

## 镜头板

- `lib/cut.py` 的 `Film.go()` 剪完片子后，把每个镜头连同声音切成小段，写出 `out/board.json`：时长、台词、光线、机位、状态（小样或成片）。三种拍法（建筑场景、卡通人物、写实人物）都从这里走，所以共用一套页面。
- 小样：三种引擎各有 `draft` 模式，三分之一分辨率，每三帧渲一帧，放在 `dr/`。有正片帧的镜头优先用正片。
- 页面（`frontend/board.js`）把一批修改作为数据发给 `projects/<id>/edit`，API 校验后转给导演。3D 选机位用 `bench.py stage` 生成的轻量场景，坐标和 Blender 一致。
- 流程见 skill `board`。

## 设计要点

- **持久化**：项目文件和对话都在 EFS，会话结束后可以接着做。主控用运行时配置挂载；GPU 用的 Instances 类型不支持 EFS 配置，所以用 `PRIVILEGED` 模式在容器内自行挂载同一目录。
- **搜索**：AgentCore Web Search（直接调用 API）、DuckDuckGo（被拒时换其他引擎）、Wikimedia Commons。
- **资料库**：`agent/archives.py` 查 OpenAlex（限流时换 Crossref）、维基文库、互联网档案馆、三家博物馆、美国国会图书馆，都免密钥。授权按许可文字判断，查不到的一律只供参考。流程见 skill `research`。
- **资料卡**：`propose_sources` 在权限回调里等用户选择，和提问走同一条路，所以会话中断后回答仍然有效。大文件用签名表单直传 S3。
- **隔离**：每个项目独立 session，S3 和 DynamoDB 权限限定在自己的 session 前缀和分区。共享盘（EFS）上：
  - 任何连接都没有 root 权限（文件系统策略），GPU 容器里的 root 也一样。
  - 每个项目属于自己的系统用户；文件夹名是随机密名，只写在自己的分区里，和公开链接中的项目编号无关；上层目录不能列出。
  - 共享工具目录只读。重新安装工具时，要先临时去掉策略里的 `NobodyIsRoot`，并给 `Mount` 加上 `elasticfilesystem:ClientRootAccess`（只去掉前者没有用），等约 20 秒生效后重新挂载，装完立即恢复。
- **GPU 本地盘**：导演栈有自己的容量提供者 `studiomaker_director_<池>_200`（200 GB；改大小等于换新，名字也要换），主栈的不受影响。`tools/room.sh` 在复制模型前检查剩余空间，不够才删掉这一步用不到的模型；还不够就报错，提示换一台机器。

## 部署

先部署主栈，再运行：

```bash
infra/deploy-director.sh
```

首次使用前要把 GPU 工具装到 EFS：在一台挂载了 `/director/tools` 的 GPU 机器上，以 root 运行 `director/tools/setup.sh`（先临时放开文件系统策略的 root 权限，见“隔离”）；写实人物再运行 `director/tools/setup-human.sh`。新人物建模后自动精修（`lib/refine.py`、`real_fix.py`），`check` 命令拍四个角度并与定妆图对照。短剧流程依赖主项目的两套引擎：风格化人物（`backend/studiomaker/studio3d.py`）和写实人物（`backend/studiomaker/humans.py`、`human/`）。
- **经验库**：`workspace/.claude/skills` 是所有项目共用的经验，每个新会话都会带上。主站页面 `#/skills`（`frontend/skills.js`）读 `frontend/skills.json`，改过 skill 后运行 `python3 scripts/build_skills.py` 重新生成；封面图放 `frontend/skills/<名字>.jpg`。新 skill 在开头写 `metadata: {title, group, from, summary}`，就会出现在页面上。
