"""Turns a result into HTML. There is no JavaScript: clicking a claim is a radio button and some CSS."""

import re
from html import escape

from cases import CASES
from checker import CONTRADICTED, PARTIAL, SUPPORTED, UNSUPPORTED

# Each verdict has its own colour and underline in static/style.css.
STYLE = {SUPPORTED: "supported", PARTIAL: "partial", UNSUPPORTED: "unsupported", CONTRADICTED: "contradicted"}

LAYOUT = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Fine Print</title>
<link rel="stylesheet" href="/static/style.css">
<style>{css}</style>
</head>
<body>
<header>
  <p class="name">Fine Print <span>Checks an AI answer against the policy</span></p>
  <nav aria-label="Choose an answer to check">{nav}</nav>
</header>
<main>
  {body}
</main>
<footer>
  <p>Fine Print compares words, numbers and conditions. It doesn’t understand meaning, so a person should still read the answer. The example shop is made up.</p>
</footer>
</body>
</html>"""


def layout(body, current, css=""):
    links = [(key, f"/?case={key}", case["label"]) for key, case in CASES.items()]
    links.append(("own", "/edit", "Your own"))
    nav = "".join(
        f'<a href="{href}"{" aria-current=page" if key == current else ""}>{label}</a>'
        for key, href, label in links
    )
    return LAYOUT.format(css=css, nav=nav, body=body)


def heading(title, detail, actions):
    return f"""<div class="verdict">
    <div><h1>{escape(title)}</h1><p>{escape(detail)}</p></div>
    <div class="actions">{actions}</div>
  </div>"""


# ---------------------------------------------------------------- the marked-up answer

def result_page(policy, answer, result, current):
    if current in CASES:
        edit = f'<a href="/edit?case={current}">Edit text</a>'
    else:  # the user's own text isn't stored anywhere, so the button carries it along
        edit = f"""<form method="post" action="/edit">
          <input type="hidden" name="policy" value="{escape(policy)}">
          <input type="hidden" name="answer" value="{escape(answer)}">
          <button>Edit text</button></form>"""

    # Open on the first problem, if there is one.
    first = next((i for i, c in enumerate(result.claims) if c.verdict != SUPPORTED), 0)
    notes = "".join(note_item(i, claim, i == first) for i, claim in enumerate(result.claims))
    policies = "".join(
        f'<div class="text policy-{i}">{mark_policy(policy, claim)}</div>'
        for i, claim in enumerate(result.claims)
    )
    body = f"""{heading(result.title, result.detail, edit)}
  <div class="sheets">
    <section class="sheet answer">
      <h2>AI’s answer</h2>
      <div class="text">{mark_answer(answer, result.claims)}</div>
      <fieldset class="notes"><legend class="hidden">Claims</legend>{notes}</fieldset>
    </section>
    <section class="sheet policy">
      <h2>Policy</h2>
      {policies}
    </section>
  </div>"""
    return layout(body, current, selection_css(len(result.claims)))


def selection_css(count):
    """When claim 2 is picked: highlight it, highlight its note, and show the policy marked up for it."""
    rules = [".policy .text { display: none; }"]
    for i in range(count):
        picked = f"body:has(#pick-{i}:checked)"
        rules.append(f"{picked} .claim-{i}, {picked} .note-{i} {{ background: var(--highlight); }}")
        rules.append(f"{picked} .policy-{i}, {picked} .note-{i} .where {{ display: block; }}")
    return "\n".join(rules)


def mark_answer(answer, claims):
    html = []
    position = 0
    for i, claim in enumerate(claims):
        html.append(escape(answer[position:claim.start]))
        html.append(f'<label for="pick-{i}" class="claim claim-{i} {STYLE[claim.verdict]}">'
                    f"{mark_claim(answer, claim)}</label>")
        position = claim.end
    html.append(escape(answer[position:]))
    return "".join(html)


def mark_claim(answer, claim):
    """Write the corrections in, the way an editor would: strike out, then add by hand."""
    html = []
    position = claim.start
    fixes = sorted((n.fix for n in claim.notes if n.fix), key=lambda fix: fix.start)
    for fix in fixes:
        if fix.start < position:
            continue  # two marks on the same words: keep the first
        html.append(escape(answer[position:fix.start]))
        if fix.end > fix.start:
            html.append(f"<del>{escape(answer[fix.start:fix.end])}</del>")
        elif re.match(r"[\w,]", answer[fix.start - 1:fix.start]):
            html.append(" ")
        html.append(f'<ins class="pen">{escape(fix.insert)}</ins>')
        if fix.end == fix.start < claim.end and re.match(r"\w", answer[fix.start:]):
            html.append(" ")
        position = fix.end
    html.append(escape(answer[position:claim.end]))

    if claim.verdict == UNSUPPORTED:
        html.append('<span class="pen">where does it say this?</span>')
    elif claim.verdict == CONTRADICTED and not fixes:
        html.append('<span class="pen">policy says otherwise</span>')
    return "".join(html)


def note_item(i, claim, is_first):
    reasons = "".join(f'<span class="why">{escape(n.message)}</span>' for n in claim.notes)
    where = f'<span class="where">Policy: “{escape(claim.line.text)}”</span>' if claim.line else ""
    return f"""
      <input type="radio" name="pick" id="pick-{i}" aria-labelledby="note-{i}"{" checked" if is_first else ""}>
      <label for="pick-{i}" id="note-{i}" class="note note-{i} {STYLE[claim.verdict]}">
        <span class="label">{claim.verdict}</span>
        <span class="quote">{escape(claim.text)}</span>
        {reasons}{where}
      </label>"""


def mark_policy(policy, claim):
    """Highlight the line behind this claim and circle the words that matter."""
    if not claim.line:
        return escape(policy)
    circles = [n.at for n in claim.notes if n.at]
    line = (claim.line.start, claim.line.end)

    # Cut the policy wherever a highlight or a circle starts or ends, then dress each piece.
    cuts = sorted({0, len(policy), *line, *(p for circle in circles for p in circle)})
    html = []
    for start, end in zip(cuts, cuts[1:]):
        piece = escape(policy[start:end])
        if any(a <= start and end <= b for a, b in circles):
            piece = f'<span class="circled {STYLE[claim.verdict]}">{piece}</span>'
        if line[0] <= start and end <= line[1]:
            piece = f'<span class="source">{piece}</span>'
        html.append(piece)
    return "".join(html)


# ---------------------------------------------------------------- the editing page

def edit_page(policy, answer, cancel=None, error=None):
    title, detail = "What should I check?", "Put the AI’s answer on the first sheet and the policy on the second."
    if error:
        title, detail = "Nothing to check yet.", error
    focus_policy = bool(error) and not policy.strip()
    actions = f'<a href="{cancel}">Cancel</a>' if cancel else ""
    actions += '<button class="primary" form="edit">Check answer</button>'

    # Browsers drop the first line break inside a textarea, so each one starts with a spare.
    body = f"""{heading(title, detail, actions)}
  <form id="edit" method="post" action="/check" class="sheets">
    <section class="sheet answer">
      <h2><label for="answer">AI’s answer</label></h2>
      <textarea id="answer" name="answer" placeholder="Paste the AI’s answer here"{"" if focus_policy else " autofocus"}>
{escape(answer)}</textarea>
    </section>
    <section class="sheet policy">
      <h2><label for="policy">Policy</label></h2>
      <textarea id="policy" name="policy" placeholder="Paste the policy here"{" autofocus" if focus_policy else ""}>
{escape(policy)}</textarea>
    </section>
  </form>"""
    return layout(body, "own")
