from __future__ import annotations

import pytest

from link_dedup import is_tracking_param, normalize_url


def test_normalize_strips_tracking_sorts_params_and_keeps_fragment():
    result = normalize_url(
        "HTTPS://Example.COM:443/article/?b=2&utm_source=newsletter&a=1&fbclid=xyz#part"
    )
    assert result == (
        "https://example.com/article?a=1&b=2#part",
        ("utm_source", "fbclid"),
    )


def test_http_https_default_ports_and_trailing_slash_normalize_same():
    assert normalize_url("http://example.com:80/page") == (
        "https://example.com/page",
        (),
    )
    assert normalize_url("https://example.com/page/") == (
        "https://example.com/page",
        (),
    )
    assert normalize_url("https://example.com") == ("https://example.com/", ())
    assert normalize_url("https://example.com/") == ("https://example.com/", ())
    assert normalize_url("https://example.com:8443/page") == (
        "https://example.com:8443/page",
        (),
    )


def test_www_and_fragments_are_preserved():
    with_www = normalize_url("https://www.example.com/page")
    without_www = normalize_url("https://example.com/page")
    assert with_www != without_www

    with_fragment = normalize_url("https://example.com/page#section")
    without_fragment = normalize_url("https://example.com/page")
    assert with_fragment != without_fragment


def test_tracking_params_are_case_insensitive_and_prefix_based():
    result = normalize_url(
        "https://example.com/p?id=42&UTM_Source=x&GCLID=1&_ga=2&_gac_client=3"
        "&mtm_campaign=c&hsa_cam=h&vd_source=v&spm=s&si=abc&b=2&a=1"
        "&pk_campaign=pk&mkt_tok=mt"
    )
    assert result == (
        "https://example.com/p?a=1&b=2&id=42",
        (
            "UTM_Source",
            "GCLID",
            "_ga",
            "_gac_client",
            "mtm_campaign",
            "hsa_cam",
            "vd_source",
            "spm",
            "si",
            "pk_campaign",
            "mkt_tok",
        ),
    )


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("utm_source", True),
        ("UTM_MEDIUM", True),
        ("gclid", True),
        ("fbclid", True),
        ("mtm_source", True),
        ("hsa_ad", True),
        ("_gac_123", True),
        ("id", False),
        ("page", False),
        ("ref", False),
        ("source", False),
        ("from", False),
    ],
)
def test_is_tracking_param(name, expected):
    assert is_tracking_param(name) is expected


def test_duplicate_tracking_param_name_is_recorded_once():
    assert normalize_url("https://example.com/p?utm_source=a&utm_source=b&id=1") == (
        "https://example.com/p?id=1",
        ("utm_source",),
    )


def test_meaningful_params_are_sorted_and_blank_values_kept():
    assert normalize_url("https://example.com/p?b=&a=2&a=1") == (
        "https://example.com/p?a=1&a=2&b=",
        (),
    )


@pytest.mark.parametrize(
    "href",
    [
        "",
        "   ",
        "not a url",
        "javascript:alert(1)",
        "chrome://bookmarks/",
        "file:///tmp/a.html",
        "mailto:a@example.com",
        "ftp://example.com/a",
        "place:type=6",
        "https://",
        "https://example.com:bad/",
        "http://[bad",
    ],
)
def test_non_http_and_invalid_urls_return_none(href):
    assert normalize_url(href) is None


def test_ipv6_and_unicode_host():
    assert normalize_url("https://[2001:DB8::1]:443/a") == (
        "https://[2001:db8::1]/a",
        (),
    )
    assert normalize_url("https://例子.测试/路径") == (
        "https://例子.测试/路径",
        (),
    )
