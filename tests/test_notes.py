"""Unit tests for generic Markdown note rendering and deep-link verification."""
from __future__ import annotations

import pytest

from tripatlas.notes import md_to_clean_html, verify_poi_note_links


def test_markdown_table_and_index_rendering():
    md = """### 标题测试

正文包含 **加粗** 与 `代码` 以及 <script>转义</script>。

| 区域 | 时长 |
| --- | --- |
| 古城 | 2h |
| 湖畔 | 1.5h |

- 1 东门 A2
- 2 西门 B3
"""
    html_out = md_to_clean_html(md)
    assert '<table class="lp-tbl">' in html_out
    assert "<th>区域</th>" in html_out
    assert "<td>古城</td>" in html_out
    assert '<details class="lp-mapidx">' in html_out
    assert "<strong>加粗</strong>" in html_out
    assert "<script>" not in html_out and "&lt;script&gt;" in html_out


def test_verify_poi_note_links():
    texts = {"sec1": "五华楼位于古城中轴线上。"}
    verify_poi_note_links([{"id": "p1", "note_section": "sec1", "note_query": "五华楼"}], texts)
    with pytest.raises(ValueError, match="not found verbatim"):
        verify_poi_note_links([{"id": "p2", "note_section": "sec1", "note_query": "不存在词"}], texts)
    with pytest.raises(ValueError, match="missing note_section"):
        verify_poi_note_links([{"id": "p3", "note_section": "missing", "note_query": "五华楼"}], texts)
