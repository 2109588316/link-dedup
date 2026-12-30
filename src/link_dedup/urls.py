"""URL 归一化与跟踪参数清理。"""

from __future__ import annotations

from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

TRACKING_PREFIXES = ("utm_", "_gac_", "mtm_", "hsa_")

TRACKING_PARAMS = frozenset(
    {
        # 广告点击 / 渠道标识
        "gclid", "gbraid", "wbraid", "dclid", "fbclid", "msclkid", "twclid",
        "ttclid", "yclid", "li_fat_id", "igshid", "irclickid", "rb_clickid",
        "wickedid", "s_cid", "sc_cid", "epik", "grsrcid",
        # 邮件营销 / 分析
        "mc_cid", "mc_eid", "mkt_tok", "vero_id", "oly_enc_id", "oly_anon_id",
        "_hsenc", "_hsmi", "hsctatracking", "_ga", "_gl",
        # 平台分享 / 推荐跟踪
        "spm", "scm", "vd_source", "si", "share_source", "share_medium",
        "share_plat", "share_session_id", "share_tag", "share_times",
        "share_from", "ns_mchannel", "ns_source", "ns_campaign", "ns_linkname",
        "cmpid",
        # Matomo / Piwik 常见参数
        "pk_campaign", "pk_kwd", "pk_source", "pk_medium", "pk_content", "pk_cid",
    }
)


def is_tracking_param(name: str) -> bool:
    """参数名是否属于要忽略的跟踪参数（不区分大小写）。"""
    lowered = name.lower()
    return lowered in TRACKING_PARAMS or lowered.startswith(TRACKING_PREFIXES)


def normalize_url(href: str) -> tuple[str, tuple[str, ...]] | None:
    """归一化 http/https 链接，返回（归一化链接，被忽略的跟踪参数名）。

    不是有效的 http/https 链接时返回 None。
    """
    raw = href.strip()
    if not raw:
        return None

    try:
        parsed = urlsplit(raw)
        scheme = parsed.scheme.lower()
        if scheme not in ("http", "https"):
            return None
        hostname = parsed.hostname
        port = parsed.port
    except ValueError:
        return None

    if not hostname:
        return None

    host = hostname.lower().rstrip(".")
    if not host:
        return None
    if ":" in host:
        host = f"[{host}]"

    netloc = host
    if port is not None and port not in (80, 443):
        netloc = f"{host}:{port}"

    path = parsed.path or "/"
    if path != "/":
        path = path.rstrip("/") or "/"

    removed: list[str] = []
    kept_pairs: list[tuple[str, str]] = []
    for key, value in parse_qsl(parsed.query, keep_blank_values=True):
        if is_tracking_param(key):
            if key not in removed:
                removed.append(key)
        else:
            kept_pairs.append((key, value))

    kept_pairs.sort(key=lambda pair: (pair[0], pair[1]))
    query = urlencode(kept_pairs)
    normalized = urlunsplit(("https", netloc, path, query, parsed.fragment))
    return normalized, tuple(removed)
