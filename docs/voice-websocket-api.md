# Hermes 语音 WebSocket 接口使用说明

本文面向外部语音设备接入，说明设备如何通过 WebSocket 向 Hermes 发送裸 Opus packet，并接收服务端返回的 ASR、LLM、TTS 状态和 TTS Opus 音频帧。

适用版本：`fnos-hermes-agent 0.21.6.1` 及之后包含 `hermes.voice.duplex.v1` 协议的版本。

## 接口地址

fnOS 应用代理路径：

```text
wss://<NAS_HOST>/app/hermes-agent/proxy/gateway/v1/voice/ws?token=<monitor.token>
```

本地等价路径：

```text
ws://<HOST>/api/voice/ws?token=<monitor.token>
```

鉴权支持两种方式：

```http
Authorization: Bearer <monitor.token>
```

或：

```text
?token=<monitor.token>
```

`monitor.token` 位于应用数据目录，常见路径为：

```text
/vol1/@appdata/hermes-agent/monitor.token
```

如果通过 fnOS 公网页面路径访问时被登录页拦截，设备端应优先走 LAN、VPN 或能直连应用代理的地址。Hermes 自身仍要求 `monitor.token` 鉴权。

## 协议模型

协议名：

```text
hermes.voice.duplex.v1
```

传输规则：

| 内容 | WebSocket 帧类型 | 说明 |
| --- | --- | --- |
| 控制消息 | text | JSON 字符串 |
| 上行语音 | binary | 一个 WebSocket binary frame 对应一个裸 Opus packet |
| 下行语音 | binary | 一个 WebSocket binary frame 对应一个 TTS Opus packet |

一次语音交互的顺序：

```text
连接 WebSocket
<- voice.ready
-> hello
<- hello
-> listen.start
-> binary Opus packet
-> binary Opus packet
-> ...
-> listen.stop
<- asr.started
<- asr.final
<- llm.started
<- llm.completed
<- tts.started
<- tts.audio
<- binary Opus packet
<- binary Opus packet
<- ...
<- tts.audio.end
<- tts.completed
<- message.completed
```

当前版本按 `listen.start` 到 `listen.stop` 之间的整段音频做 ASR，不做逐帧实时 partial ASR。

## 连接建立

WebSocket 建立后，服务端会先返回：

```json
{
  "type": "voice.ready",
  "session_id": null
}
```

设备随后发送 `hello` 声明音频参数。

### hello

请求：

```json
{
  "type": "hello",
  "request_id": "hello-1",
  "transport": "websocket",
  "session_id": "optional-existing-session-id",
  "audio_params": {
    "format": "opus",
    "sample_rate": 16000,
    "channels": 1,
    "frame_duration": 20
  }
}
```

字段说明：

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `type` | 是 | 固定为 `hello` |
| `request_id` | 否 | 客户端生成的请求 ID，便于串联日志 |
| `transport` | 否 | 固定传 `websocket`，不传时服务端默认按 `websocket` |
| `session_id` | 否 | 复用已有会话；不传时服务端会创建 `Voice Chat` 会话 |
| `audio_params.format` | 是 | 传 `opus`，表示后续 binary frame 是裸 Opus packet |
| `audio_params.sample_rate` | 是 | 设备端 PCM 采样率，例如 `16000` 或 `48000` |
| `audio_params.channels` | 是 | 声道数，建议 `1` |
| `audio_params.frame_duration` | 是 | 每个 Opus packet 对应的时长，单位毫秒，建议 `20` |

响应：

```json
{
  "type": "hello",
  "request_id": "hello-1",
  "protocol": "hermes.voice.duplex.v1",
  "session_id": "session-id-or-null",
  "input": {
    "binary": true,
    "frame": "one WebSocket binary frame = one Opus packet",
    "formats": ["opus"],
    "max_bytes": 26214400,
    "mode": "hello + listen start + binary Opus packets + listen stop"
  },
  "output": {
    "binary": true,
    "frame": "one WebSocket binary frame = one Opus packet",
    "codec": "opus"
  },
  "controls": ["hello", "listen.start", "listen.stop", "abort", "ping"],
  "audio_params": {
    "transport": "websocket",
    "format": "opus",
    "codec": "opus",
    "sample_rate": 16000,
    "channels": 1,
    "frame_duration": 20
  }
}
```

## 上行收音

### 开始收音

推荐使用：

```json
{
  "type": "listen.start",
  "request_id": "turn-1"
}
```

响应：

```json
{
  "type": "listen.started",
  "request_id": "turn-1",
  "audio": {
    "transport": "websocket",
    "format": "opus",
    "codec": "opus",
    "sample_rate": 16000,
    "channels": 1,
    "frame_duration": 20
  }
}
```

### 发送 Opus packet

录音期间，设备把 PCM 编码为 Opus。每个 Opus packet 直接作为一个 WebSocket binary frame 发送。

不要在 binary frame 里额外包 JSON、长度头、序号头或 RTP 头。WebSocket 帧边界就是 packet 边界。

```text
binary frame #1 = Opus packet #1
binary frame #2 = Opus packet #2
binary frame #3 = Opus packet #3
```

要求：

| 项 | 要求 |
| --- | --- |
| 上行编码 | Opus |
| 上行封装 | 裸 Opus packet |
| packet 边界 | 一个 WebSocket binary frame 一个 packet |
| 推荐帧长 | 20 ms |
| 推荐声道 | 单声道 |
| 单次收音大小 | 最大 25 MB |

服务端会在 `listen.stop` 后，把这些裸 Opus packet 临时封装成 Ogg/Opus 文件，再交给 Hermes 内部 ASR 模块。设备侧不需要发送 Ogg 或 WebM 容器。

### 结束收音

推荐使用：

```json
{
  "type": "listen.stop",
  "request_id": "turn-1"
}
```

也兼容：

```json
{
  "type": "listen.end",
  "request_id": "turn-1"
}
```

`listen.stop` 会触发后续 ASR、LLM、TTS 处理。服务端处理期间，设备继续读取 JSON 状态和 binary 音频帧。

## 服务端返回事件

### ASR 状态

开始转写：

```json
{
  "type": "asr.started",
  "request_id": "turn-1",
  "audio": {
    "format": "opus",
    "codec": "opus",
    "sample_rate": 16000,
    "channels": 1,
    "frame_duration": 20,
    "detected_container": "opus-packets",
    "packet_count": 128,
    "size": 24576
  }
}
```

字段里的 `path` 如果出现，只用于服务端调试，设备端不要依赖它。

转写完成：

```json
{
  "type": "asr.final",
  "request_id": "turn-1",
  "transcript": "帮我总结一下今天的待办",
  "no_speech": false,
  "filtered": false,
  "provider": "provider-name-or-null"
}
```

如果 `transcript` 为空，服务端会直接返回 `message.completed`，不会继续调用大模型和 TTS。

### LLM 状态

开始调用大模型：

```json
{
  "type": "llm.started",
  "request_id": "turn-1",
  "session_id": "session-id",
  "transcript": "帮我总结一下今天的待办"
}
```

大模型完成：

```json
{
  "type": "llm.completed",
  "request_id": "turn-1",
  "ok": true,
  "session_id": "session-id",
  "transcript": "帮我总结一下今天的待办",
  "reply": "今天的待办主要有三项...",
  "error": null,
  "tool_events": []
}
```

### TTS 状态和音频

开始合成：

```json
{
  "type": "tts.started",
  "request_id": "turn-1",
  "format": {
    "codec": "opus",
    "container": "ogg",
    "mime_type": "audio/ogg"
  }
}
```

服务端准备发送音频：

```json
{
  "type": "tts.audio",
  "request_id": "turn-1",
  "format": "opus",
  "packet_count": 96,
  "frame": "one WebSocket binary frame = one Opus packet",
  "sample_rate": 48000,
  "channels": 1
}
```

随后服务端发送多个 binary frame：

```text
binary frame #1 = TTS Opus packet #1
binary frame #2 = TTS Opus packet #2
binary frame #3 = TTS Opus packet #3
```

设备端收到这些 binary frame 后，按 Opus packet 解码并播放。

音频发送结束：

```json
{
  "type": "tts.audio.end",
  "request_id": "turn-1",
  "packet_count": 96
}
```

TTS 完成：

```json
{
  "type": "tts.completed",
  "request_id": "turn-1",
  "format": "opus",
  "codec": "opus",
  "packet_transport": "websocket-binary",
  "source_container": "ogg",
  "provider": "provider-name-or-null"
}
```

### 整轮完成

```json
{
  "type": "message.completed",
  "request_id": "turn-1",
  "ok": true,
  "session_id": "session-id",
  "transcript": "帮我总结一下今天的待办",
  "reply": "今天的待办主要有三项...",
  "error": null,
  "tool_events": []
}
```

设备端可以把 `message.completed` 作为本轮交互结束信号。

## 中断和保活

中断当前任务：

```json
{
  "type": "abort",
  "request_id": "turn-1"
}
```

服务端返回：

```json
{
  "type": "message.stopped",
  "request_id": "turn-1"
}
```

保活：

```json
{
  "type": "ping",
  "request_id": "ping-1"
}
```

响应：

```json
{
  "type": "pong",
  "request_id": "ping-1",
  "ts": 1760000000000
}
```

## 错误格式

错误统一使用 JSON text frame：

```json
{
  "type": "error",
  "code": "not_listening",
  "request_id": "turn-1",
  "error": "send listen.start before binary audio frames"
}
```

常见错误：

| code | 场景 | 处理建议 |
| --- | --- | --- |
| `invalid_json` | text frame 不是合法 JSON | 检查控制消息序列化 |
| `not_listening` | 没有先发 `listen.start` 就发 binary，或没有活动收音却发 `listen.stop` | 按状态机发送 |
| `empty_audio` | `listen.start` 和 `listen.stop` 之间没有音频帧 | 检查录音和编码链路 |
| `audio_too_large` | 单次收音超过 25 MB | 缩短按住说话时长或降低码率 |
| `unsupported_audio_format` | 声明的格式不是可处理音频 | 使用 `audio_params.format=opus` 并发送裸 Opus packet |
| `asr_failed` | ASR 转写失败 | 检查 ASR 配置、音频内容和服务端日志 |
| `tts_failed` | TTS 合成失败 | 检查 TTS 配置 |
| `tts_packetize_failed` | TTS 结果无法拆成 Opus packet | 检查 TTS 输出格式 |
| `tts_not_opus` | TTS 没有生成 Ogg/Opus | 安装 ffmpeg 或配置支持 Opus 的 TTS |
| `session_not_found` | 指定的 `session_id` 不存在 | 去掉 `session_id` 让服务端创建新会话，或传正确会话 ID |
| `internal_error` | 服务端内部异常 | 查看 Hermes 日志 |

## Node.js 示例

```js
import WebSocket from "ws";

const token = process.env.HERMES_MONITOR_TOKEN;
const url = `wss://<NAS_HOST>/app/hermes-agent/proxy/gateway/v1/voice/ws?token=${encodeURIComponent(token)}`;
const ws = new WebSocket(url);

ws.on("open", () => {
  ws.send(JSON.stringify({
    type: "hello",
    request_id: "hello-1",
    transport: "websocket",
    audio_params: {
      format: "opus",
      sample_rate: 16000,
      channels: 1,
      frame_duration: 20
    }
  }));
});

ws.on("message", (data, isBinary) => {
  if (isBinary) {
    playOpusPacket(data);
    return;
  }

  const event = JSON.parse(data.toString());
  console.log("event:", event);
  if (event.type === "message.completed") {
    console.log("reply:", event.reply);
  }
});

function onPushToTalkStart() {
  ws.send(JSON.stringify({ type: "listen.start", request_id: "turn-1" }));
}

function onEncodedOpusPacket(packet) {
  // packet 必须是单个裸 Opus packet，不要带 Ogg/WebM/RTP 头。
  ws.send(packet);
}

function onPushToTalkStop() {
  ws.send(JSON.stringify({ type: "listen.stop", request_id: "turn-1" }));
}

function playOpusPacket(packet) {
  // 这里接设备侧 Opus 解码播放逻辑。
}
```

## 设备端接入检查清单

- 连接地址使用 `/proxy/gateway/v1/voice/ws`，并带上 `monitor.token`。
- 连接成功后发送 `hello`，`audio_params.format` 传 `opus`。
- 用户按下说话键时发送 `listen.start`。
- 录音期间每个 WebSocket binary frame 只放一个裸 Opus packet。
- 用户松开说话键时发送 `listen.stop`。
- 收到 `asr.final` 后可以显示转写文本。
- 收到 `llm.completed` 后可以显示文本回复。
- 收到 `tts.audio` 后开始接收二进制 TTS Opus packet。
- 收到 `tts.audio.end` 后结束本次播放流。
- 收到 `message.completed` 后认为本轮交互结束。

## 当前边界

- 当前不是实时 ASR。服务端会等到 `listen.stop` 后才转写整段音频。
- 上行裸 Opus packet 必须和 `frame_duration` 匹配，否则服务端封装 Ogg/Opus 时的时间轴会不准。
- 下行 TTS packet 来自服务端生成的 Ogg/Opus 文件拆包结果，设备端按 Opus packet 解码播放即可。
- 一个 WebSocket 连接建议同一时间只跑一轮语音交互。下一轮最好等上一轮 `message.completed` 后再开始。
- 仍保留文本调试入口：发送带 `text`、`transcript` 或 `message` 字段的 JSON，可以跳过 ASR，直接进入 LLM 和 TTS。
