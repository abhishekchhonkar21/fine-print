# Fine Print

Checks an AI support answer against a policy, claim by claim, and marks it up the way an editor would.

![An AI answer marked up in blue pen: the missing word "unopened" is written in, and "will" is changed to "may"](screenshot.png)

The hardest bad answers to spot are nearly right. The policy says "Unopened items can be returned within 30 days." The AI says "You can return items within 30 days." Almost every word matches, but the customer has been promised something the policy doesn't offer. A similarity score would pass it. Fine Print writes "unopened" back in.

## Run it

You need Python 3.9 or newer. There is nothing to install and no API key.

```bash
python3 app.py
```

Then open http://localhost:3000. On Windows, type `python` instead of `python3`. For the tests:

```bash
python3 -m unittest
```

There is also a command line version:

```bash
python3 cli.py --demo
```

```bash
python3 cli.py policy.txt answer.txt
```

Add `--json` for machine-readable output. It exits with 0 if every claim is supported, 1 if something needs fixing, and 2 if it couldn't run.

## Verdicts

| Verdict | Meaning |
|---|---|
| Supported | A policy line says this |
| Partly supported | Close, but a condition was dropped, a promise got stronger, or something was added |
| Not in policy | No policy line backs it up |
| Contradicts policy | The policy says something different |

## How it works

`check(policy, answer)` in `checker.py` does everything. The page, the command line and the tests all call it.

1. **Split** the answer into claims. Greetings and questions are skipped.
2. **Match** each claim to the closest policy line by shared words. Rare words count more.
3. **Compare** the details that change meaning: numbers and units, yes or no, conditions ("only", "unless", "unopened"), and promises ("may" becoming "will").
4. **Decide** the verdict and give the reason in plain words.

| File | What it does |
|---|---|
| `checker.py` | The checker |
| `words.py` | The word lists it relies on |
| `cases.py` | The example policy and answers, with the verdicts I expect |
| `page.py`, `app.py` | The web page and its small server. No JavaScript. |
| `cli.py` | The command line version |
| `test_checker.py` | The tests |

## How I checked it

The four examples were written alongside the checker, so passing them proves little. Claude Code also ran about 50 awkward sentences against the example policy and other made-up ones. That turned up real bugs, including:

- "All orders ship free" passed when the policy said "Orders over $50 ship free".
- "We will replace the item" passed when the policy said "If the item is faulty".
- For "cannot transfer without approval", the suggested wording would have reversed the rule.

All three are fixed and have tests.

I then ran four answers against part of a real policy, the [37signals cancellation policy](https://github.com/basecamp/policies/blob/master/cancellation/index.md) (CC BY 4.0). Three verdicts were right: it caught a wrong deadline (90 days instead of 30), a "may" that had become "will", and an invented free month. One was wrong: "You won't be charged after you cancel" came out as "Not in policy", although the policy says "We won't bill you again once you cancel". The checker doesn't know that "charged" and "bill" mean the same thing.

## Where it gets it wrong

- **Rewording.** "Send your lamp back, still boxed, inside a month" is true, but it comes out as "Not in policy". This is a false alarm, so someone wastes time but no customer is misled.
- **Who does what.** It ignores word order, so "The seller pays the buyer" passes against "The buyer pays the seller". This is the more dangerous kind of miss.
- **Rules spread across lines.** Each claim is compared with one policy line, plus the next line if it starts with a word like "They". An exception further away is missed.
- **Only words it knows.** Conditions like "unopened" come from a fixed list. A limiting word that isn't on the list can be dropped without a warning.
- **English only.**

The first two are recorded in the tests as known misses.

## One thing I'd change

I'd replace the word matching in step 2 with a small language model that runs locally, so rewording stops causing false alarms. I'd keep step 3 as it is: numbers and conditions are where a confident wrong answer hides, and plain rules there can be read and tested.

## What I left out

It doesn't list required facts that the answer never mentions. I put the time into dropped conditions instead.

Built with Claude Code. Fonts: Libre Franklin and Reenie Beanie, both under the SIL Open Font License (`static/fonts`).
