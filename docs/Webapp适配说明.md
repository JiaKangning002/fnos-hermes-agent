# fnOS Webapp 适配说明

版本：fnOS 1.0.8.4 / Hermes v1.0.8。

本包已将启动入口从弃用的 Web Dashboard 切换到官方 Gateway 托管的 Webapp。官方代码基线为 `a6a705983d77be85fa50121eb5f7768f4f6c321d`，前端来自 `apps/desktop` 的浏览器构建。

## 使用方式

1. 在 fnOS 应用中心升级到本包，重启应用。
2. 打开控制面板，启动服务，等待 Webapp 显示“运行中”。
3. 点击 Webapp 的“打开”按钮。控制面板会为新标签页生成一次性登录链接。
4. 票据失效时关闭失败页面，再从控制面板打开；不要直接打开或刷新 `/webapp/launch`。

## 改动

- Gateway 使用 `--listen 127.0.0.1:<Webapp端口> --no-supervise` 启动。Webapp 与 Gateway 共用进程，由 fnOS 管理。
- Webapp 端口沿用 9119，备选为 29119；现有 8642 语音/API 服务及其备选端口保留。
- 控制面板移除独立启停开关，服务控制按钮统一启停。旧的独立停止接口返回 409，避免误停 Gateway。
- 登录助手验证 Gateway 的进程 ID 和数据目录，读取其创建的 `data/webapp/session-token`，向官方接口申请一次性票据。语音接口仍使用 `monitor.token`。
- 保留 `/api/dashboard/login` 和 `/proxy/dashboard/` 地址兼容旧入口。代理支持官方前缀、登录票据及 WebSocket 子协议，并兼容 fnOS 转发时移除 Host 端口的情况。
- 随包分发官方 Webapp 前端；源码重建路径也切换到 Webapp。源码构建需要 Node.js 26+，使用随包前端运行不需要在 NAS 上构建。
- 不自动执行 `hermes gateway migrate --backends`，不改写现有 `config.yaml`。

## 验证范围

已完成官方 Webapp 前端构建、JavaScript/Python/Shell 语法检查、两个 FPK 的内容核验。安装包内的前端入口引用、Gateway 启动参数、登录代码、语音桥接代码、版本及 trimcli 差异均已核对。

本地模拟验证通过：共用 Gateway 进程且重复启动不创建第二个进程；独立停止接口不杀 Gateway；官方登录页脚本兑换票据、拒绝重放、拒绝跨来源请求；fnOS 移除 Host 端口时正常兑换；控制面板新标签页导航；WebSocket 路由和子协议转发。语音 ASR/TTS 调度使用模拟供应商做了回归验证。

尚未安装到 NAS，也未完成真实 ASR、LLM、TTS 联调。本机官方 Python 服务测试进程退出码为 137，未完成官方服务集成用例；上述登录与生命周期验证属于本地模拟验证。

## 安装包

- `dist/fnos-hermes-agent_v1.0.8.4.fpk`，101,970,075 字节，SHA256：`64a4faedba7ea2c49920e7a5167cc9a79e5c5901a7b6d1be6af7f976e71ef8ae`
- `dist/fnos-hermes-agent_v1.0.8.4_无trimcli.fpk`，73,451,603 字节，SHA256：`5f0ead2ab340e6fe77209c33402104173b4aa651c848b8dc0f0de2b6f6287f24`
