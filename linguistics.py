"""English text measures. A word is a run of letters, optionally joined by apostrophes."""
from collections import Counter
from pathlib import Path
import re
from statistics import fmean, median, pstdev
from unicodedata import normalize

STOP = frozenset(Path(__file__).with_name("stopwords.txt").read_text().split())
TOKEN = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)*")
BREAK = re.compile(r"""[.!?]+[)"'’”\]]*(?=\s|$)|\n[ \t]*\n+""")
TITLES = re.compile(r"\b(?:mr|mrs|ms|dr|prof|capt|rev|st)\.(?=\s+\w)")


def rank(counts, n):
    return sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))[:n]


def measure(raw):
    text = normalize("NFC", raw.decode("utf-8-sig")).casefold()
    text = text.replace("’", "'").replace("\r\n", "\n")
    text = TITLES.sub(lambda m: m.group()[:-1], text)
    counts, first, lengths = Counter(), Counter(), []
    for fragment in BREAK.split(text):
        tokens = TOKEN.findall(fragment)
        if tokens:
            first[tokens[0]] += 1
            lengths.append(len(tokens))
            counts.update(t for t in tokens if t not in STOP)

    stats = dict(mean=fmean(lengths), median=median(lengths),
                 sd=pstdev(lengths)) if lengths else dict.fromkeys(("mean", "median", "sd"))
    return dict(words=rank(counts, 50), openings=rank(first, 30),
                length=stats, tokens=sum(lengths), sentences=len(lengths),
                trace=lengths[:72])


def word_frequency(filename):
    return measure(Path(filename).read_bytes())["words"]


def sentence_openings(filename):
    return measure(Path(filename).read_bytes())["openings"]


def sentence_lengths(filename):
    return measure(Path(filename).read_bytes())["length"]
