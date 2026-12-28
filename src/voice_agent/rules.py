"""Plain-code checks that run on every customer reply before the model sees it.

They work even when the model is down or wrong. They prefer a false alarm (a human looks at
a safe case) over a missed danger.
"""

import re

SAFETY = re.compile(
    r"\bburn(ing|t|ed)?\b|\bsmok(e|ing)\b|\bspark(s|ing)?\b|\belectric(al)? shock\b|\bshocks?\b"
    r"|\b(on|caught) fire\b|\bflames?\b|\bgas (leak|smell)|\bsmell of gas\b"
    r"|\bjal(ne|a|i)? (ki|raha|rahi|gaya|gayi)\b|\bdhu?[au]+n?\b|\bchingari|\baag\b|\bcurrent (lag|maar|aa)"
    r"|जलने|जल (रहा|रही|गया|गई)|धुआ|धुएं|चिंगारी|आग|करंट|गैस (की|लीक)",
    re.IGNORECASE,
)

# "Do not call me again" matches. "Do not call before 10 am" does not: the model reads that one.
OPT_OUT = re.compile(
    r"\b(do not|don'?t|never|stop) call(ing)?( me| us| this number)?( again| any ?more| ever)?\s*([.!,]|$)"
    r"|\bremove my number\b|\b(call|phone) mat (kar|kijiye)|\bmat call kar"
    r"|(कॉल|फोन|फ़ोन) मत|दोबारा (कॉल|फोन|फ़ोन) (मत|ना|न) ",
    re.IGNORECASE,
)


def find_danger(text: str) -> str | None:
    """The danger word found in the text, if any."""
    match = SAFETY.search(text)
    return match.group(0) if match else None


def wants_no_calls(text: str) -> bool:
    return bool(OPT_OUT.search(text.replace("’", "'")))
