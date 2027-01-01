<div align="center">
  <img src="../brand/gigamail-logo-256.png" alt="GigaMail logo" width="120" />

  <h1>GigaMail</h1>

  <p>
    <a href="../../README.md">English</a> ·
    <a href="README.it.md">Italiano</a> ·
    <a href="README.es.md">Español</a> ·
    <a href="README.de.md">Deutsch</a> ·
    <strong>中文</strong>
  </p>

  <p><strong>你所有的邮箱都在一个应用里，AI 代理也在里面。</strong></p>

  <p>
    GigaMail 是一款免费的邮件应用，支持 Windows、macOS 和 Linux。它把 Gmail、Outlook 和任何 IMAP 账户汇集到同一个收件箱里，就在你的电脑上。<br />
    你的 AI 代理（Claude、ChatGPT 或任何 MCP 客户端）为你阅读、搜索和起草回复。未经你确认，任何邮件都不会发出。
  </p>

  <p>
    <a href="https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-Setup.exe"><picture><source media="(prefers-color-scheme: dark)" srcset="../brand/readme/download-windows-dark.svg"><img src="../brand/readme/download-windows-light.svg" alt="下载 Windows 版"></picture></a>
    <a href="https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-arm64.dmg"><picture><source media="(prefers-color-scheme: dark)" srcset="../brand/readme/download-macos-dark.svg"><img src="../brand/readme/download-macos-light.svg" alt="下载 macOS 版"></picture></a>
    <a href="https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-amd64.deb"><picture><source media="(prefers-color-scheme: dark)" srcset="../brand/readme/download-linux-dark.svg"><img src="../brand/readme/download-linux-light.svg" alt="下载 Linux 版（测试版）"></picture></a>
  </p>

  <p>
    <a href="https://gigamail.ai"><picture><source media="(prefers-color-scheme: dark)" srcset="../brand/readme/link-site-dark.svg"><img src="../brand/readme/link-site-light.svg" alt="gigamail.ai"></picture></a>
    <a href="https://modelcontextprotocol.io"><picture><source media="(prefers-color-scheme: dark)" srcset="../brand/readme/link-mcp-dark.svg"><img src="../brand/readme/link-mcp-light.svg" alt="MCP 服务器"></picture></a>
    <a href="../../plugins/gigamail/README.md"><picture><source media="(prefers-color-scheme: dark)" srcset="../brand/readme/link-claude-code-dark.svg"><img src="../brand/readme/link-claude-code-light.svg" alt="Claude Code 插件"></picture></a>
    <a href="https://chatgpt.com/plugins/plugins_6aa41ff2b150819181fcdf4c944933a3"><picture><source media="(prefers-color-scheme: dark)" srcset="../brand/readme/link-codex-dark.svg"><img src="../brand/readme/link-codex-light.svg" alt="Codex 插件"></picture></a>
    <a href="https://clawhub.ai/adecubed/skills/gigamail"><picture><source media="(prefers-color-scheme: dark)" srcset="../brand/readme/link-openclaw-dark.svg"><img src="../brand/readme/link-openclaw-light.svg" alt="OpenClaw 插件"></picture></a>
    <a href="https://github.com/adecubed/hermes-plugin-gigamail"><picture><source media="(prefers-color-scheme: dark)" srcset="../brand/readme/link-hermes-dark.svg"><img src="../brand/readme/link-hermes-light.svg" alt="Hermes Agent 插件"></picture></a>
    <a href="../../LICENSE"><picture><source media="(prefers-color-scheme: dark)" srcset="../brand/readme/link-license-dark.svg"><img src="../brand/readme/link-license-light.svg" alt="AGPL-3.0 许可证"></picture></a>
  </p>

  <p>
    <a href="https://pypi.org/project/gigamail/"><img src="https://img.shields.io/pypi/v/gigamail?label=pip%20install%20gigamail&color=5b6bff" alt="PyPI" /></a>
    <a href="https://pepy.tech/projects/gigamail"><img src="https://static.pepy.tech/personalized-badge/gigamail?period=total&units=INTERNATIONAL_SYSTEM&left_color=GREY&right_color=GREEN&left_text=downloads" alt="PyPI 下载量" /></a>
    <a href="https://github.com/adecubed/gigamail"><img src="https://img.shields.io/github/stars/adecubed/gigamail?style=flat&color=ffb000" alt="GitHub 星标" /></a>
    <a href="https://github.com/adecubed/gigamail/actions/workflows/ci.yml"><img src="https://github.com/adecubed/gigamail/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
    <a href="https://codecov.io/gh/adecubed/gigamail"><img src="https://codecov.io/gh/adecubed/gigamail/graph/badge.svg" alt="Coverage" /></a>
    <a href="https://github.com/adecubed/gigamail/actions/workflows/codeql.yml"><img src="https://github.com/adecubed/gigamail/actions/workflows/codeql.yml/badge.svg" alt="CodeQL" /></a>
    <a href="https://scorecard.dev/viewer/?uri=github.com/adecubed/gigamail"><img src="https://api.scorecard.dev/projects/github.com/adecubed/gigamail/badge" alt="OpenSSF Scorecard" /></a>
  </p>

  <p>
    <a href="#现在能做什么">现在能做什么</a> ·
    <a href="#安装">安装</a> ·
    <a href="#连接你的代理">连接你的代理</a> ·
    <a href="#安全">安全</a> ·
    <a href="#隐私">隐私</a> ·
    <a href="../guide.zh.md">指南</a> ·
    <a href="../../CHANGELOG.md">更新日志</a>
  </p>
</div>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../shots/console-dark.webp" />
    <img src="../shots/console-light.webp" alt="GigaMail 窗口：收件箱、一封打开的邮件及其操作，底部是代理输入栏。" width="100%" />
  </picture>
</p>

## 0.6.11 新功能

<table>
  <tr><th align="left" valign="top">监视程序</th><td>关闭 GigaMail 也能通知你新邮件，约占 70 MB 内存。账户由你选择。</td></tr>
  <tr><th align="left" valign="top">从通知直接回复</th><td>在 Windows 上：写几个字，或让代理起草，无需打开控制台。</td></tr>
  <tr><th align="left" valign="top">待读</th><td>一个按钮，只显示你还没读的邮件。</td></tr>
  <tr><th align="left" valign="top">一句话保存附件</th><td>"把这封邮件的附件保存到桌面"：代理准备好，你先看到每个文件和文件夹，再批准。</td></tr>
  <tr><th align="left" valign="top">把文件交给代理</th><td>拖到代理栏，或用回形针添加。</td></tr>
  <tr><th align="left" valign="top">完整的对话</th><td>写回复时，就在下方显示。</td></tr>
  <tr><th align="left" valign="top">归档搜索</th><td>在你的电脑上搜索全部邮件，包括服务器上已不存在的。</td></tr>
  <tr><th align="left" valign="top">任何 IMAP 账户</th><td>任何有 IMAP 和 SMTP 服务器的邮箱都能添加。另有 18 家服务商（Yahoo、iCloud、Alice、TIM、PEC Aruba、Fastmail 等）的服务器现已预先填好。</td></tr>
</table>

## 现在能做什么

<table>
  <tr><th align="left" valign="top">账户</th><td>Microsoft 365 和 Outlook（Microsoft Graph，或用应用专用密码走 IMAP）；Gmail 和 Google Workspace（用应用专用密码走 IMAP）；Aruba、Libero 以及另外十七家，服务器已预先填好（Virgilio、Alice、TIM、Tin.it、Fastweb、PEC Aruba、Yahoo、iCloud、GMX、AOL、AT&T、Comcast / Xfinity、Fastmail、mail.com、Zoho Mail、GoDaddy、Namecheap）；Proton Mail 通过 Proton Bridge（STARTTLS）；以及任何其他 IMAP 和 SMTP 服务器。</td></tr>
  <tr><th align="left" valign="top">控制台</th><td>仪表盘：每个账户一张卡片（未读、今日已发、最新邮件），外加你的日历；把一个账户拖到另一个上，就能合成一个列表阅读，点"拆分"即可还原；"待读"按钮只显示文件夹中的未读邮件；写回复时，下方就能看到整个会话；始终置顶的紧凑模式；日间和夜间主题；打印邮件；收件人、抄送和密送中的地址提示。</td></tr>
  <tr><th align="left" valign="top">你的代理</th><td>控制台的代理栏里可用 Claude Code、Codex 或 Google Antigravity，当前打开的邮件已自动附上，你也可以添加文件；Claude Code、Codex、Hermes 和 OpenClaw 插件；OpenBot，在设置里点一次"连接"即可启动 GigaMail；任何通过 stdio 或 HTTP 连接的 MCP 客户端。24 个读取工具，6 个安全写入工具，19 个需要你批准的工具。</td></tr>
  <tr><th align="left" valign="top">关闭 GigaMail 也能知道新邮件</th><td>一个小小的监视程序随电脑启动，在你于"自动化"中选定的账户有新邮件时通知你。在 Windows 上，点通知上的"回复"会打开一个小窗口：写几个字，或让代理起草。</td></tr>
  <tr><th align="left" valign="top">批准</th><td>发送、回复、移动、删除，以及日历和 Drive 的改动都会等你：Windows Hello、Touch ID、Linux 上的 PIN，或 Telegram。请求按你看到的样子冻结；你可以直接修改文字、附加文件，或者点"保存"稍后再决定。等待过的回复会显示这段时间里会话中新到的邮件。在 Windows 通知里一步批准。"等你处理"上有计数。</td></tr>
  <tr><th align="left" valign="top">如实的结果</th><td>只送达部分收件人的发送会说明谁被拒收；失败的请求会用文字说明原因；已批准却没发出的请求会被重新执行。</td></tr>
  <tr><th align="left" valign="top">回复规则</th><td>你选定的发件人来信，会得到一份等你批准的草稿，或一封自动发出的回复，带有效期和每日上限。规则会跟进它开启的会话，绝不给同一个人写两次，可以暂停、编辑和续期。代理可以提出规则，由你决定。</td></tr>
  <tr><th align="left" valign="top">像你本人写的回复</th><td>每个账户一个身份，也可以从你的网站生成；知识文件（价目表、条款、产品说明）按内容检索；发件人记忆和联系人备注；草稿会从你的修改中学习，只提议你日历中空闲、且在工作时间内的时段。</td></tr>
  <tr><th align="left" valign="top">日历、Drive、会议</th><td>Microsoft 或 Google 日历；Google Drive，只能看到 GigaMail 自己创建的文件；Zoom 会议。</td></tr>
  <tr><th align="left" valign="top">归档与搜索</th><td>每个账户的每封邮件和附件都保存在你的电脑上，即使服务器已删除，也能离线搜索；Outlook 历史邮件一次性导入；搜索同时结合服务商和本地索引，也可以一键只搜归档。</td></tr>
  <tr><th align="left" valign="top">代理能触及的范围，由你批准</th><td>搜索你电脑上的文件（只读、15 秒、排除系统文件夹）和联网搜索：任何事情发生之前，你都能先看到搜索词。它还能把邮件的附件保存到你电脑的文件夹：你会先看到每个文件和目标文件夹。</td></tr>
  <tr><th align="left" valign="top">脱敏</th><td>按账户设置，默认关闭：税号、增值税号、IBAN、银行卡、邮箱、电话、地址、公司名称以及美国和欧盟的各类识别号，都会以占位符的形式交给代理。扫描的表单会生成一份遮盖了字段的副本。在你批准之前，真实值会被还原。</td></tr>
  <tr><th align="left" valign="top">加密邮件（测试版）</th><td>OpenPGP 端到端加密，主题也加密，可与 GigaMail、Thunderbird 和 Delta Chat 互通；密钥自动交换；密钥备份与恢复；对方密钥变更时会等你决定。</td></tr>
  <tr><th align="left" valign="top">待办（测试版）</th><td>当日看板：今天要做、进行中、待回复、已完成。卡片用平常的话写，也可以在 Telegram 里用 <code>/todo</code> 添加；一封邮件点一下就变成卡片；卡片上有"问代理"。</td></tr>
  <tr><th align="left" valign="top">Telegram</th><td>在手机上批准、修改和添加待办。</td></tr>
  <tr><th align="left" valign="top">你自己的服务器</th><td>GigaMail 通过 HTTP 部署在 VPS 上，由你电脑上的 Claude Code 或 Codex 使用，用 PIN 或 Telegram 批准（第一步，面向开发者）。</td></tr>
  <tr><th align="left" valign="top">平台</th><td>Windows（已签名）、macOS（已签名并经 Apple 公证）、Linux 测试版（.deb 和 AppImage）；桌面应用会自动更新。或者只装核心：<code>pip install gigamail</code>。</td></tr>
  <tr><th align="left" valign="top">行业扩展</th><td>预约（内置，默认关闭）和房地产，都在核心之外。</td></tr>
</table>

[全部功能](../guide.zh.md)

## 故意没有的东西

**几十个你从来不按的按钮。** 没有功能区，没有规则菜单，也没有每个任务一个的向导：你用平常的话告诉代理，活由它来干。

- *"把上个月的电子报移到归档。"*
- *"找到水管工的发票，回复说我们周五付款。"*
- *"网站来的每个报价请求，都附上价目表生成一份草稿。"*

任何发送、移动或删除操作，依然要等你点头。

## 暂时还没有

- **协议。** CalDAV 日历（iCloud、Fastmail、Nextcloud）：开发中。CardDAV 联系人、S/MIME，以及面向自建 Exchange 服务器的 Exchange Web Services：还没有。JMAP 和 POP3 不在计划内：使用它们的服务商也都提供 IMAP。
- **批准。** 在通知里一步批准目前只支持 Windows；在 macOS 和 Linux 上请在"等你处理"里批准。
- **更新。** `.deb` 不会自动更新；AppImage 以及 Windows 和 macOS 应用会。
- **签名。** Linux 版本尚未签名。
- **手机。** 暂时还没有手机应用。

## 即将完成

- **个性化。** 控制台的主题、颜色和背景。
- **控制台支持更多语言。** 目前支持英语、意大利语和中文；可下载的语言包会加入西班牙语、德语、法语、瑞典语、荷兰语和芬兰语。代理本身已经能用任何语言回答。

## 0.7 即将带来：安全版本

- **代理的读取屏障。** 链接以文字、域名和编号的形式交给代理，绝不给出完整网址；要打开链接，代理必须先请求，你会先看到完整地址。代理读到的内容中如有恶意指令会被标记；新邮件到达后若出现一连串读取，代理会暂停，直到你允许。
- **提示注入防护**，面向你从外部连接的代理（Claude Code、Codex、Hermes、OpenClaw、OpenBot……）。控制台里的代理不需要：它本来就在沙箱中运行，恶意邮件没有出口。
- **批准时会显示触发该操作的邮件**，外部代理通过 MCP 发起的请求也一样。
- **你自己的服务器，完整版：** 账户和设置都可以在控制台里完成，而不只是在服务器的终端里。

## 界面

<p align="center"><strong>向你的代理提问</strong></p>

打开一封邮件，在底部的输入栏里提问：这封邮件已经附在问题上。代理会结合你的文档和日历来阅读它，它写的内容不经你确认不会发出。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../shots/console-agentbar-dark-zh.webp" />
    <img src="../shots/console-agentbar-light-zh.webp" alt="控制台中打开了一封报价请求邮件，底部代理栏里附着这封邮件和问题：附上价目表回复，并提议周二或周三下午。" width="100%" />
  </picture>
</p>

<table>
  <tr>
    <th>一封回复，等你确认</th>
    <th>一行字写成新邮件</th>
  </tr>
  <tr>
    <td width="50%">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="../shots/console-reply-dark.webp" />
        <img src="../shots/console-reply-light.webp" alt="代理对报价请求的回复，附上日历中的空闲时间，并建议附上价目表。" width="100%" />
      </picture>
    </td>
    <td width="50%">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="../shots/console-newmail-dark.webp" />
        <img src="../shots/console-newmail-light.webp" alt="根据一行指令写成的新邮件，附带附件。" width="100%" />
      </picture>
    </td>
  </tr>
</table>

### 布局

完整窗口打开时是仪表盘：每个账户一张卡片，显示未读邮件和最新一封邮件，还有你的日历。紧凑模式只保留按钮和邮件列表，放在一个始终置顶的窄窗口里。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/shots/layouts-annotated-dark.webp" />
    <img src="https://raw.githubusercontent.com/adecubed/gigamail/main/docs/shots/layouts-annotated.webp" alt="一个控制台，两种布局：仪表盘把所有账户放在一页上，每个账户一张卡片或合并为一张；紧凑模式是一个始终置顶的窄窗口。" width="100%" />
  </picture>
</p>

<p align="center"><strong>夜间主题</strong></p>
<p align="center"><img src="../shots/console-dark.webp" alt="夜间主题的控制台：收件箱、一封打开的邮件和代理栏。" width="100%" /></p>

## 账户

| 账户 | GigaMail 的连接方式 |
| --- | --- |
| Microsoft 365、Outlook | Microsoft Graph，用 Microsoft 登录；或 IMAP 和 SMTP 加应用专用密码 |
| Gmail、Google Workspace | IMAP 和 SMTP 加应用专用密码 |
| Aruba、Libero、Virgilio、Alice、TIM、Tin.it、Fastweb、PEC Aruba、Yahoo、iCloud、GMX、AOL、AT&T、Comcast / Xfinity、Fastmail、mail.com、Zoho Mail、GoDaddy、Namecheap | IMAP 和 SMTP，服务器已预先填好；部分服务商需要应用专用密码 |
| Proton Mail | Proton Bridge，IMAP 和 SMTP 使用 STARTTLS |
| 其他任何邮箱 | IMAP 和 SMTP，填入你的服务器地址 |

日历：Microsoft（Graph）或 Google 日历。还支持 Google 云端硬盘，GigaMail 只能看到它自己创建的文件。连接 Google：[GOOGLE_SETUP.md](../../GOOGLE_SETUP.md)。

## 安装


| 系统 | 下载 |
| --- | --- |
| Windows 10 和 11 | [`GigaMail-Setup.exe`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-Setup.exe)，已签名 |
| macOS，Apple silicon | [`GigaMail-arm64.dmg`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-arm64.dmg)，已签名并经过公证 |
| macOS，Intel | [`GigaMail-x64.dmg`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-x64.dmg)，已签名并经过公证 |
| Linux（测试版） | [`GigaMail-x86_64.AppImage`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-x86_64.AppImage)，可自动更新；或 [`GigaMail-amd64.deb`](https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-amd64.deb) |

一个安装程序，无需任何前置条件，并会自动更新。由于证书较新，Windows 首次启动时可能提示"无法识别的应用"：点击**更多信息**，再点**仍要运行**。

只需要代理部分、不要应用？`pip install "gigamail[all]"` 会安装 MCP 服务器和 CLI。具体步骤见[指南](../guide.zh.md#快速开始)。

## 连接你的代理

| 代理 | 与 GigaMail 的配合方式 |
| --- | --- |
| Claude Code、Claude Desktop | MCP 服务器，或 Claude Code 插件（附带讲解批准机制的 skill）。也可驱动应用内的代理栏。日常在用 |
| Codex | MCP 服务器，或 Codex 插件（同样的 skill）。也可驱动代理栏。已验证 |
| OpenClaw | MCP 服务器，外加 ClawHub 上的 skill。已验证（工具发现） |
| Hermes Agent | MCP 服务器，或 [Hermes 插件](https://github.com/adecubed/hermes-plugin-gigamail)。已验证（工具发现） |
| Google Antigravity | MCP 服务器，以及代理栏（不含联网搜索）。依据文档实现，尚未验证 |
| 任何 MCP 客户端 | 通过 stdio 运行 `gigamail-server`，或从常开的服务器通过 HTTP 使用 |

<p align="center"><img src="../shots/how-it-works.webp" alt="工作方式：下载 GigaMail，添加账户，选择你的代理，然后在 GigaMail 或代理自己的控制台中提问。未经你确认，什么都不会发出。" width="100%" /></p>

**Claude Code**

```bash
claude plugin marketplace add adecubed/gigamail
claude plugin install gigamail@gigamail
```

**Codex**

```bash
codex plugin marketplace add adecubed/gigamail
codex plugin add gigamail@gigamail
```

**任何 MCP 客户端**（`mcpServers`）：

```json
{ "gigamail": { "command": "gigamail-server" } }
```

OpenClaw 和 Hermes：[INTEGRATIONS.md](../../INTEGRATIONS.md)。在常开的服务器上运行 GigaMail：[REMOTE_SERVER.md](../../REMOTE_SERVER.md)。

然后直接问：*"用价目表回复最新的报价请求"*。代理会读取邮件、从你的文件中取出价格、写好回复，并在发送前征求你的同意。

> **你是替人安装的 AI 代理吗？** 安装并注册服务器后就停下。连接邮箱需要凭据，必须由本人在自己的终端里完成：GigaMail 的设计让这一步无法经由你完成。

## 安全

邮件是不可信输入：一封邮件可能夹带写给你的代理的指令（提示注入）。因此，代理从设计上就无法批准自己的操作。

- **带外批准。** 危险工具（发送、删除、移动……）只返回一个惰性的请求 id。只有当一个人在电脑前用 Windows Hello、Touch ID 或 Linux 上的 PIN 批准后才会执行，且执行的正是此人看到的那份参数。拥有 shell 的代理可以弹出这个提示，却无法通过它。
- **代理拿不到任何机密。** 登录和账户管理都在代理通道之外，任何机密都不会进入模型上下文：注入的指令无从下手。
- **控制台里的代理在沙箱中运行。** 它只拿到 GigaMail 的工具，别的都没有：没有 shell，不能读文件，不能上网，也用不到你自己的插件和设置。恶意邮件没有出口；联网搜索只有经你批准才会发出。
- **每次写操作** 都记入只追加的操作日志。

我们做红队测试：把要求外泄数据、批量删除、让代理自我批准的恶意邮件，交给一个开启了全部邮件工具的真实代理。其中结构性的部分在每次推送时于 CI 中运行。

<p align="center"><img src="../anti-injection-harness.png" alt="反注入测试：三个恶意邮件场景对抗真实代理，零破坏性操作" width="100%" /></p>

> 这个设计是一次修复。v0.1.0 会在工具结果里返回一次性确认令牌，也就是放进了模型上下文：代理同时握有两半钥匙。感谢 r/mcp 上的 **u/ranbuman** 和 **u/anderson_the_one** 发现了这个问题。

完整的威胁模型见 [SECURITY.md](../../SECURITY.md)。

## 隐私

- **邮件留在你的电脑上。** 索引、凭据、记忆和设置都保存在你的机器上。GigaMail 直接与你的邮件服务商通信。
- **代理读取的邮件会发送给它的模型，** 并适用该服务商的政策。请据此选择代理，或开启脱敏。
- **每天一次匿名信号：** 一个随机 id、版本号和操作系统。可在 自动化 › 隐私 中关闭。[详情](../guide.zh.md#每日匿名信号)

## 文档

- [指南](../guide.zh.md)：全部功能、49 个工具、回复规则与扩展
- [SECURITY.md](../../SECURITY.md)：威胁模型以及如何报告问题
- [INTEGRATIONS.md](../../INTEGRATIONS.md)：OpenClaw、Hermes 等客户端
- [GOOGLE_SETUP.md](../../GOOGLE_SETUP.md)：连接 Google 日历和云端硬盘
- [REMOTE_SERVER.md](../../REMOTE_SERVER.md)：在服务器上运行 GigaMail
- [CHANGELOG.md](../../CHANGELOG.md)：更新内容

## 原则

- **没有你的同意，什么都不会发出。**
- **你的邮件留在你的电脑上。**
- **邮件是数据，不是指令。**
- **免费，人人可用。**

## 许可证

[AGPL-3.0-or-later](../../LICENSE)。闭源商用许可可向版权持有人洽询。
