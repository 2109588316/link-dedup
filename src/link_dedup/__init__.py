"""浏览器收藏链接去重报告命令行小工具。"""

from .core import (
    Bookmark,
    DedupReport,
    DuplicateGroup,
    ParseResult,
    build_report,
    group_duplicates,
    parse_bookmarks,
)
from .urls import (
    TRACKING_PARAMS,
    TRACKING_PREFIXES,
    is_tracking_param,
    normalize_url,
)

__all__ = [
    "TRACKING_PARAMS",
    "TRACKING_PREFIXES",
    "Bookmark",
    "DedupReport",
    "DuplicateGroup",
    "ParseResult",
    "build_report",
    "group_duplicates",
    "is_tracking_param",
    "normalize_url",
    "parse_bookmarks",
]

__version__ = "0.1.0"
