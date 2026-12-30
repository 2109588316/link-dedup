# link-dedup

一个只读的浏览器收藏链接去重报告小工具：读取你从浏览器导出的书签 HTML 文件，忽略常见的跟踪参数后判断哪些链接指向同一个页面，列出重复组、被忽略的参数，并建议保留哪一条。

**它只输出报告，不会修改收藏文件，也不会删除任何书签。**

## 功能与安全保证

- **完全只读**：没有任何删除、修改或写入参数；不会改动你的书签导出文件，也不会在目录里创建文件。
- **解析浏览器导出格式**：支持 Chrome、Edge、Firefox、Safari 等浏览器导出的 Netscape Bookmark HTML 文件，保留文件夹层级、标题、原始链接和收藏时间。
- **忽略跟踪参数**：比较前会去掉 `utm_*`、`fbclid`、`gclid`、`spm` 等常见跟踪参数，并统一大小写、默认端口、末尾斜杠和参数顺序。
- **重复组清晰**：每组显示归一化后的链接、组内被忽略的跟踪参数，以及每条收藏的标题、文件夹、收藏时间、原始链接和该条被忽略的参数。
- **给出保留建议**：优先保留不带跟踪参数的干净链接；其次收藏时间更早；再按文件夹更浅、有标题、标题更短、路径字典序决定。这只是建议，工具不会替你删除或修改。
- **跳过非网页链接**：`javascript:` 小工具、`chrome://`、`file://`、`mailto:` 等非 http/https 链接以及无效链接会被跳过，并在报告开头显示数量。
- **编码友好**：默认 `utf-8-sig`（自动处理 UTF-8 BOM），也支持 `--encoding gbk` 读取其他编码的文件。
- **零第三方运行时依赖**：只需要 Python 3.10 或更高版本。

## 输入文件

在浏览器的书签管理器里选择“导出书签”，通常会得到一个 `.html` 文件（Netscape Bookmark File Format），内容大致如下：

```html
<!DOCTYPE NETSCAPE-Bookmark-file-1>
<TITLE>Bookmarks</TITLE>
<H1>Bookmarks</H1>
<DL><p>
    <DT><H3>书签栏</H3>
    <DL><p>
        <DT><A HREF="https://example.com/article?utm_source=wechat" ADD_DATE="1793500000">文章标题</A>
    </DL><p>
</DL><p>
```

解析说明：

- 支持任意层级的 `<H3>` 文件夹嵌套，并记录每条书签所在文件夹路径。
- 支持 HTML 实体解码（如链接里的 `&amp;`、标题里的 `&amp;`）和空白折叠。
- `ADD_DATE` 支持秒级、毫秒级和微秒级 Unix 时间戳；没有或无法解析时显示“未知”。
- 只分析 `http://` 和 `https://` 链接；其他协议或空链接、无效链接计入“跳过”数量。

## URL 归一化与判重规则

两条收藏归一化后的链接完全相同，就会归入同一组：

- 协议和域名转小写；`http://` 和 `https://` 视为同一页面（统一按 `https` 归一化）。
- 默认端口 `80` 和 `443` 去掉，其他端口保留。
- 空路径按 `/` 处理；非根路径去掉末尾的 `/`。
- 查询参数中的跟踪参数会被去掉（参数名不区分大小写）；剩余参数按“参数名、参数值”排序，重复参数和空值保留。
- `#` 锚点保留：不同锚点可能指向页面不同位置，不自动合并。
- `www.example.com` 和 `example.com` 不自动合并，避免把不同子域误判成同一页面。
- 路径大小写保留。

### 会被忽略的跟踪参数

- 前缀：`utm_*`、`_gac_*`、`mtm_*`、`hsa_*`
- 广告点击 / 渠道标识：`gclid`、`gbraid`、`wbraid`、`dclid`、`fbclid`、`msclkid`、`twclid`、`ttclid`、`yclid`、`li_fat_id`、`igshid`、`irclickid`、`rb_clickid`、`wickedid`、`s_cid`、`sc_cid`、`epik`、`grsrcid`
- 邮件营销 / 分析：`mc_cid`、`mc_eid`、`mkt_tok`、`vero_id`、`oly_enc_id`、`oly_anon_id`、`_hsenc`、`_hsmi`、`hsctatracking`、`_ga`、`_gl`
- 平台分享 / 推荐跟踪：`spm`、`scm`、`vd_source`、`si`、`share_source`、`share_medium`、`share_plat`、`share_session_id`、`share_tag`、`share_times`、`share_from`、`ns_mchannel`、`ns_source`、`ns_campaign`、`ns_linkname`、`cmpid`
- Matomo / Piwik 常见参数：`pk_campaign`、`pk_kwd`、`pk_source`、`pk_medium`、`pk_content`、`pk_cid`

完整列表见 [`src/link_dedup/urls.py`](src/link_dedup/urls.py)。没有列出的普通参数（例如 `id=42`、`page=2`）会保留参与比较；如果遇到未覆盖的跟踪参数，可以在该文件里补充。

## 建议保留规则

同一组里的收藏按以下顺序排列，排在第一的标为“建议保留”：

1. 链接不带跟踪参数（干净链接）优先；
2. 收藏时间更早优先（缺少收藏时间排在后面）；
3. 所在文件夹层级更浅优先；
4. 有标题优先，其次标题更短优先；
5. 文件夹路径、标题、原始链接按字典序排序，最后按导出顺序。

重复组按“重复收藏条数”从多到少排列；条数相同再按组内总条数、归一化链接排序。

## 安装

需要 Python 3.10 或更高版本。

```bash
git clone https://github.com/2109588316/link-dedup.git
cd link-dedup

python3 -m venv .venv
source .venv/bin/activate  # Windows 使用 .venv\Scripts\activate

python -m pip install -e .
```

安装完成后可以直接使用 `link-dedup` 命令，也可以用 `python -m link_dedup`。如果只想安装而不改动源码，把 `python -m pip install -e .` 换成 `python -m pip install .` 即可。

## 使用方法

```bash
link-dedup bookmarks.html                  # 读取导出的书签文件
cat bookmarks.html | link-dedup            # 从标准输入读取
link-dedup - < bookmarks.html              # 显式使用 - 从标准输入读取
link-dedup --encoding gbk bookmarks.html   # 读取 GBK 编码的文件
```

### 命令行选项

| 选项 | 说明 |
| --- | --- |
| `FILE` | 浏览器导出的书签 HTML 文件路径；省略或写 `-` 时从标准输入读取。 |
| `--encoding ENCODING` | 读取文件时使用的编码，默认 `utf-8-sig`（可自动处理 UTF-8 BOM）；GBK 文件可用 `--encoding gbk`。 |
| `-h`, `--help` | 显示帮助信息。 |

报告打印到标准输出；退出码：正常完成返回 `0`（即使没有重复或跳过了非网页链接）；文件不存在、路径不是文件、编码错误或读取失败返回 `1`。

## 真实例子

下面的例子只在临时目录里创建一个示例书签文件，不会碰真实收藏，命令可以直接复制执行：

```bash
export DEMO=$(mktemp -d)
python3 - <<'PY'
import os
from datetime import datetime
from pathlib import Path

root = Path(os.environ["DEMO"])

def ts(year, month, day, hour=10, minute=0):
    return int(datetime(year, month, day, hour, minute).timestamp())

html = f"""<!DOCTYPE NETSCAPE-Bookmark-file-1>
<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">
<TITLE>Bookmarks</TITLE>
<H1>Bookmarks</H1>
<DL><p>
    <DT><H3>书签栏</H3>
    <DL><p>
        <DT><A HREF="http://example.com/article/?id=42" ADD_DATE="{ts(2026, 11, 1)}">如何整理下载文件夹</A>
        <DT><A HREF="https://example.com/article?id=42&amp;utm_source=wechat&amp;fbclid=xyz" ADD_DATE="{ts(2026, 11, 2)}">如何整理下载文件夹（微信版）</A>
        <DT><A HREF="https://example.com/article?utm_medium=email&amp;id=42" ADD_DATE="{ts(2026, 11, 3)}">如何整理下载文件夹（邮件版）</A>
        <DT><A HREF="https://example.com/guide" ADD_DATE="{ts(2026, 10, 2)}">入门指南</A>
        <DT><H3>技术</H3>
        <DL><p>
            <DT><H3>阅读</H3>
            <DL><p>
                <DT><A HREF="https://example.com/guide" ADD_DATE="{ts(2026, 10, 1)}">入门指南</A>
            </DL><p>
        </DL><p>
        <DT><A HREF="https://example.com/unique" ADD_DATE="{ts(2026, 9, 1)}">只收藏了一次的页面</A>
        <DT><A HREF="javascript:void(0)">小工具书签</A>
    </DL><p>
</DL><p>
"""
(root / "bookmarks.html").write_text(html, encoding="utf-8")
PY

link-dedup "$DEMO/bookmarks.html"
```

输出（临时路径会因机器而异）：

```text
重复收藏报告（只读，不会修改收藏文件）
收藏文件：/tmp/link-dedup-demo.eiceCK/bookmarks.html
解析收藏：共 7 条链接（http/https 有效 6 条，跳过非 http/https 或无效链接 1 条）

建议保留规则：链接不带跟踪参数优先；其次收藏时间更早；再按文件夹更浅、有标题优先、标题更短、路径字典序优先
发现 2 组重复链接：涉及 5 条收藏，其中 3 条是重复收藏

第 1 组：3 条收藏指向同一个链接，其中 2 条重复
  归一化链接：https://example.com/article?id=42
  组内被忽略的跟踪参数：utm_source、fbclid、utm_medium
  [建议保留] 如何整理下载文件夹
    文件夹：书签栏
    收藏时间：2026-11-01 10:00:00
    原始链接：http://example.com/article/?id=42
  [重复收藏] 如何整理下载文件夹（微信版）
    文件夹：书签栏
    收藏时间：2026-11-02 10:00:00
    原始链接：https://example.com/article?id=42&utm_source=wechat&fbclid=xyz
    已忽略跟踪参数：utm_source、fbclid
  [重复收藏] 如何整理下载文件夹（邮件版）
    文件夹：书签栏
    收藏时间：2026-11-03 10:00:00
    原始链接：https://example.com/article?utm_medium=email&id=42
    已忽略跟踪参数：utm_medium

第 2 组：2 条收藏指向同一个链接，其中 1 条重复
  归一化链接：https://example.com/guide
  组内被忽略的跟踪参数：（无）
  [建议保留] 入门指南
    文件夹：书签栏/技术/阅读
    收藏时间：2026-10-01 10:00:00
    原始链接：https://example.com/guide
  [重复收藏] 入门指南
    文件夹：书签栏
    收藏时间：2026-10-02 10:00:00
    原始链接：https://example.com/guide

提示：本工具只读解析收藏文件，只列出重复组和建议保留的收藏，不会修改收藏文件，也不会删除任何书签。
```

结果说明：

- 第 1 组的三个链接去掉 `utm_source`、`fbclid`、`utm_medium` 后都指向 `https://example.com/article?id=42`；`http://`、末尾 `/` 和参数顺序差异也被归一化。第一条链接本身不带跟踪参数，所以被标为“建议保留”。
- 第 2 组的两条收藏都是干净链接，`2026-10-01` 收藏的那条更早，因此被建议保留，即使它所在的文件夹更深。
- `javascript:void(0)` 小工具书签被跳过；`只收藏了一次的页面` 不是重复链接。
- 运行结束后，示例书签文件的内容和修改时间都没有变化。

## 开发与测试

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
pytest
```

测试全部使用临时目录和示例 HTML，不会读取真实书签文件，也不包含私人数据。覆盖 URL 归一化、跟踪参数大小写与前缀、默认端口、锚点和 `www` 保留、非 http/https 跳过、Netscape 书签 HTML 解析（嵌套文件夹、HTML 实体、BOM、时间戳单位、未闭合标签）、重复分组与排序、建议保留的全部并列规则、只读行为、CLI 文件/标准输入、编码和错误处理。当前测试结果：`45 passed`。

## 项目结构

```text
link-dedup/
├── src/link_dedup/
│   ├── __init__.py        # 包导出
│   ├── __main__.py        # python -m link_dedup 入口
│   ├── cli.py             # 命令行参数、输入读取、报告格式化
│   ├── core.py            # 书签 HTML 解析、重复分组、保留建议
│   └── urls.py            # URL 归一化与跟踪参数清理
├── tests/
│   ├── test_cli.py
│   ├── test_core.py
│   └── test_urls.py
├── pyproject.toml
└── README.md
```
