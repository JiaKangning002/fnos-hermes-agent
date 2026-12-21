# Hermes Agent for fnOS

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Platform: Fnos](https://img.shields.io/badge/Platform-Fnos%20-green.svg)]()
[![Arch: x86_64 | arm64](https://img.shields.io/badge/Arch-x86__64%20%7C%20arm64-orange.svg)]()

Hermes Agent 是专为适配飞牛 NAS（fnOS）的 AI 助手应用，通过原生`fpk` 应用中心部署。采用基于 Node.js 的 Monitor 服务进行进程管理，提供基于 Web 的控制面板用于配置和对话交互。

## 更新提醒
* 我们有另一个全新的版本，支持对话中选择专家团+工作流等，功能更多：https://github.com/veenyi/fnos-hermes-agent
* 本项目不定期更新，也可能只留存长期稳定版本
  
## 功能特性

* 支持多通讯渠道接入（微信、QQ 机器人、飞书、WhatsApp、Telegram），网页内扫码绑定，渠道独立启停
* 支持网页端对话，支持完整的Markdown输出
* 支持网页对话js版转换url为二维码、文本等格式的转码
* 支持对话传入图片、文件供AGENT分析
* 支持模型回退机制，主模型故障时自动切换备用模型，保障服务连续性
* 对话支持多窗口并行问询、超时自动提示、新窗口打开持续响应

### 环境要求

- 可用存储空间：约 1GB（含 Python 依赖包和缓存）
- 依赖项：Node.js v24（安装时自动处理）

### 安装步骤

1. 在飞牛应用中心添加第三方源或直接上传 `.fpk` 安装包
2. 等待安装完成，桌面出现应用图标
3. 点击图标打开控制面板
4. 在「模型」页选择模型供应商并填入 API Key
5. 在「概览」页面，点击启动即可进行对话

应用启动后自动监听内部端口，无需手动配置网络，通过应用中心的快捷入口进入。

## 目录结构

```
/app/home/data/                    # 应用数据目录（持久化）
├── venv/                          # Python 虚拟环境
│   └── bin/                       # Python 可执行文件（python3、uv、hermes）
├── .uv-cache/                     # uv 包缓存
├── config.yaml                    # 主配置文件
├── .env                           # 环境变量（API Key 等）
├── sessions/                      # 会话历史记录
├── skills/                        # 技能库（随版本更新）
├── workspace/                     # 工作区文件（生成的报告、代码等）
├── weixin/accounts/               # 微信绑定数据（JSON 文件）
├── SOUL.md                        # 系统提示词（首次安装部署）
└── AGENTS.md                      # 执行参考规则（首次安装部署）

/var/apps/hermes-agent/            # 应用运行目录
├── target/                        # 程序本体（监控脚本、静态资源）
│   ├── server/monitor.js          # Monitor HTTP 服务（Node.js）
│   └── ui/                        # 前端静态文件
├── hermes-agent.sock              # Unix socket（通信端点）
└── var/                           # 运行时数据
    ├── gateway.pid                # Gateway 进程 PID
    ├── monitor.token              # API 认证令牌
    ├── hermes.log                 # 运行日志
    └── chat/                      # 聊天数据
        ├── config.json
        └── sessions/

/vol1/@appdata/hermes-agent/       # 应用数据备份目录（升级保留）
├── tmp/                           # 临时文件（重启清空）
├── monitor.token                  # 监控令牌副本
├── *.pid                          # PID 文件
└── *.log                          # 日志归档
```

## 进程架构

```
应用启动脚本 → Monitor (Node.js, /var/apps/hermes-agent/server/monitor.js)
                                         │
                                         ├─► Unix socket: /var/apps/hermes-agent/hermes-agent.sock
                                         │                 └─► 控制面板前端 (app/ui/index.html)
                                         │
                                         └─► HTTP 代理 → Hermes Gateway (:8642)
                                                          ├─► 模型供应商 API / WS 消息通道
                                                          └─► Webapp (:9119，Gateway 同进程)
```

### 服务启停

应用生命周期由 fnOS 统一管理。控制面板的启动、停止、重启按钮统一控制 Gateway 和 Webapp；Webapp 不再单独启停，也不调用 systemd。

### 端口说明
- 启动时会探测端口，如果默认端口**8642**或**9119**被占用，则改为**28642**和**29119** 
- **8642** — Hermes Gateway 通信端口（内部使用，不对外暴露）
- **9119** — Gateway 托管的 Webapp 端口（本地回环访问）

### Webapp 登录（1.0.8.4 起）

旧 Web Dashboard 已弃用，本包改为随 Gateway 启动官方 Webapp，包含独立的 Webapp 前端资源。在 fnOS 控制面板启动服务，等 Webapp 显示运行中后点击“打开”。控制面板通过需要 Monitor 令牌的 `POST /api/dashboard/login` 获取官方一次性票据，在新标签页完成登录，无需 SSH 执行命令。为兼容旧入口，接口名和 `/proxy/dashboard/` 地址保留。

票据只放在链接片段中，浏览器凭证由官方登录页保存到当前标签页的 `sessionStorage`。重新加载该标签页可以继续使用，打开新标签页请再次从控制面板进入。票据过期时，关闭该标签页并重新点击入口；获取票据失败时，重启服务后重试。不要直接打开或刷新 `/webapp/launch`。

Gateway 使用 `--listen 127.0.0.1:9119 --no-supervise`（端口冲突时为 29119）挂载 Webapp，不改写现有 `config.yaml`，不自动执行后端迁移。Webapp 登录使用 Gateway 创建的 `data/webapp/session-token`，语音 WebSocket 仍使用 `monitor.token`，两套凭据独立。

### 外部语音 WebSocket 接口

完整设备接入说明见 [`docs/voice-websocket-api.md`](docs/voice-websocket-api.md)。

外部语音设备可通过 WebSocket 接入 Hermes 的语音链路：设备采集 PCM 后编码为 Opus，每个 Opus packet 作为一个 WebSocket binary frame 发送给 Hermes；Hermes 服务端完成 ASR -> LLM -> TTS，并把 TTS 的 Opus packet 作为 binary frame 返回给设备解码播放。

```js
import WebSocket from "ws";
const opusPackets = []; // 设备录音期间编码得到的一帧帧 Opus packet

const ws = new WebSocket(
  "wss://<NAS_HOST>/app/hermes-agent/proxy/gateway/v1/voice/ws?token=<monitor.token 中的令牌>"
);

ws.on("open", () => {
  ws.send(JSON.stringify({
    type: "hello",
    request_id: "demo-1",
    transport: "websocket",
    audio_params: {
      format: "opus",
      sample_rate: 16000,
      channels: 1,
      frame_duration: 20
    }
  }));
  ws.send(JSON.stringify({ type: "listen.start", request_id: "turn-1" }));
  for (const packet of opusPackets) ws.send(packet); // 一个 binary frame = 一个 Opus packet
  ws.send(JSON.stringify({ type: "listen.stop", request_id: "turn-1" }));
});

ws.on("message", (data) => {
  if (Buffer.isBuffer(data)) {
    // 服务端返回的 TTS Opus packet，设备端逐帧解码播放。
    return;
  }
  console.log(JSON.parse(data.toString()));
});
```

等价本地路径：`/api/voice/ws`。握手鉴权支持 `Authorization: Bearer <token>` 或查询参数 `?token=<token>`。服务端连接成功后会先返回 `voice.ready`；设备发送 `hello` 后，服务端会返回协议版本、支持的输入格式和输出事件。

控制消息均为 JSON 文本帧：

| 方向 | type | 说明 |
| --- | --- | --- |
| 设备 -> 服务端 | `hello` | 声明 `transport=websocket` 和 `audio_params.format=opus`、`sample_rate`、`channels`、`frame_duration` |
| 设备 -> 服务端 | `listen.start` | 开始一次收音，后续每个二进制帧按一个 Opus packet 处理 |
| 设备 -> 服务端 | 二进制帧 | 裸 Opus packet；一个 WebSocket binary frame 对应一个 Opus packet |
| 设备 -> 服务端 | `listen.stop` / `listen.end` | 结束收音并触发 ASR、LLM、TTS |
| 设备 -> 服务端 | `abort` | 中断当前 ASR/LLM/TTS 任务 |
| 服务端 -> 设备 | `asr.started` / `asr.final` | 转写状态和最终文本 |
| 服务端 -> 设备 | `llm.started` / `llm.completed` | 大模型处理状态和文本回复 |
| 服务端 -> 设备 | `tts.started` / `tts.audio` / 二进制帧 / `tts.audio.end` / `tts.completed` | TTS 状态、音频元信息、Opus packet 和完成状态 |
| 服务端 -> 设备 | `error` | 参数、鉴权、音频格式、ASR/TTS 等错误 |

当前实现按 `listen.start` 到 `listen.stop` 的整段音频做转写；本版本不做逐帧实时 partial ASR。服务端会在内部把收到的裸 Opus packet 临时封装为 Ogg/Opus 文件供 ASR 使用，设备侧不需要发送 Ogg/WebM 容器。


## 架构设计

控制面板通过基于 HTTP 的 Node.js 服务器（Monitor）通信，该服务器监听 Unix socket（`/var/apps/hermes-agent/hermes-agent.sock`）。消息被代理至端口 8642 上的 Hermes Gateway 进程。Python 虚拟环境使用 `uv` 作为包管理器，依赖项在安装时从 PyPI 镜像源拉取（阿里云镜像优先，GitHub 备用）。

监控令牌（Token）位于 `/vol1/@appdata/hermes-agent/monitor.token`，每次应用启动时生成随机字符串，前后端通过此 Token 鉴权。写操作（配置修改、进程重启）必须携带有效 Token，只读查询（状态、日志）免鉴权。

## 更新

检查最新版本：控制面板「更新」页会自动拉取 PyPI 版本信息，对比当前版本号后发现新版本即可一键升级。


## 截图
![](/preview/home.webp)
![](/preview/monitor.webp)
![](/preview/chat.webp)
![](/preview/list-model.webp)
![](/preview/channels.webp)
![](/preview/updote.webp)
![](/preview/dashboard-chat.webp)

### QQ 交流群
![](/preview/qq.webp)
