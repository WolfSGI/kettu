import re
from collections.abc import Iterable, Iterator
from typing import NamedTuple
from kettu.exceptions import ParsingException, RangeNotSatisfiable


_range_spec = re.compile(r"([0-9]*)-([0-9]*)")


def parse_range(value: str) -> tuple[int, int]:
    """Parse a single range.

    '0-99' gives (0, 99), '100-' gives (100, -1) and '-100' gives (-100, -1).
    """
    matched = _range_spec.fullmatch(value.strip())
    if matched is None:
        raise ParsingException("Range is malformed.")

    first, last = matched.groups()
    if not first and not last:
        raise ParsingException("Range offsets are missing.")

    try:
        start = int(first) if first else -int(last)
        stop = int(last) if first and last else -1
    except ValueError as exc:
        # Python limits the number of digits it converts.
        raise ParsingException("Range is malformed.") from exc

    if not first and start == 0:
        raise ParsingException("Range is malformed.")
    if first and last and stop < start:
        raise ParsingException("Range is malformed.")
    return start, stop


def consolidate_ranges(
        ranges: Iterable[tuple[int, int]]
) -> Iterator[tuple[int, int]]:
    ordered = iter(sorted(ranges))
    current_start, current_stop = next(ordered)
    for start, stop in ordered:
        if start > current_stop + 1:
            # Gap between segments: output current segment and start a new one.
            yield current_start, current_stop
            current_start, current_stop = start, stop
        else:
            # Segments adjacent or overlapping: merge.
            current_stop = max(current_stop, stop)
    yield current_start, current_stop


class Ranges(NamedTuple):
    """The ranges of a `Range` header.

    The unit is not checked: the framework must ignore the ones it does not
    support (RFC 9110 § 14.2).
    """

    unit: str
    values: tuple[tuple[int, int], ...]

    def resolve(self, size: int, merge: bool = False) -> 'Ranges':
        """Compute the actual offsets, both inclusive, for a given size.

        The ranges starting after the end are discarded. If none is left,
        `RangeNotSatisfiable` is raised.
        """
        ranges = []
        for first, last in self.values:
            if first < 0:
                # Suffix: the last N bytes.
                first = max(size + first, 0)
            if first >= size:
                continue
            if last == -1 or last >= size:
                last = size - 1
            ranges.append((first, last))
        if not ranges:
            raise RangeNotSatisfiable(size)
        if merge:
            ranges = list(consolidate_ranges(ranges))
        return self._replace(values=tuple(ranges))

    @classmethod
    def from_string(cls, value: str) -> "Ranges":
        unit, separator, values = value.partition('=')
        if not separator:
            raise ParsingException("Missing range unit, e.g. 'bytes='")
        return cls(
            unit=unit.strip().lower(),
            values=tuple(parse_range(spec) for spec in values.split(','))
        )
