import re
from base64 import b64decode
from typing import NamedTuple
from kettu.exceptions import ParsingException


# The value is either a quoted string or anything up to the next comma.
auth_params_reg = re.compile(
    r'(?<![\w*-])([\w*-]+)[ \t]*=[ \t]*(?:"((?:[^"\\]|\\.)*)"|([^\s,"]*))',
    re.ASCII
)


class BasicAuthParams(NamedTuple):
    username: str
    password: str

    @classmethod
    def from_string(cls, value: str) -> 'BasicAuthParams':
        """Decode the credentials of a 'basic' scheme (RFC 7617)."""
        try:
            decoded = b64decode(value, validate=True).decode("utf-8")
        except ValueError as exc:
            raise ParsingException("Credentials are malformed.") from exc
        username, separator, password = decoded.partition(":")
        if not separator:
            raise ParsingException("Credentials are malformed.")
        return cls(username, password)


class DigestAuthParams(NamedTuple):
    realm: str | None = None
    username: str | None = None
    uri: str | None = None
    algorithm: str | None = None
    nonce: str | None = None
    nc: str | None = None
    cnonce: str | None = None
    qop: str | None = None
    response: str | None = None
    opaque: str | None = None
    userhash: str = "false"

    @classmethod
    def from_string(cls, value: str) -> 'DigestAuthParams':
        # RFC 7616 § 3.4 : the unknown parameters must be ignored.
        params = {}
        for name, quoted, token in auth_params_reg.findall(value):
            name = name.lower()
            if name in cls._fields:
                params[name] = quoted or token
        return cls(**params)


class Authorization(NamedTuple):
    scheme: str
    credentials: str | DigestAuthParams

    @classmethod
    def from_string(cls, value: str) -> 'Authorization':
        scheme, _, credentials = value.strip(' ').partition(' ')
        scheme = scheme.lower()
        if scheme == "digest":
            return cls(scheme, DigestAuthParams.from_string(credentials))
        return cls(scheme, credentials.strip())
