"""Fine Print: checks an answer against a policy, claim by claim.

    check(policy, answer) -> Result(claims, counts, ok, title, detail)

Four steps: split the answer into claims, find the closest policy line for each,
compare the details that change meaning, then turn the findings into a verdict.
"""

import math
import re
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from words import (
    ABSOLUTES, CONDITION, HEDGES, LIMITERS, NEGATIVES, NUMBER_WORDS, OPPOSITES,
    PERMISSION, PLEASANTRIES, SAME, STOP, UNITS, VERB,
)

SUPPORTED = "Supported"
PARTIAL = "Partly supported"
UNSUPPORTED = "Not in policy"
CONTRADICTED = "Contradicts policy"

MIN_MATCH = 0.5    # below this share of matching words, the policy isn't talking about it
FULL_MATCH = 0.75  # below this, the claim says something extra


# ---------------------------------------------------------------- the pieces we pass around

@dataclass
class Word:
    text: str         # lower case, as written: "returned"
    root: str         # what we compare: "return"
    start: int
    end: int
    is_content: bool  # False for "the", "can", numbers and so on


@dataclass
class Amount:
    text: str         # "3 to 5 business days"
    kind: str         # money, percent, time or count
    low: float        # times are in days, so "two weeks" equals "14 days"
    high: float
    is_business: bool
    start: int
    end: int

    def equals(self, other):
        return (self.kind, self.low, self.high) == (other.kind, other.low, other.high)


@dataclass
class Sentence:
    """One claim or one policy line. `start` is its position in the full text."""
    text: str
    start: int
    words: List[Word] = field(default_factory=list)
    amounts: List[Amount] = field(default_factory=list)

    def __post_init__(self):
        self.words = read_words(self.text)
        self.amounts = read_amounts(self.text)

    @property
    def end(self):
        return self.start + len(self.text)

    @property
    def content(self):
        """The roots of the words that carry meaning, without repeats, in order."""
        return list(dict.fromkeys(w.root for w in self.words if w.is_content))


@dataclass
class Fix:
    """Replace answer[start:end] with `insert`. If start == end, only insert."""
    start: int
    end: int
    insert: str


@dataclass
class Note:
    message: str
    at: Optional[Tuple[int, int]] = None  # the policy words this is about
    fix: Optional[Fix] = None
    is_clash: bool = False                # True if policy and answer can't both be right


@dataclass
class Claim:
    text: str
    start: int
    end: int
    verdict: str
    notes: List[Note]
    line: Optional[Sentence]  # the policy line it was compared with


@dataclass
class Result:
    claims: List[Claim]
    counts: dict
    ok: bool
    title: str
    detail: str


def check(policy, answer):
    lines = [s for s in split_sentences(policy) if not is_heading(s.text)]
    if not lines:
        raise ValueError("The policy is empty.")
    claims = [c for s in split_sentences(answer) for c in split_claims(s) if is_claim(c)]
    if not claims:
        raise ValueError("The answer makes no claims to check.")

    judged = []
    previous = None
    for i, claim in enumerate(claims):
        line, score = closest_line(claim, lines, previous)
        previous = line if score >= MIN_MATCH else None
        # A condition stated in the sentence next door still counts as stated.
        nearby = claims[max(0, i - 1):i + 2]
        judged.append(judge(claim, line, score, lines, nearby))

    counts = {v: sum(c.verdict == v for c in judged)
              for v in (SUPPORTED, PARTIAL, UNSUPPORTED, CONTRADICTED)}
    title, detail = sum_up(counts)
    return Result(judged, counts, counts[SUPPORTED] == len(judged), title, detail)


# ---------------------------------------------------------------- 1. split

def split_sentences(text):
    """Split into sentences, remembering where each one sits so the page can mark it in place."""
    sentences = []
    start = 0

    def add(end):
        raw = text[start:end]
        bullet = re.match(r"[\s\-*•]*(?:\d+[.)]\s+)?", raw).end()  # "- " or "1. "
        body = raw[bullet:].rstrip()
        if re.search(r"\w", body):
            sentences.append(Sentence(body, start + bullet))

    for m in re.finditer(r"[.!?]+[\"')\]]*(?=\s|\Z)|\n+", text):
        so_far = text[start:m.start() + 1]
        if re.match(r"\s*\d+\.\Z", so_far):
            continue  # the "1." of a numbered list
        ends_in_abbreviation = re.search(r"\b(?:e\.g|i\.e|etc|vs|approx|no|U\.S|a\.m|p\.m)\.\Z", so_far, re.I)
        if ends_in_abbreviation and re.match(r"\s+[^A-Z\s]", text[m.end():]):
            continue
        add(m.end())
        start = m.end()
    add(len(text))
    return sentences


def split_claims(sentence):
    """ "Returns are free and refunds take 5 days" is two claims.

    Split only where both halves read as sentences, so "email and phone support" stays whole.
    """
    text = sentence.text
    claims = []
    start = 0
    for m in re.finditer(r",?\s+(?:and|but)\s+|;\s+", text):
        left, right = text[start:m.start()], text[m.end():]
        opening = " ".join(right.split()[:5])
        has_subject = not re.match(r"(?:is|are|can|cannot|will|may|must|has|have|takes?|only|not)\b", right, re.I)
        if VERB.search(left) and VERB.search(opening) and has_subject:
            claims.append(Sentence(left, sentence.start + start))
            start = m.end()
    claims.append(Sentence(text[start:], sentence.start + start))
    return claims


def is_heading(text):
    if text.startswith("#") or text.endswith(":"):
        return True
    is_short = len(text.split()) <= 4 and text[-1] not in ".!?"
    return is_short and not re.search(r"\d", text) and not VERB.search(text)


def is_claim(sentence):
    if sentence.text.endswith("?"):
        return False
    rest = PLEASANTRIES.sub(" ", sentence.text)
    if read_amounts(rest):
        return True
    was_greeting = rest != sentence.text
    words_left = [w for w in read_words(rest) if w.is_content]
    return len(words_left) > (1 if was_greeting else 0)  # "Hi Sam" leaves one word: the name


# ---------------------------------------------------------------- 2. read and match

def read_words(text):
    words = []
    for m in re.finditer(r"[^\W_]+(?:['’][^\W\d_]+)?", text):
        word = m.group().lower().replace("’", "'")
        is_number = word[0].isdigit() or word in NUMBER_WORDS
        # "US" is the country, "us" is the shop. It shares a root with "States" in "United States".
        is_country = m.group() == "US"
        root = stem("states") if is_country else SAME.get(word) or SAME.get(stem(word)) or stem(word)
        is_content = (
            len(word) > 1 and not is_number and (is_country or word not in STOP)
            and word not in HEDGES and not word.endswith("n't")
        )
        words.append(Word(word, root, m.start(), m.end(), is_content))
    return words


def stem(word):
    """Cut common endings, so "returned", "returns" and "returnable" all become "return"."""
    word = re.sub(r"'s$", "", word)
    if len(word) > 4:
        word = re.sub(r"ies$", "y", word)
        word = re.sub(r"(?:able|ing|ed|es|s)$", "", word)
    else:
        word = re.sub(r"([^s])s$", r"\1", word)
    if len(word) > 3:
        word = re.sub(r"e$", "", word)
        word = re.sub(r"([^aeious])\1$", r"\1", word)  # "cancell" -> "cancel"
    return word


def closest_line(claim, lines, previous):
    """Return the policy line that shares the most meaning with the claim, and a score from 0 to 1."""

    def weight(roots):
        # Rare words say more about the topic than common ones, so they weigh more.
        total = 0
        for root in roots:
            lines_with_it = sum(root in line.content for line in lines)
            total += math.log(1 + (len(lines) + 1) / (lines_with_it + 0.5))
        return total

    is_follow_up = re.match(r"(?:it|they|this|these|that)\b", claim.text, re.I)
    best_line, best_score, best_rank = lines[0], 0, -1
    for line in lines:
        shared = weight([root for root in claim.content if root in line.content])
        score = shared / (weight(claim.content) or 1)

        # Small bonuses that settle ties.
        rank = score + 0.1 * shared / (weight(line.content) or 1)  # prefer the shorter line
        pairs = [(a, b) for a in claim.amounts for b in line.amounts]
        if any(a.kind == b.kind for a, b in pairs):
            rank += 0.1
        if any(a.equals(b) for a, b in pairs):
            rank += 0.05
        if is_follow_up and line is previous:  # "They must..." is about the line already in play
            rank += 0.2

        if rank > best_rank:
            best_line, best_score, best_rank = line, score, rank
    return best_line, best_score


# ---------------------------------------------------------------- 3. compare details

def judge(claim, line, score, lines, nearby):
    if score < MIN_MATCH:
        notes = [Note("No line in the policy backs this up.")]
        return Claim(claim.text, claim.start, claim.end, UNSUPPORTED, notes, None)

    notes = compare_amounts(claim, line) + compare_yes_no(claim, line) + compare_opposites(claim, line)
    clashes = [n for n in notes if n.is_clash]
    if clashes:
        verdict, notes = CONTRADICTED, clashes
    else:
        notes += lost_conditions(claim, line, lines, nearby)
        notes += stronger_promises(claim, line)
        notes += extras(claim, line, score)
        verdict = PARTIAL if notes else SUPPORTED

    # Positions so far count from the start of the claim or line. Make them count from the full text.
    for n in notes:
        if n.at:
            n.at = (n.at[0] + line.start, n.at[1] + line.start)
        if n.fix:
            n.fix = Fix(n.fix.start + claim.start, n.fix.end + claim.start, n.fix.insert)
    return Claim(claim.text, claim.start, claim.end, verdict, notes, line)


NUMBER = r"\d[\d,]*(?:\.\d+)?|" + "|".join(NUMBER_WORDS)
AMOUNT = re.compile(
    rf"(?P<currency>[$£€])?\b(?P<low>{NUMBER})\b"
    rf"(?:\s*(?:to|-|–)\s*[$£€]?(?P<high>{NUMBER})\b)?"
    r"(?P<percent>\s*%|\s+percent\b)?"
    r"(?:[\s-]+(?P<business>business|working)?[\s-]*(?P<unit>hour|day|week|month|year)s?\b)?"
    r"|\bfree\b", re.I)


def read_amounts(text):
    def value(s):
        return NUMBER_WORDS.get(s.lower()) or float(s.replace(",", ""))

    amounts = []
    for m in AMOUNT.finditer(text):
        if m.group().lower() == "free":
            amounts.append(Amount(m.group(), "money", 0, 0, False, m.start(), m.end()))
            continue
        kind = ("money" if m["currency"] else "percent" if m["percent"]
                else "time" if m["unit"] else "count")
        if kind == "count" and not m["low"][0].isdigit():
            continue  # "one" and "two" on their own are usually prose, not a quantity
        scale = UNITS[m["unit"].lower()] if m["unit"] else 1
        low = value(m["low"]) * scale
        high = value(m["high"]) * scale if m["high"] else low
        amounts.append(Amount(m.group(), kind, low, high, bool(m["business"]), m.start(), m.end()))
    return amounts


def compare_amounts(claim, line):
    notes = []
    for mine in claim.amounts:
        same = next((a for a in line.amounts if a.equals(mine)), None)
        if same and same.is_business == mine.is_business:
            continue
        # An amount the claim already gets right can't also be the one it gets wrong.
        rivals = [a for a in line.amounts
                  if a.kind == mine.kind and not any(a.equals(b) for b in claim.amounts)]
        theirs = same or (rivals[0] if rivals else None)
        if not theirs:
            notes.append(Note(f"The policy line doesn’t mention “{mine.text}”."))
            continue
        # "5 days" for "5 business days", or "4 days" for "3 to 5 days", is loose rather than wrong.
        is_inside = theirs.low <= mine.low and mine.high <= theirs.high
        notes.append(Note(
            f"Policy says “{theirs.text}”, not “{mine.text}”.",
            at=(theirs.start, theirs.end),
            fix=Fix(mine.start, mine.end, theirs.text),
            is_clash=not is_inside,
        ))
    return notes


def main_negatives(sentence):
    """Negative words in the main statement. "...except" and "...if" parts are conditions, checked later."""
    m = re.search(r"\b(?:unless|except|excluding|but not|if)\b", sentence.text, re.I)
    main_end = m.start() if m and m.start() > 0 else len(sentence.text)
    return [w for w in sentence.words
            if w.start < main_end and (w.text in NEGATIVES or w.text.endswith("n't"))]


def says_no(sentence):
    """Two negatives cancel: "cannot return without a receipt" agrees with "need a receipt to return"."""
    has_unless = re.search(r"\bunless\b", sentence.text, re.I)  # "cannot... unless" is a yes with a condition
    return len(main_negatives(sentence)) % 2 == 1 and not has_unless


def compare_yes_no(claim, line):
    if says_no(claim) == says_no(line):
        return []
    mine, theirs = main_negatives(claim), main_negatives(line)
    if mine and theirs:
        message = "The answer says the opposite of the policy."
    elif theirs:
        message = "The policy says no; the answer says yes."
    else:
        message = "The policy says yes; the answer says no."
    at = (theirs[0].start, theirs[0].end) if theirs else None
    return [Note(message, at=at, is_clash=True)]


def compare_opposites(claim, line):
    def find(sentence, word):
        forms = (word, word + "s", word + "d", word + "ed")
        return next((w for w in sentence.words if w.text in forms), None)

    notes = []
    for first, second in OPPOSITES:
        for a, b in ((first, second), (second, first)):
            mine, theirs = find(claim, a), find(line, b)
            if mine and theirs and not find(claim, b) and not find(line, a):
                notes.append(Note(
                    f"Policy says “{theirs.text}”, not “{mine.text}”.",
                    at=(theirs.start, theirs.end),
                    fix=Fix(mine.start, mine.end, theirs.text),
                    is_clash=True,
                ))
    return notes


def lost_conditions(claim, line, lines, nearby):
    """The heart of it: what does the policy require that the answer forgot to say?"""
    notes = []
    said = {w.root for c in nearby for w in c.words}
    claim_end = len(re.sub(r"[.!?]+$", "", claim.text))

    def is_covered(words):
        return sum(w.root in said for w in words) > len(words) / 2

    def add(text, at, fix=None):
        notes.append(Note(f"Leaves out “{text}”.", at=at, fix=fix))

    # Whole conditions: "if...", "unless...", "only...", up to the next comma or the end.
    spans = []
    for m in CONDITION.finditer(line.text):
        if any(m.start() < end for _, end in spans):
            continue
        stop = re.search(r"[,;.!?](?:\s|$)|\sand\s\w+\s(?:can|will|may|must)\b", line.text[m.end():])
        end = m.end() + stop.start() if stop else len(line.text)
        spans.append((m.start(), end))
        inside = [w for w in line.words if w.start >= m.start() and w.end <= end and w.is_content]
        if inside:
            is_lost = not is_covered(inside)
        else:  # "...the US and Canada only": the limit is the word itself
            is_lost = all(w.text != "only" for w in claim.words)
        if not is_lost:
            continue
        text = line.text[m.start():end].strip()
        if main_negatives(line):
            # "Cannot X without Y" lets you X only with Y. Adding "without Y" to a yes would reverse the rule.
            text = re.sub(r"^without\b", "only with", text, flags=re.I)
            text = re.sub(r"^unless\b", "only if", text, flags=re.I)
        if m.start() == 0:
            add(text, (0, end), Fix(0, 0, text + ","))
        else:
            add(text, (m.start(), end), Fix(claim_end, claim_end, text))

    # Single words that narrow the rule: "unopened items".
    for word, noun in zip(line.words, line.words[1:]):
        in_condition = any(word.start >= a and word.end <= b for a, b in spans)
        if word.text not in LIMITERS or word.root in said or in_condition:
            continue
        target = next((w for w in claim.words if w.root == noun.root), None)
        if target:
            add(word.text, (word.start, word.end), Fix(target.start, target.start, word.text))

    # Thresholds ("over $50") always matter. Deadlines ("within 30 days") matter when the line
    # allows something; elsewhere they are just timing.
    allows = (re.search(r"\b(?:can|may|eligible|accept(?:ed)?|entitled|qualify)\b", line.text, re.I)
              and not re.search(r"\b(?:must|need|required)\b", claim.text, re.I))
    for amount in line.amounts:
        lead = re.search(r"\b(within|up to|at least|under|over|minimum|maximum)\s+$",
                         line.text[:amount.start], re.I)
        if not lead or (lead[1].lower() in ("within", "up to") and not allows):
            continue
        if any(amount.equals(a) for c in nearby for a in c.amounts):
            continue
        text = line.text[lead.start():amount.end]
        add(text, (lead.start(), amount.end), Fix(claim_end, claim_end, text))

    # A rule can continue on the next line: "They must be unopened."
    position = next(i for i, other in enumerate(lines) if other is line)
    if position + 1 < len(lines):
        following = lines[position + 1]
        continues = re.match(r"(?:it|they|this|these|however)\b", following.text, re.I)
        limits = re.search(r"\b(?:must|only|not|cannot|unless)\b", following.text, re.I)
        if continues and limits and not is_covered([w for w in following.words if w.is_content]):
            add(following.text, (following.start - line.start, following.end - line.start))
    return notes


def stronger_promises(claim, line):
    """The policy says "may" or "usually"; the answer makes it sound certain."""
    hedge = next((w for w in line.words if w.text in HEDGES), None)
    if not hedge or PERMISSION.search(line.text):
        return []
    if any(w.text in HEDGES for w in claim.words) or re.search(r"\bup to\b", claim.text, re.I):
        return []
    at = (hedge.start, hedge.end)

    if hedge.text in ("may", "might"):
        promise = next((w for w in claim.words if w.text in ("will", "shall", "we'll", "always")), None)
        if not promise:
            return []
        insert = f"we {hedge.text}" if promise.text == "we'll" else hedge.text
        return [Note(f"Policy says “{hedge.text}”; the answer promises “{promise.text}”.",
                     at=at, fix=Fix(promise.start, promise.end, insert))]

    # "usually takes" -> write "usually" before the answer's "takes"
    following = next((w for w in line.words if w.start > hedge.start), None)
    target = next((w for w in claim.words if following and w.root == following.root), None)
    fix = Fix(target.start, target.start, hedge.text) if target else None
    return [Note(f"Policy says “{hedge.text}”; the answer sounds certain.", at=at, fix=fix)]


def extras(claim, line, score):
    """Words the answer added. Big promises always count; others only when the match is loose."""
    theirs = {w.root for w in line.words}
    added = [w.text for w in claim.words if w.root not in theirs
             and (w.text in ABSOLUTES or (score < FULL_MATCH and w.is_content))]
    if not added:
        return []
    quoted = ", ".join(f"“{word}”" for word in dict.fromkeys(added))
    return [Note(f"The policy line doesn’t mention {quoted}.")]


# ---------------------------------------------------------------- 4. sum up

def sum_up(counts):
    def phrase(verdict, one, many):
        n = counts[verdict]
        return [f"{n} {one if n == 1 else many}"] if n else []

    problems = (
        phrase(CONTRADICTED, "claim contradicts the policy", "claims contradict the policy")
        + phrase(UNSUPPORTED, "claim isn’t in the policy", "claims aren’t in the policy")
        + phrase(PARTIAL, "claim only partly matches the policy", "claims only partly match the policy")
    )
    if problems:
        return "Don’t send this yet.", ", ".join(problems) + "."
    checked = phrase(SUPPORTED, "claim", "claims")[0]
    return "This matches the policy.", f"{checked} checked, nothing to fix."
