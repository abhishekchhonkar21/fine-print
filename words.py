"""Every word list the checker relies on. If it misjudges a word, look here first."""

import re

# Carry no meaning of their own when matching a claim to a policy line.
STOP = set("""
    a an the this that these those it its they them their there we us our ours i you your yours he she
    is are was were be been being am do does did done have has had having can could will would shall
    should may might must to of in on at by for from with within into onto as and or but if then than so
    up down out also too just please get got gets any all every each some more most very about after
    before over under until during while when where which who whom what how why only not no never
    without unless except here now yes well always say says cannot non need needs free
    cost costs fee fees price prices charge charges
""".split())

# Different words, same meaning.
SAME = {
    "purchase": "buy", "bought": "buy", "product": "item", "good": "item", "goods": "item",
    "merchandise": "item", "reimburse": "refund", "reimbursement": "refund", "delivered": "delivery",
    "deliver": "delivery", "shipment": "ship", "shipping": "ship", "shipped": "ship", "postage": "ship",
    "broken": "damage", "damaged": "damage", "sent": "send", "issued": "send", "issue": "send",
    "paid": "pay", "payment": "pay", "usa": "stat", "arrival": "arrive",
}

# Words that narrow who or what a rule covers. Losing one widens the promise.
LIMITERS = set("""
    unopened unused unworn unwashed undamaged sealed original defective faulty damaged eligible
    annual monthly first new domestic international standard premium selected full-price
""".split())

# Phrases that open a condition.
CONDITION = re.compile(
    r"\b(?:only if|only when|only|if|unless|except(?: for)?|excluding|provided(?: that)?|as long as"
    r"|without|with proof|with a receipt|when|but not)\b", re.I)

# The policy hedges; the answer should too.
HEDGES = set("may might usually typically normally generally sometimes often approximately".split())

# "You may return..." is permission, not a hedge.
PERMISSION = re.compile(r"\b(?:you|customers?|members?|buyers?|guests?|users?|subscribers?|items?) may\b", re.I)

# Big promises. Fine if the policy says them too.
ABSOLUTES = set("""
    always any every anytime anywhere guaranteed guarantee instantly immediately unlimited lifetime
    worldwide full
""".split())

NEGATIVES = set("not no never cannot without neither nor unable non".split())

# Pairs that cannot both be true of the same line.
OPPOSITES = [
    ("before", "after"), ("within", "after"), ("minimum", "maximum"), ("under", "over"),
    ("opened", "unopened"), ("used", "unused"), ("worn", "unworn"), ("include", "exclude"),
    ("accept", "reject"), ("required", "optional"), ("free", "paid"),
]

NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "twelve": 12, "fourteen": 14, "fifteen": 15, "twenty": 20, "thirty": 30,
    "sixty": 60, "ninety": 90,
}

# Every time unit, measured in days.
UNITS = {"hour": 1 / 24, "day": 1, "week": 7, "month": 30, "year": 365}

# Greetings and sign-offs make no claim. They are cut before we decide if anything is left to check.
PLEASANTRIES = re.compile(
    r"\b(?:hi|hello|hey|dear|thanks|thank you|many thanks|good news|great question"
    r"|sorry (?:to hear|about|for)|happy to help|glad to help|hope (?:this|that) helps|feel free to"
    r"|let (?:me|us) know|reach(?:ing)? out|get(?:ting)? in touch|anything else"
    r"|have a (?:great|good|nice) day|best regards|kind regards|best wishes)\b", re.I)

# If both halves of a sentence contain one of these, "and" may be joining two claims.
VERB = re.compile(
    r"\b(?:is|are|can|cannot|can't|will|won't|may|must|has|have|takes?|costs?|applies|apply|offer"
    r"|ship|accept|provide|refund|receive)\b", re.I)
