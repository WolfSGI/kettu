import math
import urllib.parse
from collections.abc import Callable, Sequence, Set
from typing import Any, Literal, TypeVar, overload
from frozendict import frozendict
from kettu.exceptions import ParsingException


D = TypeVar("D")

MISSING: Any = object()


class Query(frozendict[str, Sequence[str]]):
    TRUE_STRINGS: Set[str] = frozenset(("t", "true", "yes", "1", "on"))
    FALSE_STRINGS: Set[str] = frozenset(("f", "false", "no", "0", "off"))
    NONE_STRINGS: Set[str] = frozenset(("n", "none", "null"))

    @overload
    def get(self, name: str) -> str | None: ...

    @overload
    def get(self, name: str, default: D) -> str | D: ...

    def get(self, name: str, default: Any = None) -> Any:
        """Return the first value of the found list."""
        return super().get(name, [default])[0]

    def getlist(self, name: str) -> Sequence[str]:
        """Return the value list"""
        return super().get(name, [])

    def _cast(
            self,
            key: str,
            caster: Callable[[str], Any],
            expected: str,
            default: Any
    ) -> Any:
        if key not in self and default is not MISSING:
            return default
        value = self[key][0]
        try:
            return caster(value)
        except ValueError as exc:
            # The value comes from the client: it is not in the message.
            raise ParsingException(
                f"Query parameter {key!r} is not {expected}.") from exc

    def _to_bool(self, value: str) -> bool | None:
        value = value.lower()
        # The presence of a parameter without a value is enough: '?flag'.
        if not value or value in self.TRUE_STRINGS:
            return True
        if value in self.FALSE_STRINGS:
            return False
        if value in self.NONE_STRINGS:
            return None
        raise ValueError(value)

    def _to_float(self, value: str) -> float:
        number = float(value)
        # 'nan', 'inf', or a number that is too large, like '1e400'.
        if not math.isfinite(number):
            raise ValueError(value)
        return number

    @overload
    def as_bool(self, key: str) -> bool | None: ...

    @overload
    def as_bool(self, key: str, default: D) -> bool | None | D: ...

    def as_bool(self, key: str, default: Any = MISSING) -> Any:
        """Cast the first value. `KeyError` is raised if the parameter is
        missing and has no default, `ParsingException` if it is malformed.
        """
        return self._cast(key, self._to_bool, "a boolean", default)

    @overload
    def as_int(self, key: str) -> int: ...

    @overload
    def as_int(self, key: str, default: D) -> int | D: ...

    def as_int(self, key: str, default: Any = MISSING) -> Any:
        """Cast the first value, with the same errors as `as_bool`."""
        return self._cast(key, int, "an integer", default)

    @overload
    def as_float(self, key: str) -> float: ...

    @overload
    def as_float(self, key: str, default: D) -> float | D: ...

    def as_float(self, key: str, default: Any = MISSING) -> Any:
        """Cast the first value, with the same errors as `as_bool`."""
        return self._cast(key, self._to_float, "a number", default)

    @classmethod
    def from_string(
        cls,
        value: str,
        keep_blank_values: bool = True,
        strict_parsing: bool = False,
        encoding: str = "utf-8",
        errors: Literal["strict", "replace", "ignore"] = "replace",
        max_num_fields: int | None = None,
        separator: str = "&",
    ) -> "Query":
        if not value:
            return cls()
        try:
            fields = urllib.parse.parse_qs(
                value,
                keep_blank_values=keep_blank_values,
                strict_parsing=strict_parsing,
                encoding=encoding,
                errors=errors,
                max_num_fields=max_num_fields,
                separator=separator,
            )
        except ValueError as exc:
            raise ParsingException("Query string is malformed.") from exc
        return cls((key, tuple(val)) for key, val in fields.items())
