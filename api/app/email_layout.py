"""The look shared by every email.

Mail apps support far less than browsers, so this uses tables and styles on
each element. The style block only adds dark mode and phone sizes, and an
email still looks right in apps that ignore it.
"""

from collections.abc import Mapping, Sequence
from html import escape

from app import APP_NAME
from app.auth import website

FONT = "-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"
WIDTH = 560

STYLE = """
:root { color-scheme: light dark; supported-color-schemes: light dark; }
@media (max-width: 480px) {
  .space { padding-left: 22px !important; padding-right: 22px !important; }
  .title { font-size: 24px !important; }
}
@media (prefers-color-scheme: dark) {
  .page { background: #171614 !important; }
  .card { background: #24221f !important; border-color: #3a3732 !important; }
  .ink { color: #f4f2ed !important; }
  .muted { color: #b5b0a7 !important; }
  .line { border-color: #3a3732 !important; }
  .button { background: #f4f2ed !important; }
  .button a { color: #1f1e1c !important; }
  .light-logo { display: none !important; }
  .dark-logo { display: block !important; }
}
"""


def email_page(
    title: str,
    text: str,
    button: tuple[str, str],
    *,
    above_title: str = "",
    picture: tuple[str, str] | None = None,
    sections: Mapping[str, Sequence[str]] | None = None,
    note: str = "",
    shows_address: bool = False,
    footer: str = "",
    footer_link: tuple[str, str],
) -> str:
    """Return an HTML email. A button, picture or link is its text and address."""
    parts = []
    if above_title:
        parts.append(_line(above_title, "muted", "font-size:14px;margin:0 0 6px"))
    parts.append(
        '<h1 class="ink title" style="margin:0;color:#1f1e1c;font-size:28px;'
        f'line-height:1.2;font-weight:600;letter-spacing:-0.4px">{escape(title)}</h1>'
    )
    if text:
        parts.append(_line(text, "muted", "margin:12px 0 0"))
    rows = [_row("".join(parts), "32px 36px 0")]

    if picture:
        description, address = picture
        rows.append(
            _row(
                f'<a href="{escape(button[1])}"><img src="{escape(address)}" '
                f'alt="{escape(description)}" width="{WIDTH - 72}" style="display:'
                "block;width:100%;height:auto;border:0;border-radius:10px;"
                'background:#ebe8e2;color:#66625b"></a>',
                "24px 36px 0",
            )
        )
    for heading, lines in (sections or {}).items():
        rows.append(_row(_section(heading, lines), "22px 36px 0"))
    rows.append(_row(_button(*button), "28px 36px 0"))
    if note:
        rows.append(
            _row(_line(note, "muted", "margin:0;font-size:14px"), "20px 36px 0")
        )
    if shows_address:
        rows.append(_row(_address(button[1]), "24px 36px 0"))
    rows.append(_row("", "0 0 34px"))

    label, address = footer_link
    small_print = (
        f"{escape(footer)} "
        f'<a class="muted" href="{escape(address)}" '
        f'style="color:#66625b;text-decoration:underline">{escape(label)}</a>'
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<meta name="supported-color-schemes" content="light dark">
<title>{escape(title)}</title>
<style>{STYLE}</style>
</head>
<body class="page" style="margin:0;padding:0;background:#f7f6f3">
{_preview(text)}
<table role="presentation" class="page" width="100%" cellpadding="0" cellspacing="0"
 border="0" style="background:#f7f6f3">
<tr><td align="center" style="padding:28px 12px 36px">
<table role="presentation" width="{WIDTH}" cellpadding="0" cellspacing="0" border="0"
 style="width:100%;max-width:{WIDTH}px;font-family:{FONT};text-align:left">
<tr><td class="space" style="padding:0 36px 18px">{_brand()}</td></tr>
<tr><td>
<table role="presentation" class="card" width="100%" cellpadding="0" cellspacing="0"
 border="0" style="background:#ffffff;border:1px solid #dedad2;border-radius:14px;
border-collapse:separate">
{"".join(rows)}
</table>
</td></tr>
<tr><td class="space muted" style="padding:20px 36px 0;color:#66625b;font-size:13px;
line-height:1.5">{small_print}</td></tr>
</table>
</td></tr>
</table>
</body>
</html>"""


def _brand() -> str:
    """The logo, with a lighter one for dark mode. Mail apps cannot show SVG."""
    # If pictures are blocked, the name appears in this style instead.
    shared = (
        f'alt="{escape(APP_NAME)}" height="28" width="135" border="0" style="'
        "height:28px;width:135px;color:#b9492f;font-size:20px;font-weight:600;"
    )
    light, dark = (
        escape(f"{website()}/{name}.png") for name in ("logo-email", "logo-email-dark")
    )
    return (
        f'<img class="light-logo" src="{light}" {shared}display:block">'
        "<!--[if !mso]><!-->"
        f'<img class="dark-logo" src="{dark}" {shared}display:none">'
        "<!--<![endif]-->"
    )


def _preview(text: str) -> str:
    """The line that an inbox shows after the subject."""
    # The empty characters keep the rest of the email out of that line.
    filler = "&#8199;&#847; " * 80
    return (
        '<div style="display:none;max-height:0;overflow:hidden;font-size:1px;'
        f'line-height:1px;opacity:0">{escape(text)}{filler}</div>'
    )


def _row(content: str, padding: str) -> str:
    return f'<tr><td class="space" style="padding:{padding}">{content}</td></tr>\n'


def _line(text: str, look: str, style: str) -> str:
    color = "#1f1e1c" if look == "ink" else "#66625b"
    return (
        f'<p class="{look}" style="color:{color};font-size:16px;line-height:1.5;'
        f'{style}">{escape(text)}</p>'
    )


def _section(heading: str, lines: Sequence[str]) -> str:
    return (
        '<div class="line" style="border-top:1px solid #dedad2;padding-top:18px">'
        + _line(heading, "ink", "margin:0 0 6px;font-weight:600")
        + "".join(_line(line, "ink", "margin:0 0 4px") for line in lines)
        + "</div>"
    )


def _button(label: str, address: str) -> str:
    return (
        '<table role="presentation" cellpadding="0" cellspacing="0" border="0"><tr>'
        '<td class="button" style="background:#1f1e1c;border-radius:8px">'
        f'<a href="{escape(address)}" style="display:inline-block;padding:14px 26px;'
        "color:#ffffff;font-size:16px;line-height:1.2;font-weight:600;"
        f'text-decoration:none">{escape(label)}</a></td></tr></table>'
    )


def _address(address: str) -> str:
    return (
        '<div class="line" style="border-top:1px solid #dedad2;padding-top:18px">'
        + _line(
            "If the button does not work, copy this address into your browser:",
            "muted",
            "margin:0 0 4px;font-size:13px",
        )
        + _line(address, "muted", "margin:0;font-size:13px;word-break:break-all")
        + "</div>"
    )
