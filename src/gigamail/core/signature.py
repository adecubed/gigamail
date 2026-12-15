# GigaMail — mail for your AI agent
# Copyright (C) 2026 Adecubed
# Licensed under the GNU AGPL v3 or later. See LICENSE.
"""Per-account signature appended to every outgoing mail.

The signature is added when an approval request is BUILT, never when it
is executed: the preview the human approves already ends with it, and
the approved payload is sent unchanged. It is plain text set by the user
(console or CLI); no MCP tool can change it, so an agent cannot slip
text into every mail the user approves.

An empty signature (the default) adds nothing of the user's own.

Below it goes one line saying the mail was sent with GigaMail, as
mobile mail apps do ("Sent from Outlook for Android"): "Sent via
gigamail.ai", in English for every user, with the site's domain as plain
text so whoever reads it can find GigaMail (most mail apps turn the
domain into a link on their own). It is on by default and can be
switched off per account.

A mail that ends with the line also goes out with an HTML part
(`html_body`), where the line is a real link to the site, and the
outline of the GigaMail flower sits faint in the bottom-right corner
(unless switched off for the account: then the link goes alone). The
plain-text part stays exactly what the human approved; the HTML part is that same text, escaped, and adds
nothing but the link and the picture. A mail without the line is sent as
plain text only, as before.
"""
import html as _html
import re

from gigamail.core import accounts

# The video-call confirmation read an Italian key that nothing ever wrote;
# it is still honoured as a fallback so a value set by hand is not lost.
_LEGACY_KEY = "firma_account_{}"
_KEY = "signature_account_{}"
_SENT_VIA_KEY = "sent_via_account_{}"
_FLOWER_KEY = "sent_via_flower_account_{}"
SENT_VIA = "Sent via gigamail.ai"
# Every wording the line ever had: a body that already ends with one of
# them (a redraft, a draft signed by an earlier version) is not tagged
# twice.
_EVERY_LINE = (
    SENT_VIA,
    "Sent via GigaMail Desktop",
    "Inviato da GigaMail Desktop",
)
MAX_CHARS = 1000
SITE_URL = "https://gigamail.ai"
# Hosted on the site (docs/brand/mail-flower.png), not attached: the
# mail stays light and shows no extra attachment. A client that blocks
# remote pictures still shows the link.
FLOWER_URL = "https://gigamail.ai/brand/mail-flower.png"
# Runs on escaped text: a quote, now an entity, ends the address.
_URL_RE = re.compile(r"https?://(?:(?!&quot;|&#x27;)[^\s<>\"'])+")
_URL_TRAILING = ".,;:!?)]}'\""


def get(account_id) -> str:
    """The account's signature, "" when none is set or it cannot be read."""
    if account_id is None:
        return ""
    try:
        aid = int(account_id)
        value = accounts.get_setting(_KEY.format(aid), None)
        if value is None:
            value = accounts.get_setting(_LEGACY_KEY.format(aid), "")
    except Exception:
        return ""
    return str(value or "").strip()


def save(account_id: int, text: str) -> str:
    """Store the signature (trimmed, at most MAX_CHARS); "" removes it."""
    value = str(text or "").replace("\r\n", "\n").strip()
    if len(value) > MAX_CHARS:
        raise ValueError(f"Signature longer than {MAX_CHARS} characters")
    accounts.set_setting(_KEY.format(int(account_id)), value)
    return value


def sent_via_enabled(account_id) -> bool:
    """Whether mail from this account ends with the "Sent via
    gigamail.ai" line. On unless the user switched it off."""
    if account_id is None:
        return True
    try:
        value = accounts.get_setting(_SENT_VIA_KEY.format(int(account_id)), "1")
    except Exception:
        return True
    return str(value).strip() != "0"


def set_sent_via(account_id: int, enabled: bool) -> bool:
    accounts.set_setting(_SENT_VIA_KEY.format(int(account_id)), "1" if enabled else "0")
    return bool(enabled)


def flower_enabled(account_id) -> bool:
    """Whether the flower goes next to the "Sent via" link in mail from
    this account. On unless the user switched it off; it never goes
    without the line."""
    if account_id is None:
        return True
    try:
        value = accounts.get_setting(_FLOWER_KEY.format(int(account_id)), "1")
    except Exception:
        return True
    return str(value).strip() != "0"


def set_flower(account_id: int, enabled: bool) -> bool:
    accounts.set_setting(_FLOWER_KEY.format(int(account_id)), "1" if enabled else "0")
    return bool(enabled)


def sent_via_line() -> str:
    """The line, the same for every user."""
    return SENT_VIA


def apply(account_id, body: str) -> str:
    """`body` with the account's signature at the bottom, then the
    "Sent via gigamail.ai" line when it is on.

    Idempotent: a body that already ends with the signature or with the
    line (a redraft of a signed draft, a template that writes it itself)
    is not signed again, so nothing ever appears twice."""
    body = body or ""
    text = body.rstrip()
    if any(text.endswith(line) for line in _EVERY_LINE):
        return body
    sig = get(account_id)
    added = False
    if sig and not text.endswith(sig):
        text += "\n\n" + sig
        added = True
    if sent_via_enabled(account_id):
        text += "\n\n" + sent_via_line()
        added = True
    return text + "\n" if added else body


def _linkify(escaped_line: str) -> str:
    """Turn the http(s) addresses of an already escaped line into links,
    leaving closing punctuation outside the link."""
    def repl(m):
        url = m.group(0)
        tail = ""
        while url and url[-1] in _URL_TRAILING:
            tail = url[-1] + tail
            url = url[:-1]
        if not url:
            return m.group(0)
        return f'<a href="{url}">{url}</a>{tail}'
    return _URL_RE.sub(repl, escaped_line)


def _line_html(line: str) -> str:
    escaped = _html.escape(line, quote=True)
    # Leading spaces (indented quotes, lists) would collapse in HTML.
    stripped = escaped.lstrip(" ")
    indent = "&nbsp;" * (len(escaped) - len(stripped))
    return indent + _linkify(stripped)


def footer_html(flower: bool = True) -> str:
    """The "Sent via gigamail.ai" line as HTML: a link to the site, bottom
    left, and in the bottom-right corner the outline of the GigaMail
    flower, faint and cut by the edges, like a mark in the paper. With
    `flower` False, the link alone.

    The picture itself is cut and made faint (docs/brand/mail-flower.png):
    mail apps ignore background images, positioning and CSS opacity, a
    table cell aligned to the bottom right is what they all keep."""
    link = (f'<a href="{SITE_URL}" style="color:#8a8a8a;text-decoration:none">'
            f'{_html.escape(SENT_VIA)}</a>')
    if not flower:
        return ('<div style="margin-top:18px;font-size:12px;'
                f'font-family:Arial,Helvetica,sans-serif">{link}</div>')
    return (
        '<table role="presentation" width="100%" cellpadding="0" '
        'cellspacing="0" border="0" style="margin-top:18px;'
        'border-collapse:collapse"><tr>'
        '<td style="vertical-align:bottom;font-size:12px;'
        'font-family:Arial,Helvetica,sans-serif;padding:0 0 4px 0">'
        f'{link}</td>'
        '<td align="right" style="vertical-align:bottom;padding:0;'
        'width:120px;line-height:0;font-size:0">'
        f'<a href="{SITE_URL}"><img src="{FLOWER_URL}" width="120" '
        'height="120" alt="" style="display:block;border:0"></a>'
        '</td></tr></table>'
    )


def html_body(body: str, flower: bool = True):
    """The HTML part of a mail whose text ends with the "Sent via
    gigamail.ai" line, None for any other mail (sent as plain text only).

    The text above the line is the approved text, escaped line by line,
    with its web addresses made clickable: nothing is added or removed."""
    text = (body or "").rstrip()
    if not text.endswith(SENT_VIA):
        return None
    head = text[: -len(SENT_VIA)].rstrip()
    lines = head.replace("\r\n", "\n").split("\n") if head else []
    content = "<br>\n".join(_line_html(line) for line in lines)
    return (
        '<!DOCTYPE html><html><head><meta charset="utf-8"></head>'
        '<body><div style="font-family:Arial,Helvetica,sans-serif;'
        'font-size:14px;line-height:1.45">'
        f"{content}{footer_html(flower)}</div></body></html>"
    )
