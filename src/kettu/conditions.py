from datetime import datetime, timezone
from http import HTTPStatus
from kettu.exceptions import ParsingException
from kettu.headers.etag import ANY, ETag, ETags
from kettu.request import RequestHeaders


def match_etag(etags: ETags, etag: ETag | None, *, weak: bool) -> bool:
    if etag is None:
        # The wildcard only asks for a content, whatever its version is.
        return ANY in etags
    return etags.match(etag, weak=weak)


def is_modified_since(last_modified: datetime, since: datetime) -> bool:
    if last_modified.tzinfo is None:
        # The same as when the date is written.
        last_modified = last_modified.replace(tzinfo=timezone.utc)
    # The dates of HTTP have no fraction of a second.
    return last_modified.replace(microsecond=0) > since


def evaluate_conditions(
        headers: RequestHeaders,
        method: str,
        etag: ETag | None = None,
        last_modified: datetime | None = None
) -> HTTPStatus | None:
    """Evaluate the conditions of a request, for a content that exists.

    304 means that the client already has this version, and 412 that it knows
    another one: its request must not be processed. None is the usual case.

    The order is the one of RFC 9110 § 13.2.2. `If-Range` is left out: it only
    matters to a framework that supports `Range`.
    """
    is_read = method in ("GET", "HEAD")

    if headers.if_match is not None:
        if not match_etag(headers.if_match, etag, weak=False):
            return HTTPStatus.PRECONDITION_FAILED
    elif last_modified is not None:
        try:
            since = headers.if_unmodified_since
        except ParsingException:
            # RFC 9110 § 13.1.4 : a malformed date is ignored.
            since = None
        if since is not None and is_modified_since(last_modified, since):
            return HTTPStatus.PRECONDITION_FAILED

    if headers.if_none_match is not None:
        # The date is less precise: it is then ignored.
        if match_etag(headers.if_none_match, etag, weak=True):
            if is_read:
                return HTTPStatus.NOT_MODIFIED
            return HTTPStatus.PRECONDITION_FAILED
    elif is_read and last_modified is not None:
        try:
            since = headers.if_modified_since
        except ParsingException:
            since = None
        if since is not None and not is_modified_since(last_modified, since):
            return HTTPStatus.NOT_MODIFIED
    return None
