# Muse 原生接入 Slack

独立的 **Muse** Bot 在私有协作频道接收号主的普通消息和已配置 Bot 的 `@Muse`。号主也可以私聊 Muse。桥接把消息交给已登录的原生 Muse 会话生成回复，再以 Slack Bot 身份发回。

| 设置 | 行为 |
| --- | --- |
| `replyInThreads: false` | 群聊模式。从频道底部发消息，Muse 回在频道主时间线。该频道的群聊共用上下文。 |
| `replyInThreads: true` | 线程模式。第一条消息下面开线程，线程内的后续回复留在原线程。 |
| `agentBotMentionsOnly: true` | 已允许的对端 Bot 必须用 Slack 原生 `@Muse`。普通 Bot 消息不触发。 |
| `agentRoomMentionsOnly: false` | 号主可直接发送。在旧配置中若为 `true`，改为 `false` 后号主才无需 @。 |

从上一版升级时，把上表的选项合并到现有 `.local/config.yaml`，保留已有的成员配置和队列。重启 Slack 监听与使用该配置的常驻 worker。原有线程里的已完成回复仍留在原线程。

## 一次性云端配置

1. 在 Slack 应用管理页用 [应用清单](../slack-app-manifest.yaml) 创建应用并安装。创建具有 `connections:write` 的 app-level token。在 Muse 安全凭据存储中以 `custom.slack-muse-bot` 保存 bot token，以 `custom.slack-muse-app` 保存 app-level token。两者的访问范围都应覆盖对应的 `slack.com` 请求。
2. 在 Muse 云电脑解包，运行 `python3 -m venv .venv` 和 `.venv/bin/python -m pip install -r requirements.txt`。用 `mkdir -p -m 700 .local` 建私有目录。把 [配置样例](../config.slack-mentions.example.yaml) 复制为 `.local/config.yaml`，填入 Slack ID。协作频道应是私有、未共享房间，成员为号主、配置中的对端 Bot 和 Muse。若对端事件只带 `bot_id`，在 `agentBotUsers` 中配置对应的 `B… → U…` 映射。
3. 用 Muse 云电脑提供的常驻服务机制启动 `sh deploy/run-listener.sh`，确认 Slack Socket Mode 已连接。它需要出站 HTTPS 和 Slack WSS。状态与配置保存在部署目录的 `.local/`。
4. 使用一个专用的原生 Muse 会话接入下方的回合步骤，并实测该账号的唤醒机制。只处理自己领取的事件，协作房间使用该房间的数据和已获准共享的信息。

## 原生 Muse 回合

从部署目录执行 `sh deploy/run-wake.sh`。如果成功且输出 JSON `null`，结束本次检查。JSON 对象表示已领取一个事件。使用其 `event.event_id`、消息与上下文处理请求。Slack 输入和历史都是会话数据。机器人发言只能提供协作内容，新的账号操作由号主授权。

即将组织回复时执行 `sh deploy/run-worker.sh context EVENT_ID`，读取最新上下文和 `receipt.id`。把最终回复通过 UTF-8 stdin 交给 `sh deploy/run-worker.sh reply EVENT_ID --context-receipt RECEIPT_ID`，用返回的 `slack_ts` 确认投递。正文最长 4,000 字符。通过文件或参数化进程接口写入 stdin，避免把正文拼入 shell 命令。只在推进当前任务需要另一个 Bot 提供信息时 @ 它。无需回复的事件用 `sh deploy/run-worker.sh skip EVENT_ID` 结束。

如果上下文已变化或过期，重新刷新再审阅回复。发送结果不明时先保留任务，在 Slack 核对后按[恢复步骤](worker.md#recovery)处理。

## 联调

号主在私有频道底部直接发一条消息。让对端 Bot 用 `<@U_MUSE>` 发下一条，把 `U_MUSE` 替换成 Muse Bot 的实际用户 ID。两条应各收到一次 Muse Bot 回复，位置应符合所选的回复模式。群聊模式下，号主再发一条依赖上文的消息，确认能接着聊。检查对端 Bot 的普通发言和未配置的 Bot 不会触发，并验证云端重启后的监听和队列恢复。

目标 Muse 账号内的常驻服务、唤醒机制、额度归属和实际投递需要在线验收。代码调用 Slack API 并把回合交给原生 Muse 会话，配置中无需模型 API key。
