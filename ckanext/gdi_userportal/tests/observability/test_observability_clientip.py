# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""Client address truncation and the X-Forwarded-For resolution. Host tests."""

from ckanext.gdi_userportal.observability.clientip import (
    client_ip_mode,
    loggable_client_address,
    resolve_client_address,
    trusted_proxy_count,
    truncate_address,
)


def test_ipv4_keeps_the_slash_24():
    assert truncate_address("203.0.113.45") == "203.0.113.0"


def test_ipv4_with_port_is_truncated_without_the_port():
    assert truncate_address("203.0.113.45:5555") == "203.0.113.0"


def test_ipv6_keeps_the_slash_48():
    assert truncate_address("2001:db8:abcd:12:3456::1") == "2001:db8:abcd::"


def test_bracketed_ipv6_with_port():
    assert truncate_address("[2001:db8:abcd:12::9]:443") == "2001:db8:abcd::"


def test_ipv4_mapped_ipv6_is_treated_as_ipv4():
    assert truncate_address("::ffff:203.0.113.45") == "203.0.113.0"


def test_garbage_gives_none():
    for value in ("", "unknown", "not-an-ip", "1.2.3", None, "999.1.1.1", "[::1"):
        assert truncate_address(value) is None, value


def test_modes():
    assert truncate_address("203.0.113.45", "full") == "203.0.113.45"
    assert truncate_address("203.0.113.45", "none") is None


def test_mode_from_environment():
    assert client_ip_mode({}) == "truncate"
    assert client_ip_mode({"LOG_CLIENT_IP_MODE": "FULL"}) == "full"
    assert client_ip_mode({"LOG_CLIENT_IP_MODE": "bogus"}) == "truncate"


def test_trusted_proxy_count_from_environment():
    assert trusted_proxy_count({}) == 1
    assert trusted_proxy_count({"TRUSTED_PROXY_COUNT": "2"}) == 2
    assert trusted_proxy_count({"TRUSTED_PROXY_COUNT": "-3"}) == 0
    assert trusted_proxy_count({"TRUSTED_PROXY_COUNT": "many"}) == 1


def test_one_trusted_proxy_takes_the_last_entry():
    # "a, b, c": the last proxy saw c as its peer, so c is the first hop it did not add
    assert resolve_client_address(["198.51.100.7, 10.0.0.2, 10.0.0.9"], "10.0.0.1", 1) == "10.0.0.9"


def test_two_trusted_proxies_skip_two_entries():
    assert resolve_client_address(["198.51.100.7, 10.0.0.2, 10.0.0.9"], "10.0.0.1", 2) == "10.0.0.2"


def test_zero_trusted_proxies_ignores_the_header():
    assert resolve_client_address(["198.51.100.7"], "10.0.0.1", 0) == "10.0.0.1"


def test_missing_header_uses_remote_addr():
    assert resolve_client_address([], "10.0.0.1", 1) == "10.0.0.1"


def test_fewer_entries_than_trusted_proxies_uses_remote_addr():
    assert resolve_client_address(["198.51.100.7"], "10.0.0.1", 2) == "10.0.0.1"


def test_unparseable_entry_falls_back_to_remote_addr():
    assert resolve_client_address(["198.51.100.7, nonsense"], "10.0.0.1", 1) == "10.0.0.1"


def test_several_header_lines_are_joined_in_order():
    assert resolve_client_address(["198.51.100.7", "10.0.0.2, 10.0.0.9"], "10.0.0.1", 1) == "10.0.0.9"


def test_loggable_address_is_truncated_under_the_mode():
    env = {"TRUSTED_PROXY_COUNT": "1"}
    assert loggable_client_address(["198.51.100.7, 10.0.0.2"], "10.0.0.1", env) == "10.0.0.0"
    assert loggable_client_address(["198.51.100.7, 10.0.0.2"], "10.0.0.1", dict(env, LOG_CLIENT_IP_MODE="none")) is None
