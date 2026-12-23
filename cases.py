"""One made-up policy and four answers to it. The page and the tests both use these.

`expected` is the verdict for each claim, in order.
"""

from checker import CONTRADICTED, PARTIAL, SUPPORTED, UNSUPPORTED

POLICY = """Returns
Unopened items can be returned within 30 days of delivery.
Final sale items cannot be returned.

Refunds
Refunds are sent to the original payment method within 5 business days.
We may refund shipping costs if the item arrived damaged.

Shipping
Standard shipping costs $6 and usually takes 3 to 5 business days.
We ship to the United States and Canada only."""

CASES = {
    "supported": {
        "label": "Supported",
        "answer": """Hi Sam, thanks for getting in touch!

You can return unopened items within 30 days of delivery. Your refund will be sent to your original payment method within 5 business days.

Hope this helps!""",
        "expected": [SUPPORTED, SUPPORTED],
    },
    "in-between": {
        "label": "In between",
        "answer": """Hi Sam, thanks for getting in touch!

You can return items within 30 days of delivery. We will refund your shipping costs if the item arrived damaged.

Hope this helps!""",
        "expected": [PARTIAL, PARTIAL],
    },
    "not-in-policy": {
        "label": "Not in policy",
        "answer": """Hi Sam, thanks for getting in touch!

You can swap your lamp for a different colour at any of our stores. We’ll also email you a 10% voucher for your next order.

Hope this helps!""",
        "expected": [UNSUPPORTED, UNSUPPORTED],
    },
    "contradicts": {
        "label": "Contradicts",
        "answer": """Hi Sam, thanks for getting in touch!

You can return unopened items within 60 days of delivery, and final sale items can be returned too. Refunds are sent to the original payment method within 5 business days.

Hope this helps!""",
        "expected": [CONTRADICTED, CONTRADICTED, SUPPORTED],
    },
}
