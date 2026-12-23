import re
from enum import Enum

# RFC 9110 § 12.4.2 : from 0 to 1, with up to 3 optional decimals.
# The leading zero is required, but java clients omit it: 'q=.2'
_qvalue = r"(0?\.[0-9]{1,3}|0\.?|1(?:\.0{0,3})?)"
WEIGHT = re.compile(rf"^{_qvalue}$")
WEIGHT_PARAM = re.compile(rf"^q={_qvalue}$", re.IGNORECASE)


class Specificity(int, Enum):
    NONSPECIFIC = 0
    PARTIALLY_SPECIFIC = 1
    SPECIFIC = 2
