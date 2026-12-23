from typing import NamedTuple, Any
from collections.abc import Sequence


class Data(NamedTuple):
    form: Sequence[tuple[str, Any]] | None = None
    # not too specific
    json: int | float | str | dict[str, Any] | list[Any] | None = None
