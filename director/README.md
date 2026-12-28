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

## 设计要点

- **持久化**：项目文件和对话都在 EFS，会话结束后可以接着做。主控用运行时配置挂载；GPU 用的 Instances 类型不支持 EFS 配置，所以用 `PRIVILEGED` 模式在容器内自行挂载同一目录。
- **搜索**：AgentCore Web Search（直接调用 API）、DuckDuckGo（被拒时换其他引擎）、Wikimedia Commons。
- **隔离**：每个项目独立 session；EFS 上每个项目用独立系统用户；S3 和 DynamoDB 权限限定在自己的 session 前缀和分区。GPU 容器内权限较高，理论上能访问其他项目的目录，对外开放前需要收紧。

## 部署

先部署主栈，再运行：

```bash
infra/deploy-director.sh
```

首次使用前要把 GPU 工具装到 EFS：在一台挂载了 `/director/tools` 的 GPU 机器上，以 root 运行 `director/tools/setup.sh`；写实人物再运行 `director/tools/setup-human.sh`。新人物建模后自动精修（`lib/refine.py`、`real_fix.py`），`check` 命令拍四个角度并与定妆图对照。短剧流程依赖主项目的两套引擎：风格化人物（`backend/studiomaker/studio3d.py`）和写实人物（`backend/studiomaker/humans.py`、`human/`）。
