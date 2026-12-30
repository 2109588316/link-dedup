"""link-dedup 命令行入口。"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from datetime import datetime

from .core import DedupReport, build_report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="link-dedup",
        description=(
            "读取浏览器导出的书签 HTML 文件，忽略常见跟踪参数后找出重复链接，"
            "列出重复组并建议保留哪一条。本工具只读，不会修改收藏文件或删除书签。"
        ),
    )
    parser.add_argument(
        "file",
        nargs="?",
        default="-",
        help="浏览器导出的书签 HTML 文件路径；省略或写 - 时从标准输入读取",
    )
    parser.add_argument(
        "--encoding",
        default="utf-8-sig",
        help="文件编码（默认 utf-8-sig，可自动处理 UTF-8 BOM）",
    )
    return parser


def _read_input(file: str, encoding: str) -> str:
    if file == "-":
        return sys.stdin.read()
    with open(file, "r", encoding=encoding) as handle:
        return handle.read()


def _format_time(timestamp: float | None) -> str:
    if timestamp is None:
        return "未知"
    try:
        return datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M:%S")
    except (OSError, OverflowError, ValueError):
        return "未知"


def format_report(report: DedupReport) -> str:
    """把重复链接报告格式化为终端文本。"""
    parsed = report.parsed
    lines = [
        "重复收藏报告（只读，不会修改收藏文件）",
        f"收藏文件：{report.source or '标准输入'}",
    ]

    if parsed.total_anchors == 0:
        lines.append("解析收藏：共 0 条链接")
    elif parsed.skipped_links:
        lines.append(
            f"解析收藏：共 {parsed.total_anchors} 条链接"
            f"（http/https 有效 {len(parsed.bookmarks)} 条，"
            f"跳过非 http/https 或无效链接 {parsed.skipped_links} 条）"
        )
    else:
        lines.append(
            f"解析收藏：共 {parsed.total_anchors} 条链接（全部为 http/https 有效链接）"
        )

    lines.append("")

    if not parsed.bookmarks:
        lines.append("没有找到可分析的 http/https 收藏链接。")
    elif not report.groups:
        lines.append("没有发现重复链接。")
    else:
        lines.append(
            "建议保留规则：链接不带跟踪参数优先；其次收藏时间更早；"
            "再按文件夹更浅、有标题优先、标题更短、路径字典序优先"
        )
        lines.append(
            f"发现 {report.group_count} 组重复链接：涉及 {report.duplicate_bookmark_count} 条收藏，"
            f"其中 {report.extra_bookmark_count} 条是重复收藏"
        )

        for group_index, group in enumerate(report.groups, start=1):
            lines.append("")
            lines.append(
                f"第 {group_index} 组：{len(group.bookmarks)} 条收藏指向同一个链接，"
                f"其中 {len(group.duplicates)} 条重复"
            )
            lines.append(f"  归一化链接：{group.normalized_url}")
            ignored = "、".join(group.ignored_params) if group.ignored_params else "（无）"
            lines.append(f"  组内被忽略的跟踪参数：{ignored}")
            for bookmark_index, bookmark in enumerate(group.bookmarks):
                label = "建议保留" if bookmark_index == 0 else "重复收藏"
                lines.append(f"  [{label}] {bookmark.display_title}")
                lines.append(f"    文件夹：{bookmark.folder_text}")
                lines.append(f"    收藏时间：{_format_time(bookmark.add_date)}")
                lines.append(f"    原始链接：{bookmark.href}")
                if bookmark.removed_params:
                    lines.append(
                        f"    已忽略跟踪参数：{'、'.join(bookmark.removed_params)}"
                    )

    lines.append("")
    lines.append(
        "提示：本工具只读解析收藏文件，只列出重复组和建议保留的收藏，"
        "不会修改收藏文件，也不会删除任何书签。"
    )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        html = _read_input(args.file, args.encoding)
    except FileNotFoundError:
        print(f"错误：找不到文件：{args.file}", file=sys.stderr)
        return 1
    except IsADirectoryError:
        print(f"错误：路径是目录，不是文件：{args.file}", file=sys.stderr)
        return 1
    except LookupError:
        print(f"错误：未知编码：{args.encoding}", file=sys.stderr)
        return 1
    except UnicodeDecodeError:
        print(
            f"错误：无法用编码 {args.encoding} 解码文件 {args.file}，可尝试 --encoding gbk",
            file=sys.stderr,
        )
        return 1
    except OSError as exc:
        reason = exc.strerror or str(exc)
        print(f"错误：无法读取文件 {args.file}：{reason}", file=sys.stderr)
        return 1

    source = "标准输入" if args.file == "-" else args.file
    report = build_report(html, source=source)
    print(format_report(report))
    return 0
