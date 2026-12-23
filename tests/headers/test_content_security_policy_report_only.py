import pytest
from kettu.response import ResponseHeaders


NAME = 'Content-Security-Policy-Report-Only'


def test_content_security_policy_report_only_property():
    headers = ResponseHeaders()
    assert not headers.content_security_policy_report_only

    value = "default-src 'self'; report-to csp"
    headers.content_security_policy_report_only = value
    assert headers.content_security_policy_report_only == value
    assert headers[NAME] == value
    assert list(headers.items()) == [(NAME.lower(), value)]

    headers.content_security_policy_report_only = None
    assert NAME not in headers


def test_content_security_policy_report_only_is_separate():
    # The enforced policy and the tested one can be sent together.
    headers = ResponseHeaders()
    headers.content_security_policy = "default-src 'self'"
    headers.content_security_policy_report_only = "default-src 'none'"
    assert headers.content_security_policy == "default-src 'self'"
    assert headers.content_security_policy_report_only == "default-src 'none'"


def test_content_security_policy_report_only_add_keeps_both_policies():
    headers = ResponseHeaders()
    headers.add(NAME, "default-src 'self'")
    headers.add(NAME, "img-src 'none'")
    assert headers.content_security_policy_report_only == (
        "default-src 'self', img-src 'none'")


def test_content_security_policy_report_only_injection():
    headers = ResponseHeaders()
    with pytest.raises(ValueError):
        headers.content_security_policy_report_only = (
            "default-src 'self'\r\nX-Evil: 1")
    assert NAME not in headers
