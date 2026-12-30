from __future__ import annotations

import io
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

from link_dedup.cli import main

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"

SAMPLE_HTML = """\
<!DOCTYPE NETSCAPE-Bookmark-file-1>
<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">
<TITLE>Bookmarks</TITLE>
<H1>Bookmarks</H1>
<DL><p>
    <DT><H3>书签栏</H3>
    <DL><p>
        <DT><A HREF="https://example.com/article?id=42&amp;utm_source=wechat&amp;fbclid=xyz" ADD_DATE="300">文章（跟踪版）</A>
        <DT><A HREF="http://example.com/article/?id=42" ADD_DATE="200">文章</A>
        <DT><A HREF="https://example.com/article?utm_medium=email&amp;id=42" ADD_DATE="150">文章（邮件版）</A>
        <DT><A HREF="https://example.com/guide" ADD_DATE="500">指南</A>
        <DT><A HREF="https://example.com/guide" ADD_DATE="400">旧指南</A>
        <DT><A HREF="javascript:void(0)">小工具</A>
    </DL><p>
</DL><p>
"""


def run_module(*args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONPATH"] = os.pathsep.join(
        part for part in (str(SRC_DIR), env.get("PYTHONPATH", "")) if part
    )
    return subprocess.run(
        [sys.executable, "-m", "link_dedup", *args],
        text=True,
        encoding="utf-8",
        capture_output=True,
        cwd=ROOT,
        env=env,
        check=False,
        stdin=subprocess.DEVNULL,
    )


def _time(timestamp: int) -> str:
    return datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M:%S")


def test_module_entrypoint_reports_groups_without_touching_file(tmp_path):
    bookmarks = tmp_path / "bookmarks.html"
    bookmarks.write_text(SAMPLE_HTML, encoding="utf-8")
    before_bytes = bookmarks.read_bytes()
    before_mtime = bookmarks.stat().st_mtime_ns
    before_entries = sorted(path.name for path in tmp_path.iterdir())

    result = run_module(str(bookmarks))

    assert result.returncode == 0
    assert result.stderr == ""
    out = result.stdout
    assert "重复收藏报告（只读，不会修改收藏文件）" in out
    assert f"收藏文件：{bookmarks}" in out
    assert "解析收藏：共 6 条链接（http/https 有效 5 条，跳过非 http/https 或无效链接 1 条）" in out
    assert "建议保留规则：链接不带跟踪参数优先；其次收藏时间更早；再按文件夹更浅、有标题优先、标题更短、路径字典序优先" in out
    assert "发现 2 组重复链接：涉及 5 条收藏，其中 3 条是重复收藏" in out
    assert "第 1 组：3 条收藏指向同一个链接，其中 2 条重复" in out
    assert "  归一化链接：https://example.com/article?id=42" in out
    assert "  组内被忽略的跟踪参数：utm_medium、utm_source、fbclid" in out
    assert "  [建议保留] 文章" in out
    assert "    文件夹：书签栏" in out
    assert f"    收藏时间：{_time(200)}" in out
    assert "    原始链接：http://example.com/article/?id=42" in out
    assert "  [重复收藏] 文章（邮件版）" in out
    assert "    已忽略跟踪参数：utm_medium" in out
    assert "    原始链接：https://example.com/article?utm_medium=email&id=42" in out
    assert "  [重复收藏] 文章（跟踪版）" in out
    assert "    已忽略跟踪参数：utm_source、fbclid" in out
    assert "    原始链接：https://example.com/article?id=42&utm_source=wechat&fbclid=xyz" in out
    assert "第 2 组：2 条收藏指向同一个链接，其中 1 条重复" in out
    assert "  归一化链接：https://example.com/guide" in out
    assert "  组内被忽略的跟踪参数：（无）" in out
    assert "  [建议保留] 旧指南" in out
    assert "  [重复收藏] 指南" in out
    assert "提示：本工具只读解析收藏文件，只列出重复组和建议保留的收藏，不会修改收藏文件，也不会删除任何书签。" in out

    assert bookmarks.read_bytes() == before_bytes
    assert bookmarks.stat().st_mtime_ns == before_mtime
    assert sorted(path.name for path in tmp_path.iterdir()) == before_entries


def test_reads_stdin_when_file_is_omitted(monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", io.StringIO(SAMPLE_HTML))

    exit_code = main([])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert captured.err == ""
    assert "收藏文件：标准输入" in captured.out
    assert "发现 2 组重复链接：涉及 5 条收藏，其中 3 条是重复收藏" in captured.out


def test_explicit_dash_reads_stdin(monkeypatch, capsys):
    monkeypatch.setattr(
        sys,
        "stdin",
        io.StringIO(
            "<DL><A HREF='https://example.com/a?utm_source=x'>A</A>"
            "<A HREF='https://example.com/a'>A clean</A></DL>"
        ),
    )

    exit_code = main(["-"])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert "收藏文件：标准输入" in captured.out
    assert "发现 1 组重复链接：涉及 2 条收藏，其中 1 条是重复收藏" in captured.out
    assert "  归一化链接：https://example.com/a" in captured.out
    assert "  [建议保留] A clean" in captured.out
    assert "  [重复收藏] A" in captured.out


def test_no_duplicates(monkeypatch, capsys):
    html = (
        "<DL><A HREF='https://example.com/a'>A</A>"
        "<A HREF='https://example.com/b'>B</A></DL>"
    )
    monkeypatch.setattr(sys, "stdin", io.StringIO(html))

    exit_code = main([])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert captured.err == ""
    assert "解析收藏：共 2 条链接（全部为 http/https 有效链接）" in captured.out
    assert "没有发现重复链接。" in captured.out
    assert "第 1 组" not in captured.out


def test_no_valid_links_and_empty_input(monkeypatch, capsys):
    monkeypatch.setattr(
        sys, "stdin", io.StringIO("<DL><A HREF='javascript:void(0)'>Bookmarklet</A></DL>")
    )
    assert main([]) == 0
    captured = capsys.readouterr()
    assert "解析收藏：共 1 条链接（http/https 有效 0 条，跳过非 http/https 或无效链接 1 条）" in captured.out
    assert "没有找到可分析的 http/https 收藏链接。" in captured.out

    monkeypatch.setattr(sys, "stdin", io.StringIO(""))
    assert main([]) == 0
    captured = capsys.readouterr()
    assert "解析收藏：共 0 条链接" in captured.out
    assert "没有找到可分析的 http/https 收藏链接。" in captured.out


def test_utf8_bom_and_gbk_encoding(tmp_path, capsys):
    html = (
        "<DL><A HREF='https://example.com/a?utm_source=x'>带跟踪</A>"
        "<A HREF='https://example.com/a'>干净链接</A></DL>"
    )
    bom_file = tmp_path / "bom.html"
    bom_file.write_bytes(html.encode("utf-8-sig"))
    assert main([str(bom_file)]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert "  [建议保留] 干净链接" in captured.out

    gbk_file = tmp_path / "gbk.html"
    gbk_file.write_bytes(html.encode("gbk"))
    assert main([str(gbk_file)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "无法用编码 utf-8-sig 解码文件" in captured.err

    assert main(["--encoding", "gbk", str(gbk_file)]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert "  [建议保留] 干净链接" in captured.out


def test_missing_file_directory_and_unknown_encoding(tmp_path, capsys):
    exit_code = main(["no-such-file.html"])
    captured = capsys.readouterr()
    assert exit_code == 1
    assert captured.out == ""
    assert "找不到文件" in captured.err

    exit_code = main([str(tmp_path)])
    captured = capsys.readouterr()
    assert exit_code == 1
    assert captured.out == ""
    assert "不是文件" in captured.err

    sample = tmp_path / "bookmarks.html"
    sample.write_text(SAMPLE_HTML, encoding="utf-8")
    exit_code = main(["--encoding", "no-such-encoding", str(sample)])
    captured = capsys.readouterr()
    assert exit_code == 1
    assert "未知编码" in captured.err


def test_help(capsys):
    with pytest.raises(SystemExit) as exc_info:
        main(["--help"])

    captured = capsys.readouterr()
    assert exc_info.value.code == 0
    assert "usage: link-dedup" in captured.out
    assert "--encoding" in captured.out
    assert "不会修改收藏文件" in captured.out
