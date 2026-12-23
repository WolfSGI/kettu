import pytest
from kettu.exceptions import ParsingException
from kettu.headers.utils import parse_host


def test_host():
    hostname, port = parse_host('www.google.com')
    assert (hostname, port) == ("www.google.com", None)
    hostname, port = parse_host('google.com:80')
    assert (hostname, port) == ("google.com", 80)
    hostname, port = parse_host('test.google.com:443')
    assert (hostname, port) == ("test.google.com", 443)


def test_host_ipv4():
    hostname, port = parse_host('127.0.0.1')
    assert (hostname, port) == ("127.0.0.1", None)
    hostname, port = parse_host('192.168.1.99:80')
    assert (hostname, port) == ("192.168.1.99", 80)
    hostname, port = parse_host('10.0.0.5:443')
    assert (hostname, port) == ("10.0.0.5", 443)


def test_host_ipv6():
    hostname, port = parse_host('[fe80::ca1f:eaff:fe69:2501]')
    assert (hostname, port) == ("[fe80::ca1f:eaff:fe69:2501]", None)
    hostname, port = parse_host('[2a01:8790:16d:0:218:de87:164:8745]:80')
    assert (hostname, port) == ("[2a01:8790:16d:0:218:de87:164:8745]", 80)
    hostname, port = parse_host('[::1]:5555')
    assert (hostname, port) == ("[::1]", 5555)


def test_host_empty_port():
    # The port is optional, even after the colon.
    assert parse_host('example.com:') == ('example.com', None)
    assert parse_host('[::1]:') == ('[::1]', None)


@pytest.mark.parametrize('value', [
    'a:abc', 'a:80:90', 'a:99999', '[::1]:abc', 'a:' + '9' * 5000])
def test_host_malformed_port(value):
    with pytest.raises(ParsingException) as exc:
        parse_host(value)
    assert str(exc.value) == 'Port is malformed.'


def test_host_name():
    assert parse_host('my_app:8000') == ('my_app', 8000)
    # The names are case-insensitive.
    assert parse_host('Example.COM') == ('example.com', None)


@pytest.mark.parametrize('value', [
    '', ':80', 'evil.com/path', 'user@host', '<script>', 'a, b', 'a\n',
    'caf\xe9.fr', 'a:+80', '[::1', '[::1]x', '[]', '[zz]',
])
def test_host_malformed(value):
    with pytest.raises(ParsingException) as exc:
        parse_host(value)
    assert str(exc.value) == 'Host is malformed.'
