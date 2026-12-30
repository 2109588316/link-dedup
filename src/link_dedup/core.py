"""书签 HTML 解析与重复链接分组。"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from html.parser import HTMLParser

from .urls import normalize_url


@dataclass(frozen=True)
class Bookmark:
    index: int
    title: str
    href: str
    folder: tuple[str, ...]
    add_date: float | None
    normalized_url: str
    removed_params: tuple[str, ...]

    @property
    def is_clean(self) -> bool:
        return not self.removed_params

    @property
    def folder_text(self) -> str:
        return "/".join(self.folder) if self.folder else "（未分类）"

    @property
    def display_title(self) -> str:
        return self.title or "（无标题）"


@dataclass(frozen=True)
class ParseResult:
    bookmarks: tuple[Bookmark, ...]
    total_anchors: int
    skipped_links: int


@dataclass(frozen=True)
class DuplicateGroup:
    normalized_url: str
    bookmarks: tuple[Bookmark, ...]

    @property
    def keep(self) -> Bookmark:
        """建议保留的一条：干净链接、更早收藏、文件夹更浅、有标题、标题更短优先。"""
        return self.bookmarks[0]

    @property
    def duplicates(self) -> tuple[Bookmark, ...]:
        return self.bookmarks[1:]

    @property
    def ignored_params(self) -> tuple[str, ...]:
        seen: list[str] = []
        for bookmark in self.bookmarks:
            for param in bookmark.removed_params:
                if param not in seen:
                    seen.append(param)
        return tuple(seen)


@dataclass(frozen=True)
class DedupReport:
    source: str
    parsed: ParseResult
    groups: tuple[DuplicateGroup, ...]

    @property
    def group_count(self) -> int:
        return len(self.groups)

    @property
    def duplicate_bookmark_count(self) -> int:
        return sum(len(group.bookmarks) for group in self.groups)

    @property
    def extra_bookmark_count(self) -> int:
        return sum(len(group.duplicates) for group in self.groups)


def _clean_text(text: str) -> str:
    return " ".join(text.split())


def _parse_add_date(value: str | None) -> float | None:
    if value is None:
        return None
    text = value.strip()
    if not text:
        return None
    try:
        number = float(text) if "." in text else int(text)
    except ValueError:
        return None
    if number <= 0:
        return None
    if number > 10**14:
        number = number / 1_000_000
    elif number > 10**11:
        number = number / 1_000
    return float(number)


class _BookmarkHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.folder_stack: list[str | None] = []
        self.pending_folder: str | None = None
        self.in_h3 = False
        self.h3_parts: list[str] = []
        self.current_anchor_attrs: dict[str, str] | None = None
        self.anchor_parts: list[str] = []
        self.raw_anchors: list[tuple[str, str, tuple[str, ...], str | None]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag == "h3":
            self.in_h3 = True
            self.h3_parts = []
        elif tag == "dl":
            self.folder_stack.append(self.pending_folder)
            self.pending_folder = None
        elif tag == "a":
            if self.current_anchor_attrs is not None:
                self._finish_anchor()
            self.current_anchor_attrs = {
                name.lower(): (value or "") for name, value in attrs
            }
            self.anchor_parts = []

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag.lower() in ("h3", "a"):
            self.handle_endtag(tag)

    def handle_data(self, data: str) -> None:
        if self.in_h3:
            self.h3_parts.append(data)
        if self.current_anchor_attrs is not None:
            self.anchor_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "h3":
            self.in_h3 = False
            name = _clean_text("".join(self.h3_parts))
            self.pending_folder = name or None
            self.h3_parts = []
        elif tag == "dl":
            if self.folder_stack:
                self.folder_stack.pop()
        elif tag == "a":
            self._finish_anchor()

    def _finish_anchor(self) -> None:
        if self.current_anchor_attrs is None:
            return
        href = self.current_anchor_attrs.get("href", "").strip()
        title = _clean_text("".join(self.anchor_parts))
        folder = tuple(name for name in self.folder_stack if name)
        add_date = self.current_anchor_attrs.get("add_date")
        self.raw_anchors.append((href, title, folder, add_date))
        self.current_anchor_attrs = None
        self.anchor_parts = []

    def close(self) -> None:
        super().close()
        self._finish_anchor()


def parse_bookmarks(html: str) -> ParseResult:
    """解析浏览器导出的 Netscape 书签 HTML，只保留有效的 http/https 链接。"""
    if html.startswith("\ufeff"):
        html = html.lstrip("\ufeff")

    parser = _BookmarkHTMLParser()
    parser.feed(html)
    parser.close()

    bookmarks: list[Bookmark] = []
    skipped_links = 0

    for raw_index, (href, title, folder, add_date_raw) in enumerate(
        parser.raw_anchors, start=1
    ):
        normalized = normalize_url(href)
        if normalized is None:
            skipped_links += 1
            continue
        normalized_url, removed_params = normalized
        bookmarks.append(
            Bookmark(
                index=raw_index,
                title=title,
                href=href,
                folder=folder,
                add_date=_parse_add_date(add_date_raw),
                normalized_url=normalized_url,
                removed_params=removed_params,
            )
        )

    return ParseResult(
        bookmarks=tuple(bookmarks),
        total_anchors=len(parser.raw_anchors),
        skipped_links=skipped_links,
    )


def _keep_sort_key(bookmark: Bookmark) -> tuple:
    return (
        0 if bookmark.is_clean else 1,
        bookmark.add_date if bookmark.add_date is not None else float("inf"),
        len(bookmark.folder),
        0 if bookmark.title else 1,
        len(bookmark.title),
        bookmark.folder_text,
        bookmark.title,
        bookmark.href,
        bookmark.index,
    )


def group_duplicates(bookmarks: Sequence[Bookmark]) -> tuple[DuplicateGroup, ...]:
    """按归一化链接分组，只返回有两条及以上收藏的重复组。"""
    by_url: dict[str, list[Bookmark]] = defaultdict(list)
    for bookmark in bookmarks:
        by_url[bookmark.normalized_url].append(bookmark)

    groups: list[DuplicateGroup] = []
    for normalized_url, items in by_url.items():
        if len(items) < 2:
            continue
        ordered = tuple(sorted(items, key=_keep_sort_key))
        groups.append(
            DuplicateGroup(normalized_url=normalized_url, bookmarks=ordered)
        )

    groups.sort(
        key=lambda group: (
            -len(group.duplicates),
            -len(group.bookmarks),
            group.normalized_url,
        )
    )
    return tuple(groups)


def build_report(html: str, *, source: str = "") -> DedupReport:
    """解析书签 HTML 并生成重复链接报告。"""
    parsed = parse_bookmarks(html)
    groups = group_duplicates(parsed.bookmarks)
    return DedupReport(source=source, parsed=parsed, groups=groups)
