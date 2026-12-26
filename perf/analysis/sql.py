"""SQL text that is safe to show.

The evidence should hold no literals already. This is the second barrier, so where PostgreSQL's
syntax is unclear it removes too much rather than too little.
"""

import re

# An unclosed string or comment runs to the end of the statement. Comments nest in PostgreSQL, so
# everything from the first opening to the last closing goes. Possessive quantifiers rule out
# backtracking.
_TOKEN = re.compile(
    r"""
      (?P<comment> --[^\n]*+ | /\*.*\*/ | /\*.*+ )
    | (?P<literal>
          [eE]'(?:[^'\\]++|\\.|'')*+(?:'|\\?\Z)
        | '(?:[^']++|'')*+(?:'|\Z)
        | \$(?P<tag>(?:[^\W\d]\w*+)?)\$.*?(?:\$(?P=tag)\$|\Z)
        | \.?\d[\w.]*+
      )
    | "(?:[^"]++|"")*+"         # quoted identifier
    | [^\W\d][\w$]*+            # identifier or keyword
    | \$\d++                    # placeholder
    """,
    re.VERBOSE | re.DOTALL,
)


def without_literals(statement: str) -> str:
    """The statement on one line, without comments and with `?` for every literal."""
    return " ".join(_TOKEN.sub(_replace, statement).split())


def shorten(text: str, limit: int) -> str:
    return text if len(text) <= limit else f"{text[: limit - 3]}..."


def _replace(token: re.Match[str]) -> str:
    if token["comment"] is not None:
        return " "
    return "?" if token["literal"] is not None else token[0]
