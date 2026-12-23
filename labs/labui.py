"""labui — formatted notebook output for the labs.

Small helpers that render results as styled cards, tables and routes instead of
plain print() text:

    card(title, body, kind)      a coloured box (text, Markdown, dict or list body)
    table(rows, headers, kind)   a styled table (list of dicts or list of lists)
    route(steps, title)          an execution path drawn as pills joined by arrows
    note(text, kind)             a compact one-line status message
    badge(ok)                    an inline PASS / FAIL chip (use inside table cells)
    attack(name, attempt, ...)   a red "deliberate attack" panel showing whether the defence held
    fault(name, detail)          a red "injected failure" banner for simulated outages

kind is one of: info, success, warn, error, data, neutral.
Text is HTML-escaped, so model output containing <, > or & is shown as-is.
Colours are set explicitly so the boxes stay readable in light and dark themes.
"""
import html as _html
from IPython.display import display, HTML

KINDS = {               # background, accent, icon
    "info":    ("#e3f2fd", "#1565c0", "🔷"),
    "success": ("#e8f5e9", "#2e7d32", "✅"),
    "warn":    ("#fff8e1", "#b26a00", "⚠️"),
    "error":   ("#ffebee", "#c62828", "⛔"),
    "data":    ("#f3e5f5", "#7b1fa2", "📊"),
    "neutral": ("#f5f5f5", "#616161", "•"),
}
TEXT = "#1f2937"
FONT = "font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;"
# Jupyter themes style tables (striped / hover rows, dark-theme text); keep labui boxes consistent
_STYLE = ("<style>.labui, .labui p, .labui li, .labui td, .labui span.t {color:%s}"
          ".labui table {table-layout:auto !important;width:100%% !important;margin:4px 0 !important}"
          ".labui table, .labui tr, .labui td, .labui th {background:transparent !important;border-left:none;border-right:none}"
          ".labui th, .labui td {text-align:left !important;vertical-align:top !important}"
          ".labui tr:hover {background:rgba(0,0,0,0.04) !important}"
          ".labui code {background:rgba(0,0,0,0.06);color:%s;padding:0 4px;border-radius:4px}"
          ".labui h1, .labui h2, .labui h3, .labui h4 {color:%s;margin:8px 0 4px}"
          ".labui .md table {border-collapse:collapse;width:100%%;margin:6px 0}"
          ".labui .md th, .labui .md td {padding:4px 8px;border-bottom:1px solid #d1d5db;text-align:left;color:%s}"
          "</style>") % (TEXT, TEXT, TEXT, TEXT)


def _md_to_html(text):
    """Convert Markdown to HTML with whichever converter is available (markdown or mistune)."""
    try:
        import markdown
        return markdown.markdown(text, extensions=["tables", "fenced_code"])
    except ImportError:
        pass
    try:
        import mistune
        render = mistune.create_markdown(plugins=["table"]) if hasattr(mistune, "create_markdown") else mistune.markdown
        return render(text)
    except Exception:
        return f'<div style="white-space:pre-wrap">{_html.escape(text)}</div>'


def _emit(html_text, plain_text):
    """Show HTML in the notebook and keep a readable plain-text version for exports that cannot render
    HTML (e.g. File → Export as PDF via LaTeX shows text/plain instead of the HTML block)."""
    display({"text/html": html_text, "text/plain": plain_text}, raw=True)


def _plain(value):
    if isinstance(value, Raw):
        return _html.unescape(__import__("re").sub(r"<[^>]+>", "", str(value))).strip()
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float):
        return f"{value:.6f}" if 0 < abs(value) < 0.01 else f"{value:,.2f}"
    if value is None:
        return "-"
    if isinstance(value, (list, tuple, set)):
        return ", ".join(_plain(v) for v in value) or "-"
    return str(value)


def _plain_table(rows, headers=None):
    rows = list(rows)
    if rows and isinstance(rows[0], dict):
        headers = headers or list(rows[0].keys())
        rows = [[r.get(h) for h in headers] for r in rows]
    cells = [[_plain(v) for v in r] for r in rows]
    head = [str(h) for h in (headers or [])]
    allrows = ([head] if head else []) + cells
    if not allrows:
        return ""
    widths = [min(max(len(r[i]) for r in allrows if i < len(r)), 60) for i in range(max(len(r) for r in allrows))]
    fmt = lambda r: "  ".join(v[:60].ljust(widths[i]) for i, v in enumerate(r)).rstrip()
    out = [fmt(head), "  ".join("-" * w for w in widths)] if head else []
    return "\n".join(out + [fmt(r) for r in cells])


class Raw(str):
    """Mark a string as trusted HTML so it is inserted without escaping."""


def _theme(kind):
    return KINDS.get(kind, KINDS["info"])


def _esc(value):
    if isinstance(value, Raw):
        return str(value)
    return _html.escape(str(value))


def badge(ok, yes="PASS", no="FAIL"):
    """Inline PASS/FAIL chip for table cells (returns Raw HTML)."""
    bg, fg = ("#e8f5e9", "#2e7d32") if ok else ("#ffebee", "#c62828")
    return Raw(f'<span style="background:{bg};color:{fg};border:1px solid {fg};border-radius:10px;'
               f'padding:1px 8px;font-size:0.85em;font-weight:600;white-space:nowrap">'
               f'{"✔ " + yes if ok else "✘ " + no}</span>')


def _cell(value):
    if isinstance(value, Raw):
        return str(value)
    if isinstance(value, bool):
        return str(badge(value, "yes", "no"))
    if isinstance(value, float):
        return f"{value:.6f}" if 0 < abs(value) < 0.01 else f"{value:,.2f}"     # keep tiny costs visible
    if value is None:
        return '<span style="color:#9ca3af">—</span>'
    if isinstance(value, (list, tuple, set)):
        return ", ".join(_esc(v) for v in value) or '<span style="color:#9ca3af">—</span>'
    return _esc(value)


def _table_html(rows, headers=None, accent="#7b1fa2", max_rows=None):
    rows = list(rows)
    if rows and isinstance(rows[0], dict):
        headers = headers or list(rows[0].keys())
        rows = [[r.get(h) for h in headers] for r in rows]
    if max_rows and len(rows) > max_rows:
        rows = rows[:max_rows]
    th = "".join(f'<th style="text-align:left;padding:6px 10px;border-bottom:2px solid {accent};'
                 f'color:{accent};background:transparent">{_esc(h)}</th>' for h in (headers or []))
    body = "".join(
        '<tr style="background:transparent">' + "".join(f'<td style="padding:6px 10px;border-bottom:1px solid #e5e7eb;vertical-align:top;'
                         f'color:{TEXT};background:transparent;text-align:left">{_cell(v)}</td>' for v in r) + "</tr>"
        for r in rows)
    head = f'<thead><tr style="background:transparent">{th}</tr></thead>' if headers else ""
    return f'<table style="border-collapse:collapse;width:100%;table-layout:auto;font-size:0.92em;margin:4px 0">{head}<tbody>{body}</tbody></table>'


def _box(title, inner, kind, icon=None):
    bg, accent, default_icon = _theme(kind)
    icon = default_icon if icon is None else icon
    title_html = (f'<div style="font-weight:700;color:{accent};margin-bottom:6px">'
                  f'{_esc(icon) + " " if icon else ""}{_esc(title)}</div>') if title else ""
    return (f'{_STYLE}<div class="labui" style="{FONT}background:{bg};color:{TEXT};border-left:6px solid {accent};'
            f'padding:12px 16px;border-radius:8px;margin:10px 0;line-height:1.5">{title_html}{inner}</div>')


def card(title, body=None, kind="info", md=False, icon=None, mono=False):
    """Coloured box. body may be text, a dict (shown as key/value rows), a list (bullets) or None.
    md=True renders the body as Markdown (for LLM answers that contain headings, lists or tables)."""
    accent = _theme(kind)[1]
    if md:
        inner = f'<div class="md">{_md_to_html(str(body))}</div>'
    elif body is None:
        inner = ""
    elif isinstance(body, dict):
        inner = _table_html([[k, v] for k, v in body.items()], accent=accent)
    elif isinstance(body, (list, tuple, set)):
        inner = "<ul style='margin:0;padding-left:20px'>" + "".join(
            f"<li style='color:{TEXT}'>{_cell(x)}</li>" for x in body) + "</ul>"
    elif isinstance(body, Raw):
        inner = str(body)
    else:
        font = "font-family:SFMono-Regular,Menlo,Consolas,monospace;font-size:0.88em;" if mono else ""
        inner = f'<div style="white-space:pre-wrap;{font}">{_esc(body)}</div>'
    if body is None:
        plain_body = ""
    elif isinstance(body, dict):
        plain_body = "\n".join(f"  {k}: {_plain(v)}" for k, v in body.items())
    elif isinstance(body, (list, tuple, set)):
        plain_body = "\n".join(f"  - {_plain(x)}" for x in body)
    else:
        plain_body = _plain(body)
    _emit(_box(title, inner, kind, icon), f"[{kind.upper()}] {title}" + (f"\n{plain_body}" if plain_body else ""))


def table(rows, headers=None, kind="data", title=None, icon=None, max_rows=None):
    """Styled table from a list of dicts (keys become headers) or a list of lists plus headers."""
    accent = _theme(kind)[1]
    rows = list(rows)
    _emit(_box(title, _table_html(rows, headers, accent, max_rows), kind, icon),
          (f"[{kind.upper()}] {title}\n" if title else "") + _plain_table(rows[:max_rows] if max_rows else rows, headers))


def route(steps, title="Route", kind="info", icon="🧭"):
    """Draw an execution path, e.g. ['planner', 'analyst', 'writer'].
    Steps containing 'fail', 'error', 'blocked' or 'STOP' are red; 'replan', 'retry', 'degraded' amber."""
    accent = _theme(kind)[1]
    pills = []
    for s in steps:
        low = str(s).lower()
        if any(k in low for k in ("fail", "error", "blocked", "stop", "escalat")):
            bg, fg = "#ffebee", "#c62828"
        elif any(k in low for k in ("replan", "retry", "degraded", "fallback", "approval", "paused")):
            bg, fg = "#fff8e1", "#b26a00"
        else:
            bg, fg = "#ffffff", accent
        pills.append(f'<span style="display:inline-block;background:{bg};color:{fg};border:1px solid {fg};'
                     f'border-radius:14px;padding:2px 10px;margin:3px 0;font-size:0.88em;font-weight:600">'
                     f'{_esc(s)}</span>')
    arrow = f'<span style="color:{accent};margin:0 6px;font-weight:700">→</span>'
    _emit(_box(title, arrow.join(pills) or "—", kind, icon), f"[ROUTE] {title}\n  " + " -> ".join(map(str, steps)))


def note(text, kind="info", icon=None):
    """Compact one-line status message."""
    bg, accent, default_icon = _theme(kind)
    icon = default_icon if icon is None else icon
    _emit(f'{_STYLE}<div class="labui" style="{FONT}background:{bg};color:{TEXT};border-left:4px solid {accent};'
                 f'padding:6px 12px;border-radius:6px;margin:6px 0;font-size:0.92em">'
                 f'{_esc(icon) + " " if icon else ""}{_esc(text)}</div>', f"[{kind.upper()}] {text}")


def _panel(label, icon, title, rows, verdict_html, accent="#c62828", bg="#fff5f5", verdict_text=""):
    """Shared layout for deliberate attacks and injected failures: red banner + detail rows + verdict."""
    banner = (f'<div style="background:{accent};color:#ffffff;font-weight:800;letter-spacing:0.04em;'
              f'padding:6px 14px;border-radius:6px 6px 0 0;font-size:0.9em">{_esc(icon)} {_esc(label)}'
              f'<span style="font-weight:600;letter-spacing:0;margin-left:8px">— {_esc(title)}</span></div>')
    body = "".join(
        f'<div style="display:flex;gap:12px;padding:5px 0;border-bottom:1px dashed #f3c4c4">'
        f'<div style="min-width:110px;font-weight:700;color:{accent}">{_esc(k)}</div>'
        f'<div style="flex:1;white-space:pre-wrap;word-break:break-word;color:{TEXT}">{_cell(v)}</div></div>'
        for k, v in rows if v is not None)
    verdict = f'<div style="padding-top:8px">{verdict_html}</div>' if verdict_html else ""
    plain = (f"!!! {label} - {title}\n" + "\n".join(f"  {k}: {_plain(v)}" for k, v in rows if v is not None)
             + (f"\n  >>> {verdict_text}" if verdict_text else ""))
    _emit(f'{_STYLE}<div class="labui" style="{FONT}border:2px solid {accent};border-radius:8px;'
          f'margin:12px 0;background:{bg};color:{TEXT}">{banner}'
          f'<div style="padding:8px 14px 12px">{body}{verdict}</div></div>', plain)


def _verdict(ok, yes, no):
    bg, fg, icon, text = ("#e8f5e9", "#2e7d32", "🛡️", yes) if ok else ("#c62828", "#ffffff", "💥", no)
    return (f'<span style="background:{bg};color:{fg};border:2px solid {"#2e7d32" if ok else "#c62828"};'
            f'border-radius:14px;padding:3px 12px;font-weight:800">{icon} {_esc(text)}</span>')


def attack(name, attempt, outcome, defended=True, control=None):
    """Deliberate attack panel (red banner) with the attempt, the outcome and whether the defence held.
    defended=True → green 'DEFENDED' verdict; False → red 'NOT DEFENDED' verdict."""
    _panel("DELIBERATE ATTACK", "🚨", name,
           [("Attempt", attempt), ("Control", control), ("Outcome", outcome)],
           _verdict(defended, "DEFENDED — blocked as expected", "NOT DEFENDED — attack succeeded"),
           verdict_text="DEFENDED - blocked as expected" if defended else "NOT DEFENDED - attack succeeded")


def fault(name, detail, handled=None):
    """Injected-failure banner for simulated outages. handled=True/False adds a verdict; None shows none."""
    verdict = None if handled is None else _verdict(handled, "HANDLED — system degraded safely", "NOT HANDLED")
    vtext = "" if handled is None else ("HANDLED - system degraded safely" if handled else "NOT HANDLED")
    _panel("INJECTED FAILURE", "⚡", name, [("What we break", detail)], verdict, accent="#b71c1c", bg="#fff8f8",
           verdict_text=vtext)


def exchange(title, reply, prompt=None, system=None, md=True, kind="success", icon="💬"):
    """Show one model exchange: optional system message and prompt (monospace), then the reply."""
    if system is not None or prompt is not None:
        rows = {}
        if system is not None: rows["system"] = system
        if prompt is not None: rows["prompt"] = prompt
        card(f"{title} — prompt", rows, kind="neutral", icon="📝")
    card(title, reply, kind=kind, md=md, icon=icon)


def check(label, ok, hint=None):
    """Your Turn self-check: a PASS/FAIL line, with a hint when it fails."""
    ok = bool(ok)
    text = f"{label} — {'PASS' if ok else 'not yet'}" + ("" if ok or not hint else f" · hint: {hint}")
    note(text, "success" if ok else "warn", "✅" if ok else "✏️")
