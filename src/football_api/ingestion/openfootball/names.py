"""Player-name normalisation. See design.md, "Players — squads first"."""

import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher

_UPPER_WORD_RE = re.compile(r"^[^a-z]*[A-Z][^a-z]*$")
_SHIRT_SUFFIX_RE = re.compile(r" \(\d+\)$")


def with_shirt(name: str, shirt_number: int | None) -> str:
    """The listed name of one of two players a squad lists under one name: `Pak Nam Chol (4)` (squad-file-rows D4)."""
    return f"{name} ({shirt_number})"


def without_shirt(listed: str) -> str:
    """The name a listed name stands for, without the shirt number `with_shirt` adds."""
    return _SHIRT_SUFFIX_RE.sub("", listed)


@dataclass(frozen=True)
class PersonName:
    display: str
    given: str | None = None
    family: str | None = None


def _title(word: str) -> str:
    # Title-case each hyphen/apostrophe part: DEWSBURY-HALL → Dewsbury-Hall, N'GOLO → N'Golo.
    return re.sub(r"[^\W\d_]+", lambda m: m.group(0).capitalize(), word.lower())


def split_capitalised(raw: str) -> PersonName:
    """Split a capitalised-surname name (`Lionel MESSI`) without storing the capitals.

    Trailing all-caps words are the family name. A name written entirely in capitals
    (`MARQUINHOS`, `NUNO MENDES`) is a known-as name: display only, no split.
    """
    words = raw.split()
    family_start = len(words)
    while family_start > 0 and _UPPER_WORD_RE.match(words[family_start - 1]):
        family_start -= 1
    display = " ".join(_title(w) if _UPPER_WORD_RE.match(w) else w for w in words)
    if family_start == 0 or family_start == len(words):
        return PersonName(display=display)
    return PersonName(
        display=display,
        given=" ".join(words[:family_start]),
        family=" ".join(_title(w) for w in words[family_start:]),
    )


# Words too common in names to pair two players on their own.
PARTICLES = frozenset(
    "al el de da das do dos du van von der den di del della la le ben bin abu ibn jr junior filho neto mc mac".split()
)
# Letters NFKD doesn't fold to ASCII.
_LETTERS = str.maketrans({"ı": "i", "ł": "l", "Ł": "L", "ø": "o", "Ø": "O", "đ": "d", "Đ": "D", "ð": "d", "þ": "th", "æ": "ae", "Æ": "AE", "ß": "ss", "œ": "oe"})
# German umlauts are also written with an `e`: Hügi, HUEGI.
_UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue"})
SIMILAR = 0.7  # least similarity of two names for a close spelling (`similarity`)


def words(name: str, *, umlauts: bool = False) -> list[str]:
    """Lowercase ASCII words: accents folded, punctuation and the captain mark dropped."""
    name = name.translate(_UMLAUTS) if umlauts else name
    folded = unicodedata.normalize("NFKD", name.translate(_LETTERS)).encode("ascii", "ignore").decode().lower()
    folded = re.sub(r"\(\s*c\s*\)|\[\s*c\s*\]", " ", folded)
    return [w for w in re.split(r"[^a-z]+", folded) if w]


def similarity(a: str, b: str) -> float:
    """How alike two names are: each word of the shorter name against its closest word in the
    other, averaged (`Jose JOVEL` and `José Francisco Jovel` 1.0, `Oleg GUSEV` and `Oleh Husyev` 0.74)."""
    wa = [w for w in words(a, umlauts=True) if w not in PARTICLES]
    wb = [w for w in words(b, umlauts=True) if w not in PARTICLES]
    if not wa or not wb:
        return 0.0
    short, long = sorted((wa, wb), key=len)
    return sum(max(SequenceMatcher(None, x, y).ratio() for y in long) for x in short) / len(short)


def fold(name: str) -> str:
    """Case- and accent-insensitive comparison key: `Suárez` == `SUAREZ`, `Mæhle` == `Maehle`."""
    decomposed = unicodedata.normalize("NFKD", name.translate(_LETTERS))
    stripped = "".join(c for c in decomposed if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", stripped.casefold()).strip()


def short_name_matches(short: str, full: str) -> bool:
    """True when `short` names the same person as `full`, aligned from the surname.

    Each token of `short`, right-aligned against `full`, must be equal after folding,
    or be an abbreviation (`La.`) of the corresponding token: `Koulibaly` and
    `La. Martínez` match `Kalidou Koulibaly` and `Lautaro Martínez`.
    """
    raw_tokens = short.split()
    short_tokens = [(fold(t), t.endswith(".")) for t in raw_tokens]
    short_tokens = [(t, abbrev) for t, abbrev in short_tokens if t]
    full_tokens = fold(full).split()
    if not short_tokens or len(short_tokens) > len(full_tokens):
        return False
    for (token, abbrev), target in zip(reversed(short_tokens), reversed(full_tokens)):
        if token != target and not (abbrev and target.startswith(token)):
            return False
    return True
