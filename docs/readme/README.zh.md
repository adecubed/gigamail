<div align="center">
  <img src="../brand/gigamail-logo-256.png" alt="GigaMail" width="128" height="128" />

  <h1>GigaMail</h1>

  <p>
    <a href="../../README.md">English</a> ·
    <a href="README.it.md">Italiano</a> ·
    <strong>中文</strong>
  </p>

  <p><strong>你的代理，就在你的邮箱里。</strong></p>

  <p>
    一款适用于 Windows、macOS 和 Linux 的邮件应用，内置你的 AI 代理：Claude、Codex、OpenClaw、Hermes 或任何 MCP 客户端。<br />
    代理负责阅读、搜索和起草回复。未经你批准，任何邮件都不会发出；你的邮件始终留在你的电脑上。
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
  </p>

  <p>
    <a href="#功能">功能</a> ·
    <a href="#安装">安装</a> ·
    <a href="#连接你的代理">连接你的代理</a> ·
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

<p align="center"><strong>夜间主题</strong></p>
<p align="center"><img src="../shots/console-dark.webp" alt="夜间主题的控制台：收件箱、一封打开的邮件和代理栏。" width="100%" /></p>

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

<p align="center"><img src="../shots/how-it-works.webp" alt="工作方式：下载 GigaMail，选择你的代理，添加账户，然后在 GigaMail 或代理自己的控制台中提问。未经你确认，什么都不会发出。" width="100%" /></p>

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

## 隐私

- **邮件留在你的电脑上。** 索引、凭据、记忆和设置都保存在你的机器上。GigaMail 直接与你的邮件服务商通信。
- **代理永远拿不到钥匙。** 登录信息不在代理可触及的范围内，邮件中的提示注入无法添加账户或读取机密。
- **邮件是不可信输入。** 代理无法批准自己的操作：危险工具只返回一个请求 id，由电脑前的人来批准。
- **代理读取的邮件会发送给它的模型，** 并适用该服务商的政策。请据此选择代理，或开启脱敏。
- **每天一次匿名信号：** 一个随机 id、版本号和操作系统。可在 自动化 › 隐私 中关闭。[详情](../guide.zh.md#每日匿名信号)

[安全模型](../../SECURITY.md)

## 文档

- [指南](../guide.zh.md)：全部功能、47 个工具、回复规则与扩展
- [SECURITY.md](../../SECURITY.md)：威胁模型以及如何报告问题
- [INTEGRATIONS.md](../../INTEGRATIONS.md)：OpenClaw、Hermes 等客户端
- [GOOGLE_SETUP.md](../../GOOGLE_SETUP.md)：连接 Google 日历和云端硬盘
- [REMOTE_SERVER.md](../../REMOTE_SERVER.md)：在服务器上运行 GigaMail
- [CHANGELOG.md](../../CHANGELOG.md)：更新内容

## 许可证

[AGPL-3.0-or-later](../../LICENSE)。闭源商用许可可向版权持有人洽询。
