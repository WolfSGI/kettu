from http import HTTPStatus


REDIRECT_STATUSES = frozenset(
    (
        HTTPStatus.MULTIPLE_CHOICES,
        HTTPStatus.MOVED_PERMANENTLY,
        HTTPStatus.FOUND,
        HTTPStatus.SEE_OTHER,
        HTTPStatus.USE_PROXY,
        HTTPStatus.TEMPORARY_REDIRECT,
        HTTPStatus.PERMANENT_REDIRECT,
    )
)

EMPTY_STATUSES = frozenset(
    (
        HTTPStatus.CONTINUE,
        HTTPStatus.SWITCHING_PROTOCOLS,
        HTTPStatus.PROCESSING,
        HTTPStatus.EARLY_HINTS,
        HTTPStatus.NO_CONTENT,
        HTTPStatus.RESET_CONTENT,
        HTTPStatus.NOT_MODIFIED,
    )
)

# These headers have a single value: merging several ones with a comma would
# make them invalid. The names are in the form used by `ResponseHeaders`.
SINGLE_VALUE_HEADERS = frozenset(
    (
        "Age",
        "Content-Length",
        "Content-Location",
        "Content-Range",
        "Content-Type",
        "Date",
        "Etag",
        "Expires",
        "Last-Modified",
        "Location",
        "Retry-After",
        "Server",
        "Set-Cookie",
    )
)
