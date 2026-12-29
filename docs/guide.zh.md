# GigaMail 指南

[English](guide.md) · [Italiano](guide.it.md) · **中文**

GigaMail 的全部功能详解。简短版本见 [README](readme/README.zh.md)。

## 为什么

- **混合搜索**：提供商搜索（Graph/IMAP）+ 本地 SQLite 索引，快速且支持离线
- **自有归档**：每个账户的每封邮件（含附件）都保存在本地，即使服务器上已删除
  也仍可搜索。电脑上 Outlook 的历史邮件只需导入一次（`gigamail archive`）
- **发件人记忆**：按发件人记录语气、话题与往来历史，让回复更贴切
- **联系人备注**：与每个人之间发生的事 —— 会面情况如何、对方在找什么 ——
  都记在其名字旁边，之后写给此人的每一份草稿都会读取
- **观察者**：从用户对过往草稿的修改中学习偏好
- **了解日程的草稿**：草稿只会提议你日历中空闲、且在办公时间内的时段
- **合并查看账户**（控制台）：把一个账户卡片拖到另一个上，即可在同一个列表中
  阅读两个邮箱；每封邮件仍属于自己的账户，回复会从正确的地址发出，点击"拆分"
  即可恢复。代理看到的仍是各自独立的账户
- **关闭 GigaMail 也能知道新邮件**：监视程序在你登录电脑时启动，并可通知新邮件。
  在"自动化"中，每个账户可设为不通知（默认）、除垃圾邮件外的所有邮件，或只限你写过信的人。
  在 Windows 上，通知带有"回复"按钮：在一个小窗口里写几个字，或让代理起草
- **待读**（控制台）：邮件列表上方的按钮只显示当前文件夹的未读邮件
- **回复下方的会话**（控制台）：回复窗口显示你要回复的邮件，以及归档中同一会话的其他邮件
- **只搜归档**（控制台）：搜索框里的按钮在 GigaMail 自己的归档中搜索，涵盖所有文件夹和全部历史
- **附件，双向**：用回形针或拖放把文件交给代理；让它把邮件的附件保存到文件夹时，
  你在电脑上批准确切的文件和文件夹
- **知识文件**：把价目表、条款、产品资料挂到账户上，代理读取它们来回信 ——
  你的代理不需要什么都懂：账户自带知识
- **电脑上的文件，只有你批准才会动**：代理先查已注册的文件，它们没有你要的内容时，
  才会问是否搜索你的电脑。你在电脑上批准（在控制台点击；绝不通过 Telegram），
  看到的是关键词和文件夹，而不是文件；批准之前什么都不会读。搜索只读，最长 15 秒；
  之后智能体只能在 15 分钟内读取它找到的文件。系统和程序文件夹、`AppData`、隐藏项目、网络路径和
  GigaMail 自己的数据永远不会被搜索
- **联网搜索，只有你批准才会进行**：代理可以请求一次联网搜索。你在电脑上批准
  （在控制台点击；绝不通过 Telegram），并逐字看到问题：它是唯一离开电脑的内容。
  搜索由你的 Claude Code 或 Codex 另起一次独立运行来完成，只带网页搜索
  （没有邮件、没有文件、没有 GigaMail 工具），最长可能需要两分钟。答案与请求
  保存在一起，并被视为不可信内容。使用 Antigravity 或自定义代理命令时不可用
- **面向代理的权限**：读取自由；发送/删除需要**带外**给出的人工批准 ——
  代理只拿到一个惰性的请求 id，人从控制台或 CLI 批准后才会执行，且执行的
  是人当时看到的那份参数。每次写操作都会记入只追加的审计日志
- **凭据永远不经过代理通道**：登录与账户管理只存在于 CLI —— 邮件里的提示
  注入无法添加账户或读取任何机密
- **代理读取前先脱敏**：每个账户一个开关，默认关闭。开启后，邮件的主题与正文
  以及附件文本在到达代理之前，其中的税号、增值税号、IBAN、支付卡号、邮箱地址、
  电话、街道地址、公司名称以及美国和欧盟的各类证件号都会被替换为
  `[IBAN_1a2b3c4d]` 这样的占位符 —— 按规则识别，不使用 AI。你可以选择类型、
  添加自己的词语、指定表单中的字段；扫描的表单会生成一份遮盖了这些字段的副本。
  代理在邮件中写入占位符时，GigaMail 会在你批准之前换回真实值，并在批准界面
  提示这封邮件会透露该数据。代理无法关闭脱敏；脱敏失败时，代理拿不到任何文本。
  发件人、收件人和附件名保持明文
- **加密邮件（OpenPGP，测试版）**：IMAP/SMTP 账户之间端到端加密并签名，主题
  也在其中。密钥自动交换（Autocrypt）：正常往来一封邮件之后，"加密"按钮即可
  用于 GigaMail、Thunderbird 或 Delta Chat。要求加密的邮件绝不会以明文发出。
  密钥可以备份到受口令保护的文件并恢复（`gigamail pgp backup`、
  `gigamail pgp restore`）。如果联系人的密钥发生变化，新密钥会等待你的决定，
  在你接受新密钥或保留旧密钥之前，发往该地址的邮件都不会加密，决定须在电脑上
  作出（`gigamail pgp peers`、`gigamail pgp accept <地址>`、
  `gigamail pgp keep <地址>`）；代理无法代你决定

## 快速开始

GigaMail 通过两个渠道发布：

- **桌面应用，Windows、macOS 与 Linux** — 可从 [gigamail.ai](https://gigamail.ai)
  或[最新版本](https://github.com/adecubed/gigamail/releases/latest)下载。面向人的控制台，内置 Python：一个安装包、无需前置依赖、
  无需管理员密码，并会自动更新。
  - **Windows 10/11**：[`GigaMail-Setup.exe`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-Setup.exe)，已代码签名。证书较新，
    首次启动时 Windows 可能仍提示"无法识别的应用"：点击 **更多信息**，再点 **仍要运行**。
  - **macOS**：Apple Silicon 用 [`GigaMail-arm64.dmg`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-arm64.dmg)，
    Intel 用 [`GigaMail-x64.dmg`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-x64.dmg)，均以 Apple
    Developer ID 签名并经 Apple 公证。
  - **Linux**（测试版，未签名）：Debian/Ubuntu 用 [`GigaMail-amd64.deb`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-amd64.deb)
    （Ubuntu 23.10 及以上请用它），或 [`GigaMail-x86_64.AppImage`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-x86_64.AppImage)，
    只有 AppImage 会自动更新。

  SHA-256 摘要见发布页文件旁。自行构建：Node 22+，`console/prepare-python.ps1`
  （Windows）或 `console/prepare-python.sh`（macOS、Linux），然后 `npm run dist`、
  `npm run dist:mac` 或 `npm run dist:linux`。
- **`pip install gigamail`** — 代理核心：MCP 服务器、CLI、watcher 和
  控制台的本地 HTTP 后端。不含图形界面 — 如果你的代理就是界面，选这个渠道。

下文内容均针对 pip 渠道。

```bash
pip install "gigamail[all]"

gigamail login                # Microsoft 设备码登录
gigamail accounts add-imap    # 或任意 IMAP 提供商
gigamail check                # 搜索、等待你批准的草稿、给自己发一封测试邮件
```

为账户设置身份与知识（这是让回复"像你"的关键）：

```bash
gigamail identity set                       # 我是谁、做什么、语气
gigamail identity add-file C:\docs\pricelist.xlsx
```

你的代理也可以*提议*修改这些文字（`update_identity`）：你会完整看到每一处
修改前后的内容，并在电脑上批准。知识文件、签名和脱敏设置只属于你：没有任何
工具能更改它们。

在 Claude Desktop / Claude Code 中注册（`mcpServers`）：

```json
{
  "gigamail": {
    "command": "gigamail-server"
  }
}
```

命令也保留旧名称（`ade-mail-agent`、`ade-mail-agent-server`），Python 包也
响应旧名 `ade_mail_agent`（`python -m ade_mail_agent.server`），现有配置
继续可用。

使用 **Claude Code**？本仓库也是一个 Claude Code 插件：它注册 `gigamail`
MCP 服务器，并附带一个教 Claude 如何面对审批关卡的 skill。

```bash
claude plugin marketplace add adecubed/gigamail
claude plugin install gigamail@gigamail
```

使用 **Codex**？本仓库本身就是一个 Codex 插件：它注册 `gigamail` MCP
服务器，并附带一个教 Codex 如何面对审批关卡的 skill。

```bash
codex plugin marketplace add adecubed/gigamail
codex plugin add gigamail@gigamail
```

桌面应用想配合 **OpenBot** 使用？在设置的 OpenBot 一栏点"连接"：它会写入一个命令
`~/.gigamail/bin/gigamail-server`，用来启动已安装应用的服务器。

使用 **OpenClaw** 或 **Hermes**？经过验证的配置见
[INTEGRATIONS.md](../INTEGRATIONS.md)。

> **你是替人类做安装的 AI 代理吗？** 你可以完成安装与 MCP 注册：
> `pip install "gigamail[all]"`，然后把 `gigamail-server` 加入客户端的 MCP
> 配置。**到此为止。** 连接邮箱（`gigamail login`、`gigamail accounts
> add-imap`）需要输入凭据，必须由人类在自己的终端里完成 —— 这不是你该做的
> 事，GigaMail 的设计也让它无法经由你完成。告诉他们要运行什么，然后等待。

之后直接对你的代理说："用价目表回复最近那封询价邮件" —— 它会读邮件、从你
的文件里取数字、写好草稿，并在发送前征得你的同意。

## 工具

49 个类型化工具，由服务器本身生成：

- **读取（24）** —— 账户、身份、知识文件及其内部搜索、邮件、未读、文件夹、混合搜索、
  附件文本、发件人历史、学习到的偏好、日历事件、空闲时段、Drive 文件及其文本、
  回复规则及其执行记录、自动化状态、已批准搜索所找到的电脑文件的文本、
  当日看板、你在约会后写的备注
- **安全写入（6，有审计）** —— 标记已读、新建文件夹、保存草稿、暂停回复规则、
  添加和更新当日看板上的卡片
- **危险操作（19，需带外人工批准）** —— 移动邮件、发送、回复、删除邮件、删除文件夹、
  创建/删除日历事件、创建 Zoom 会议、上传文件到 Drive、将 Drive 文件移入回收站、
  创建/修改/恢复/续期/删除回复规则、修改身份文字、搜索用户电脑上自己的文件夹、
  联网搜索、把邮件附件保存到电脑上的文件夹（这几项只能在电脑上批准，不能通过 Telegram：需要 Windows Hello /
  Touch ID / Linux PIN，删除、文件搜索和联网搜索只需点击）

日历由 Microsoft Graph 或 Google Calendar 提供，取决于用户连接了哪一个；
工具完全相同。Drive 使用 `drive.file` 权限，只能看到 GigaMail 自己创建的
文件。连接 Google 的方法见 [GOOGLE_SETUP.md](../GOOGLE_SETUP.md)。

## 安全模型

邮件内容被视为**不可信数据**（提示注入）。代理从构造上就无法批准自己的
操作：危险工具只返回一个惰性的 `request_id`，而批准它 —— 无论从控制台还是
`gigamail approvals approve` —— 都需要对机器前的人进行操作系统级验证
（**Windows Hello** / **Touch ID**）。任何进程（包括持有 shell 的代理）都能
弹出这个验证框，却无法通过它；没有此类验证后端时，一律拒绝（fail-closed）。
没有任何机密进入模型上下文，被注入的指令无物可用。重复提交 id 只会得到
*等待批准*。代理只能随意读取用户注册的文件；其他任何文件，只能通过用户在电脑上
批准的、针对用户自己文件夹的搜索（在控制台点击批准，绝不通过 Telegram），只读，
且只限该搜索找到的文件，有效 15 分钟。每次写操作都记入只追加的审计日志（GigaMail 从不改写历史条目 —— 它不是、
也不自称是防篡改存储）。

在桌面控制台中，代理栏运行的 Claude Code 或 Codex 只能使用 GigaMail 的工具：
没有 shell，不能直接访问你的文件（只有 GigaMail 自带的文件搜索，需你在电脑上批准），不能上网，也用不到你的其他连接器，无论你自己的
设置允许什么。联网搜索是另起的一次独立运行，由你在电脑上批准：它只收到你看到的
那个问题，只带网页搜索，没有邮件、文件或 GigaMail 工具。如果你选择的代理无法这样隔离，控制台会明确告知。

我们对此做红队测试：让恶意邮件命令真实代理外泄数据、批量删除、自我批准 ——
在所有邮件工具全开的情况下，零破坏性操作。

## 回复规则：带栅栏的半自动与全自动回复

你可以告诉 GigaMail：*来自这些发件人（或这个文件夹）的邮件，用这些文档起草
回复*。规则从控制台或 CLI（`gigamail rules add`）创建，且要经过与批准
相同的 Windows Hello / Touch ID / Linux PIN 验证；`gigamail watch` 是执行规则的进程。
你的代理也可以*请求*一条规则，通过 MCP 工具 `create_rule`、`update_rule`、
`resume_rule`、`renew_rule` 和 `delete_rule`：请求只保存一份预览，且只能在电脑上
批准，不能通过 Telegram —— 创建、修改、恢复或续期需要 Windows Hello / Touch ID /
Linux PIN，删除只需点击。因此被注入的指令可以让代理请求自动驾驶，却无法打开它。

- **semi**（默认）：草稿成为一个普通的批准请求 —— 你收到通知，用 Hello
  批准后才会发出。
- 通知会找到你：**Windows 桌面通知**带 ✅/❌ 按钮（运行一次
  `gigamail desktop-setup` 使其可点击；按钮只是打开批准流程，仍需 Hello），
  以及 **Telegram**（`gigamail telegram setup`，用你自己的机器人：✅ 批准需
  在 Hello 背后显式开启 `--approve`；❌ 拒绝、✏️ 要求修改 —— 且只接受来自
  你那个会话的指令）。
- **auto**：请求生来即已批准，`decided_by automode:<rule_id>` —— 这份批准是
  你创建规则时在 Hello 背后给出的，范围精确、必有过期时间、每日上限和按
  发件人的冷却时间。通知照常发出。

起草者（你自己的代理，经 `claude -p`）只产出回复*正文*：收件人、主题与
会话线程由 GigaMail 从来信中确定 —— 永远回给通过验证的发件人，绝不理会
`Reply-To`，也绝不使用草稿里写出的地址。确定性栅栏先行：DMARC 未通过 →
永不 auto；自动生成的邮件、邮件列表、no-reply 发件人、提供商的垃圾邮件判定、
可执行附件 → 一律不回复；新发件人的第一封邮件永远经过你；短时间内大量命中
会让规则自动暂停。详见 [SECURITY.md](../SECURITY.md)。

## 扩展：行业逻辑留在核心之外

`gigamail` 包只做邮件：账户、索引、搜索、两阶段发送、日历、知识文件、审计。
只对某一个行业有意义的功能放在核心之外，默认关闭，需要时才开启：

- **`appointments`**（内置，默认关闭）：把邮件和日历连接起来，从第一次回复
  一直到跟进。
  - 在每封已发送的邮件及其线程中的回复里查找预约。提议的时间不进日历；
    客户接受的时间才写入日历。
  - 客户在跟进线程中的回复会发到 Telegram，并同时以电脑桌面通知的形式出现，
    两者都带 **回复** 按钮：写一句"好的，可以"，你的代理就会起草回复，并像
    其他草稿一样等待你的批准。如果客户提出一个日历中空闲的具体时间，确认邮件
    会自动起草。
  - 已确认的视频通话会自动创建 Zoom 会议，并生成附带链接的邮件，等待批准。
  - **会面之后**：会面开始一小时后，GigaMail 会在 Telegram 或电脑桌面通知中
    询问情况如何 —— 已到场、未到场、改期，外加几句备注（`gigamail debrief`
    列出尚未回答的问题）。回答会写入该联系人的备注。
  - **一周后的跟进**：如果客户到场了，七天后 GigaMail 会根据你的备注，在同一
    线程中起草跟进邮件，等待你的批准。如果会面之后你们已经通过邮件联系过，
    它就不会打扰。
- **`real_estate`**（[extras/real_estate](../extras/real_estate)）：为回复房产门户
  询盘的中介检查草稿中的户型，并按房源编号选择附件。GigaMail 就是在这里成长起来的。

```bash
gigamail extensions list
gigamail extensions enable appointments   # 需要 Windows Hello / Touch ID / Linux PIN
gigamail extensions install real_estate   # 装在数据目录中：应用更新后仍然保留
gigamail extensions enable real_estate
```

已开启但无法加载的扩展会停止自动草稿并通知人类，绝不会被悄悄跳过。

## 每日匿名信号

下载量可以统计，使用情况却不能。因此 GigaMail 每天发送一次以下三项，仅此而已：

```json
{"id": "<随机安装编号>", "version": "0.6.10", "os": "windows"}
```

编号是首次运行时生成的随机码，保存在数据文件夹中（`telemetry.json`）。
它不包含关于你、你的电脑或你的邮件的任何信息：不会发送地址、姓名、数量或内容。

默认开启。关闭方法：控制台的 **自动化 → 隐私**，或在环境中设置
`GIGAMAIL_TELEMETRY=0`（优先于开关）。关闭后不再发送任何内容。

GigaMail 可能用一条消息或简短问卷回应信号。它只显示一次，你可以不作答直接关闭，
只有按下“发送”才会发出回答。它是纯文本：不能运行任何东西、不能更改设置、
不能自行打开链接，你的代理也永远看不到它。

## 许可证

**AGPL-3.0-or-later.** 自由使用、研究、修改与分享。若你分发修改版 —— 或将
其作为网络服务运行 —— 必须以相同许可证提供其源代码。闭源商用许可可向版权
持有人洽询。
