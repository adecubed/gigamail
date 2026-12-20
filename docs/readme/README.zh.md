<div align="center">
  <img src="../brand/how-it-works.gif" alt="How Jo gives her agent GIGA powers on her mail, and keeps it safe" width="720" />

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
    <a href="#功能">功能</a> ·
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

## 功能

- **代理就在邮件里。** 在代理栏里随便问：它会阅读、搜索并写好回复。
- **没有你，什么都发不出去。** 发送、删除和移动都要等你批准：Windows Hello、Touch ID、Linux 上的 PIN，或 Telegram。
- **所有账户集中一处。** Microsoft 365 和 Outlook、Gmail 以及任何 IMAP 账户，并连接你的 Microsoft 或 Google 日历。
- **归档在你自己的电脑上。** 每封邮件和附件都保存在本地，可离线搜索，即使服务器上已删除也还在。
- **回复像你本人写的。** 每个账户都有自己的身份、价目表和文档；草稿只会提议你日历中空闲的时间。
- **回复规则。** 来自指定发件人的邮件会自动生成草稿或回复，带有效期和每日上限。
- **脱敏。** IBAN、税号、电话号码等在代理读取之前就被隐藏。
- **加密邮件**：OpenPGP（测试版），可与 Thunderbird 和 Delta Chat 互通。
- **免费，无广告。** 我们没有任何能看到你邮件的服务器。

[全部功能](../guide.zh.md)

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

<table>
  <tr>
    <th>仪表盘</th>
    <th>紧凑</th>
  </tr>
  <tr>
    <td width="78%">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="../shots/layout-dashboard-dark-zh.webp" />
        <img src="../shots/layout-dashboard-light-zh.webp" alt="仪表盘：每个账户一张卡片，显示未读数、今日已发送和最新邮件，以及即将到来的日程。" width="100%" />
      </picture>
    </td>
    <td width="22%">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="../shots/layout-compact-dark-zh.webp" />
        <img src="../shots/layout-compact-light-zh.webp" alt="紧凑模式：窄窗口中的按钮和邮件列表。" width="100%" />
      </picture>
    </td>
  </tr>
</table>

<p align="center"><strong>夜间主题</strong></p>
<p align="center"><img src="../shots/console-dark.webp" alt="夜间主题的控制台：收件箱、一封打开的邮件和代理栏。" width="100%" /></p>

## 账户

| 账户 | GigaMail 的连接方式 |
| --- | --- |
| Microsoft 365、Outlook | Microsoft Graph，用 Microsoft 登录；或 IMAP 和 SMTP 加应用专用密码 |
| Gmail、Google Workspace | IMAP 和 SMTP 加应用专用密码 |
| Aruba、Libero | IMAP 和 SMTP 加密码，服务器已预先填好 |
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

- [指南](../guide.zh.md)：全部功能、47 个工具、回复规则与扩展
- [SECURITY.md](../../SECURITY.md)：威胁模型以及如何报告问题
- [INTEGRATIONS.md](../../INTEGRATIONS.md)：OpenClaw、Hermes 等客户端
- [GOOGLE_SETUP.md](../../GOOGLE_SETUP.md)：连接 Google 日历和云端硬盘
- [REMOTE_SERVER.md](../../REMOTE_SERVER.md)：在服务器上运行 GigaMail
- [CHANGELOG.md](../../CHANGELOG.md)：更新内容

## 许可证

[AGPL-3.0-or-later](../../LICENSE)。闭源商用许可可向版权持有人洽询。
