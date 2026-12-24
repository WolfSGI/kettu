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

# The encodings of the browsers: https://encoding.spec.whatwg.org/#encodings
# None of them is slow, unlike 'punycode'. This is a list to choose from:
# nothing here is restricted to it.
WEB_CHARSETS = frozenset(
    (
        "utf-8", "utf-16", "utf-16-be", "utf-16-le", "ascii",
        "iso-8859-1", "iso-8859-2", "iso-8859-3", "iso-8859-4", "iso-8859-5",
        "iso-8859-6", "iso-8859-7", "iso-8859-8", "iso-8859-9", "iso-8859-10",
        "iso-8859-11", "iso-8859-13", "iso-8859-14", "iso-8859-15",
        "iso-8859-16",
        "windows-1250", "windows-1251", "windows-1252", "windows-1253",
        "windows-1254", "windows-1255", "windows-1256", "windows-1257",
        "windows-1258", "cp866", "cp874", "koi8-r", "koi8-u",
        "mac-roman", "mac-cyrillic",
        "gb2312", "gbk", "gb18030", "big5",
        "euc-jp", "iso-2022-jp", "shift-jis", "cp932", "euc-kr",
    )
)
