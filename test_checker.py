"""Run with: python3 -m unittest"""

import unittest

from cases import CASES, POLICY
from checker import CONTRADICTED, PARTIAL, SUPPORTED, UNSUPPORTED, check
from page import result_page

# A second policy, about something else, so the rules aren't only tuned to the examples.
BILLING = """# Billing
- Annual plans can be cancelled within 14 days for a full refund.
- Monthly plans are non-refundable.
- Support is available Monday to Friday, except public holidays.
- You cannot transfer a subscription without written approval.
- Students may get 20% off. They must verify with a school email.
- Orders over $50 ship free.
- If the item is faulty, we will replace it."""


def verdicts(policy, answer):
    return [claim.verdict for claim in check(policy, answer).claims]


class Examples(unittest.TestCase):
    def test_each_example_gets_the_expected_verdicts(self):
        for case in CASES.values():
            with self.subTest(case["label"]):
                self.assertEqual(verdicts(POLICY, case["answer"]), case["expected"])

    def test_in_between_names_the_lost_condition(self):
        claim = check(POLICY, CASES["in-between"]["answer"]).claims[0]
        self.assertIn("unopened", claim.notes[0].message)


class OtherPolicy(unittest.TestCase):
    def test_verdicts(self):
        table = [
            ("Monthly plans cannot be refunded.", SUPPORTED),
            ("You need written approval to transfer a subscription.", SUPPORTED),
            ("Orders over $50 ship free.", SUPPORTED),
            ("Annual plans can be cancelled within two weeks for a full refund.", SUPPORTED),
            ("You can cancel your plan within 14 days for a full refund.", PARTIAL),
            ("Support is available Monday to Friday.", PARTIAL),
            ("Students get 20% off.", PARTIAL),
            ("All orders ship free.", PARTIAL),
            ("We will replace the item.", PARTIAL),
            ("Monthly plans can be refunded.", CONTRADICTED),
            ("Students get 50% off.", CONTRADICTED),
            ("You can transfer a subscription without written approval.", CONTRADICTED),
            ("Our office has a rooftop garden.", UNSUPPORTED),
        ]
        for answer, expected in table:
            with self.subTest(answer):
                self.assertEqual(verdicts(BILLING, answer), [expected])

    def test_suggested_wording_never_reverses_the_rule(self):
        claim = check(BILLING, "You can transfer a subscription.").claims[0]
        self.assertEqual(claim.notes[0].fix.insert, "only with written approval")


class Details(unittest.TestCase):
    def test_condition_in_the_next_sentence_is_not_lost(self):
        answer = "You can return items within 30 days of delivery. They must be unopened."
        self.assertEqual(verdicts(POLICY, answer), [SUPPORTED, SUPPORTED])

    def test_positions_point_at_the_original_text(self):
        for case in CASES.values():
            for claim in check(POLICY, case["answer"]).claims:
                self.assertEqual(case["answer"][claim.start:claim.end], claim.text)
                if claim.line:
                    self.assertEqual(POLICY[claim.line.start:claim.line.end], claim.line.text)

    def test_greetings_and_questions_are_not_claims(self):
        answer = "Hi there! Can I help? Final sale items cannot be returned."
        self.assertEqual(verdicts(POLICY, answer), [SUPPORTED])

    def test_empty_input_is_refused(self):
        with self.assertRaisesRegex(ValueError, "policy is empty"):
            check("", "Refunds are free.")
        with self.assertRaisesRegex(ValueError, "no claims"):
            check(POLICY, "Thanks!")

    def test_pasted_html_is_shown_as_text(self):
        policy, answer = "Orders <b>over</b> $50 ship free.", "Orders ship free <script>alert(1)</script>."
        html = result_page(policy, answer, check(policy, answer), "own")
        self.assertNotIn("<script>", html)
        self.assertNotIn("<b>", html)


class KnownMisses(unittest.TestCase):
    """What the checker gets wrong today; see "Where it gets it wrong" in the README.

    If one of these starts failing, the checker improved: update the README too.
    """

    def test_a_true_claim_in_very_different_words_is_not_recognised(self):
        self.assertEqual(verdicts(POLICY, "Send your lamp back, still boxed, inside a month."), [UNSUPPORTED])

    def test_swapped_roles_slip_through(self):
        self.assertEqual(verdicts("The buyer pays the seller.", "The seller pays the buyer."), [SUPPORTED])


if __name__ == "__main__":
    unittest.main()
