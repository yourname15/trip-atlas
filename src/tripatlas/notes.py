"""Generic Markdown guide compiler with pipe tables, collapsible index & verbatim link verification."""
from __future__ import annotations

import html
import pathlib
import re
from typing import Any


def _inline_md(s: str) -> str:
    s = html.escape(s, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<!\*)\*([^*\n]+?)\*(?!\*)", r"<em>\1</em>", s)
    s = re.sub(r"`([^`\n]+?)`", r"<code>\1</code>", s)
    return s


def _is_map_idx_line(st: str) -> bool:
    if re.match(r"^[0-9]{1,3}([、，,]\s*[0-9]{1,3})*$", st):
        return True
    if re.match(r"^[-*]?\s*\d{1,2}[\.、\s]+.{1,26}\s+[A-E][1-6]$", st):
        return True
    if re.match(r"^-\s*\d{1,2}\s+.{1,26}\s*·\s*[A-E][1-6]$", st):
        return True
    return False


def _render_table(rows: list[list[str]]) -> str:
    if not rows:
        return ""
    header = rows[0]
    body_start = 1
    if len(rows) > 1 and all(
        re.match(r"^:?-{2,}:?$", c.strip()) for c in rows[1] if c.strip()
    ):
        body_start = 2
    th = "".join(f"<th>{_inline_md(c.strip())}</th>" for c in header)
    trs: list[str] = []
    for r in rows[body_start:]:
        cells = r + [""] * max(0, len(header) - len(r))
        trs.append(
            "<tr>"
            + "".join(f"<td>{_inline_md(c.strip())}</td>" for c in cells[: len(header)])
            + "</tr>"
        )
    return (
        '<div class="lp-tbl-wrap"><table class="lp-tbl"><thead><tr>'
        f"{th}</tr></thead><tbody>{''.join(trs)}</tbody></table></div>"
    )


def md_to_clean_html(md_text: str) -> str:
    """Convert Markdown text into sanitized HTML tailored for the reader drawer."""
    lines = md_text.splitlines()
    out: list[str] = []
    i = 0
    in_ul = in_ol = in_bq = False

    def close_all() -> None:
        nonlocal in_ul, in_ol, in_bq
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False
        if in_bq:
            out.append("</blockquote>")
            in_bq = False

    while i < len(lines):
        st = lines[i].strip()
        if st.startswith("<!--") and st.endswith("-->"):
            i += 1
            continue
        if not st:
            close_all()
            i += 1
            continue

        # 1) Markdown pipe table block
        if st.startswith("|") and st.endswith("|") and "|" in st[1:-1]:
            close_all()
            tbl_rows: list[list[str]] = []
            while i < len(lines):
                rs = lines[i].strip()
                if rs.startswith("|") and rs.endswith("|"):
                    tbl_rows.append(rs[1:-1].split("|"))
                    i += 1
                else:
                    break
            out.append(_render_table(tbl_rows))
            continue

        # 2) Collapsible map-index block (>=2 consecutive index lines)
        if _is_map_idx_line(st):
            close_all()
            idx_lines: list[str] = []
            j = i
            while j < len(lines):
                rs = lines[j].strip()
                if not rs:
                    if j + 1 < len(lines) and _is_map_idx_line(lines[j + 1].strip()):
                        j += 1
                        continue
                    break
                if _is_map_idx_line(rs):
                    idx_lines.append(rs)
                    j += 1
                else:
                    break
            if len(idx_lines) >= 2:
                items_html: list[str] = []
                for x in idx_lines:
                    cleaned_x = re.sub(r"^[-*]\s*", "", x).strip()
                    items_html.append(f"<li>{_inline_md(cleaned_x)}</li>")
                lis = "".join(items_html)
                out.append(
                    f'<details class="lp-mapidx"><summary>地图索引（{len(idx_lines)} 项，点击展开）</summary>'
                    f"<ul>{lis}</ul></details>"
                )
                i = j
                continue

        if st == "---":
            close_all()
            out.append('<hr class="lp-hr"/>')
            i += 1
            continue
        if st.startswith("> "):
            if in_ul:
                out.append("</ul>")
                in_ul = False
            if in_ol:
                out.append("</ol>")
                in_ol = False
            if not in_bq:
                out.append('<blockquote class="lp-tip">')
                in_bq = True
            out.append(f"<p>{_inline_md(st[2:].strip())}</p>")
            i += 1
            continue
        if in_bq:
            out.append("</blockquote>")
            in_bq = False

        if st.startswith("#### "):
            close_all()
            out.append(f'<h4 class="lp-h4">{_inline_md(st[5:].strip())}</h4>')
            i += 1
            continue
        if st.startswith("### "):
            close_all()
            out.append(f'<h3 class="lp-pg">{_inline_md(st[4:].strip())}</h3>')
            i += 1
            continue
        if st.startswith("## "):
            close_all()
            out.append(f'<h3 class="lp-h4">{_inline_md(st[3:].strip())}</h3>')
            i += 1
            continue

        m_ul = re.match(r"^[-*•]\s+(.+)$", st)
        if m_ul:
            if in_ol:
                out.append("</ol>")
                in_ol = False
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            out.append(f"<li>{_inline_md(m_ul.group(1))}</li>")
            i += 1
            continue
        m_ol = re.match(r"^\d+[\.、]\s+(.+)$", st)
        if m_ol:
            if in_ul:
                out.append("</ul>")
                in_ul = False
            if not in_ol:
                out.append("<ol>")
                in_ol = True
            out.append(f"<li>{_inline_md(m_ol.group(1))}</li>")
            i += 1
            continue

        close_all()
        out.append(f"<p>{_inline_md(st)}</p>")
        i += 1

    close_all()
    return "\n".join(out)


def compile_notes(
    trip_dir: pathlib.Path,
    sections_cfg: list[dict[str, Any]],
) -> tuple[str, dict[str, str]]:
    """Compile configured Markdown note sections into accordion HTML and raw text index."""
    blocks: list[str] = []
    section_texts: dict[str, str] = {}
    for idx, sec in enumerate(sections_cfg):
        sid = str(sec["id"])
        title = str(sec["title"])
        meta = str(sec.get("meta", ""))
        note = str(sec.get("note", ""))
        fp = (trip_dir / sec["file"]).resolve()
        if not fp.exists():
            raise FileNotFoundError(f"Note file missing for section '{sid}': {fp}")
        raw = fp.read_text(encoding="utf-8")
        section_texts[sid] = raw
        note_html = (
            f'<div class="lp-note"><strong>提示：</strong>{html.escape(note)}</div>'
            if note
            else ""
        )
        op = ' open="open"' if idx == 0 else ""
        meta_html = f'<span class="lp-m">{html.escape(meta)}</span>' if meta else ""
        blocks.append(
            f'<details class="lp-acc" data-sec="{html.escape(sid)}"{op}>'
            f'<summary><span class="lp-t">{html.escape(title)}</span>{meta_html}</summary>'
            f'<div class="lp-b">{note_html}'
            f'<div class="lp-page-block" data-sec-body="{html.escape(sid)}">'
            f"{md_to_clean_html(raw)}</div></div></details>"
        )
    return "\n".join(blocks), section_texts


def verify_poi_note_links(pois: list[dict[str, Any]], section_texts: dict[str, str]) -> None:
    """Assert every POI note_section / note_query matches verbatim in compiled note text."""
    errors: list[str] = []
    for p in pois:
        sec_id = str(p.get("note_section", "") or "").strip()
        query = str(p.get("note_query", "") or "").strip()
        if not sec_id and not query:
            continue
        if sec_id not in section_texts:
            errors.append(f"POI '{p['id']}' references missing note_section '{sec_id}'")
            continue
        if query and query not in section_texts[sec_id]:
            errors.append(
                f"POI '{p['id']}' note_query '{query}' not found verbatim in section '{sec_id}'"
            )
    if errors:
        raise ValueError("Note deep-link verification failed:\n  - " + "\n  - ".join(errors))
