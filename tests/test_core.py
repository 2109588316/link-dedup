from __future__ import annotations

from link_dedup import build_report, parse_bookmarks


SAMPLE_HTML = """\
<!DOCTYPE NETSCAPE-Bookmark-file-1>
<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">
<TITLE>Bookmarks</TITLE>
<H1>Bookmarks</H1>
<DL><p>
    <DT><A HREF="https://example.com/root" ADD_DATE="1700000000">Root Page</A>
    <DT><H3 ADD_DATE="1700000001">书签栏</H3>
    <DL><p>
        <DT><H3>技术 &amp; 阅读</H3>
        <DL><p>
            <DT><A HREF="https://example.com/article?id=42&amp;utm_source=newsletter" ADD_DATE="1700000100" ICON="data:image/png;base64,AAAA">A &amp; B 文章</A>
            <DT><A HREF="javascript:void(0)">Bookmarklet</A>
            <DT><A HREF="https://example.com/no-date">No Date</A>
        </DL><p>
        <DT><A HREF="https://example.com/root" ADD_DATE="1700000000000">Root Again</A>
        <DT><A HREF="">Empty Link</A>
    </DL><p>
</DL><p>
"""


def test_parse_netscape_bookmarks_with_folders_entities_and_skips():
    parsed = parse_bookmarks(SAMPLE_HTML)

    assert parsed.total_anchors == 6
    assert parsed.skipped_links == 2
    assert len(parsed.bookmarks) == 4

    root, article, no_date, root_again = parsed.bookmarks

    assert root.title == "Root Page"
    assert root.href == "https://example.com/root"
    assert root.folder == ()
    assert root.folder_text == "（未分类）"
    assert root.add_date == 1700000000.0
    assert root.normalized_url == "https://example.com/root"
    assert root.removed_params == ()
    assert root.is_clean is True

    assert article.title == "A & B 文章"
    assert article.href == "https://example.com/article?id=42&utm_source=newsletter"
    assert article.folder == ("书签栏", "技术 & 阅读")
    assert article.folder_text == "书签栏/技术 & 阅读"
    assert article.add_date == 1700000100.0
    assert article.normalized_url == "https://example.com/article?id=42"
    assert article.removed_params == ("utm_source",)
    assert article.is_clean is False

    assert no_date.title == "No Date"
    assert no_date.add_date is None
    assert no_date.folder == ("书签栏", "技术 & 阅读")

    assert root_again.title == "Root Again"
    assert root_again.folder == ("书签栏",)
    assert root_again.add_date == 1700000000.0
    assert root_again.normalized_url == "https://example.com/root"


def test_parse_handles_unclosed_anchor_empty_title_and_add_date_units():
    html = """\
    <DL><p>
      <DT><A HREF="https://example.com/unclosed" ADD_DATE="abc">Unclosed
      <DT><A HREF="https://example.com/empty-title" ADD_DATE="1700000000000000"></A>
      <DT><A HREF="https://example.com/zero-date" ADD_DATE="0">Zero</A>
    </DL><p>
    """
    parsed = parse_bookmarks("\ufeff" + html)

    assert parsed.total_anchors == 3
    assert parsed.skipped_links == 0

    unclosed, empty_title, zero_date = parsed.bookmarks
    assert unclosed.title == "Unclosed"
    assert unclosed.add_date is None
    assert empty_title.title == ""
    assert empty_title.display_title == "（无标题）"
    assert empty_title.add_date == 1700000000.0
    assert zero_date.add_date is None


def test_build_report_groups_duplicates_and_keeps_clean_link():
    html = """\
    <DL><p>
      <DT><H3>书签栏</H3>
      <DL><p>
        <DT><A HREF="https://example.com/article?id=42&amp;utm_source=wechat&amp;fbclid=xyz" ADD_DATE="300">文章（跟踪版）</A>
        <DT><A HREF="http://example.com/article/?id=42" ADD_DATE="200">文章</A>
        <DT><A HREF="https://example.com/article?utm_medium=email&amp;id=42" ADD_DATE="150">文章（邮件版）</A>
        <DT><A HREF="https://example.com/guide" ADD_DATE="500">指南</A>
        <DT><A HREF="https://example.com/guide" ADD_DATE="400">旧指南</A>
        <DT><A HREF="https://example.com/unique" ADD_DATE="100">唯一</A>
      </DL><p>
    </DL><p>
    """
    report = build_report(html, source="bookmarks.html")

    assert report.source == "bookmarks.html"
    assert report.parsed.total_anchors == 6
    assert report.parsed.skipped_links == 0
    assert report.group_count == 2
    assert report.duplicate_bookmark_count == 5
    assert report.extra_bookmark_count == 3

    article_group, guide_group = report.groups

    assert article_group.normalized_url == "https://example.com/article?id=42"
    assert len(article_group.bookmarks) == 3
    assert article_group.keep.title == "文章"
    assert article_group.keep.href == "http://example.com/article/?id=42"
    assert article_group.keep.is_clean is True
    assert [bookmark.title for bookmark in article_group.duplicates] == [
        "文章（邮件版）",
        "文章（跟踪版）",
    ]
    assert article_group.ignored_params == ("utm_medium", "utm_source", "fbclid")

    assert guide_group.normalized_url == "https://example.com/guide"
    assert guide_group.keep.title == "旧指南"
    assert [bookmark.title for bookmark in guide_group.duplicates] == ["指南"]
    assert guide_group.ignored_params == ()


def test_keep_rule_tie_breaks():
    html = """\
    <DL><p>
      <DT><H3>A</H3>
      <DL><p>
        <DT><A HREF="https://example.com/clean?utm_source=x" ADD_DATE="10">跟踪版</A>
        <DT><A HREF="https://example.com/clean" ADD_DATE="20">干净版</A>
        <DT><A HREF="https://example.com/early" ADD_DATE="100">早</A>
        <DT><A HREF="https://example.com/early" ADD_DATE="200">晚</A>
        <DT><A HREF="https://example.com/date" ADD_DATE="300">有时间</A>
        <DT><A HREF="https://example.com/date">无时间</A>
        <DT><A HREF="https://example.com/folder" ADD_DATE="100">页面</A>
        <DT><A HREF="https://example.com/lex" ADD_DATE="100">页面</A>
        <DT><A HREF="https://example.com/title" ADD_DATE="100"></A>
        <DT><A HREF="https://example.com/title" ADD_DATE="100">标题</A>
        <DT><A HREF="https://example.com/short" ADD_DATE="100">长标题名称</A>
        <DT><A HREF="https://example.com/short" ADD_DATE="100">短标题</A>
        <DT><H3>B</H3>
        <DL><p>
          <DT><A HREF="https://example.com/folder" ADD_DATE="100">页面</A>
        </DL><p>
      </DL><p>
      <DT><H3>B</H3>
      <DL><p>
        <DT><A HREF="https://example.com/lex" ADD_DATE="100">页面</A>
      </DL><p>
    </DL><p>
    """
    report = build_report(html)
    keeps = {group.normalized_url: group.keep for group in report.groups}

    assert keeps["https://example.com/clean"].title == "干净版"
    assert keeps["https://example.com/early"].title == "早"
    assert keeps["https://example.com/date"].title == "有时间"
    assert keeps["https://example.com/folder"].folder == ("A",)
    assert keeps["https://example.com/lex"].folder == ("A",)
    assert keeps["https://example.com/title"].title == "标题"
    assert keeps["https://example.com/short"].title == "短标题"


def test_group_sorting_puts_more_duplicates_first_then_url():
    html = """\
    <DL><p>
      <DT><A HREF="https://example.com/b" ADD_DATE="1">B1</A>
      <DT><A HREF="https://example.com/b" ADD_DATE="2">B2</A>
      <DT><A HREF="https://example.com/a" ADD_DATE="1">A1</A>
      <DT><A HREF="https://example.com/a" ADD_DATE="2">A2</A>
      <DT><A HREF="https://example.com/c" ADD_DATE="1">C1</A>
      <DT><A HREF="https://example.com/c" ADD_DATE="2">C2</A>
      <DT><A HREF="https://example.com/c" ADD_DATE="3">C3</A>
    </DL><p>
    """
    report = build_report(html)

    assert [group.normalized_url for group in report.groups] == [
        "https://example.com/c",
        "https://example.com/a",
        "https://example.com/b",
    ]


def test_no_duplicates_empty_html_and_only_skipped_links():
    unique = build_report(
        "<DL><A HREF='https://example.com/a'>A</A>"
        "<A HREF='https://example.com/b'>B</A></DL>"
    )
    assert len(unique.parsed.bookmarks) == 2
    assert unique.groups == ()

    empty = build_report("")
    assert empty.parsed.total_anchors == 0
    assert empty.parsed.bookmarks == ()
    assert empty.groups == ()

    only_skipped = build_report(
        "<DL><A HREF='javascript:void(0)'>Bookmarklet</A></DL>"
    )
    assert only_skipped.parsed.total_anchors == 1
    assert only_skipped.parsed.skipped_links == 1
    assert only_skipped.parsed.bookmarks == ()
    assert only_skipped.groups == ()
