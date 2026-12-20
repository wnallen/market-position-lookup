# SPDX-License-Identifier: AGPL-3.0-only
"""The order-form liability row is copied and split by rule, not by judgement."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import vendor_uk_orderforms as uo  # noqa: E402

TEXT = """G-Cloud 14 Call-Off Contract
Limit on Parties’      Defaults by either party resulting in direct loss or damage to the property of the
liability              other Party will not exceed £1,000,000 per year.
                       The annual total liability of the Supplier for Buyer Data Defaults will not exceed
                       £150,000 or 50% of the Charges (whichever is the greater).
                       The annual total liability of the Supplier for all other Defaults will not exceed the
                       greater of £500,000 or 125% of the Charges payable.
Insurance              The Supplier insurance(s) required will be:
"""


class OrderFormRow(unittest.TestCase):
    def test_row_stops_at_the_next_label_and_drops_the_stray_label_word(self):
        r = uo.row(TEXT)
        self.assertTrue(r.startswith("Defaults by either party"))
        self.assertTrue(r.endswith("Charges payable."))
        self.assertNotIn("liability other Party", r)

    def test_limbs_and_default(self):
        lb = uo.limbs(uo.row(TEXT))
        self.assertEqual(lb["property"], {"pct": [], "gbp": [1000000]})
        self.assertEqual(lb["buyer_data"], {"pct": [50], "gbp": [150000]})
        self.assertEqual(lb["other"], {"pct": [125], "gbp": [500000]})
        self.assertTrue(uo.is_default(lb["other"]))
        self.assertFalse(uo.is_default(lb["buyer_data"]))

    def test_no_row(self):
        self.assertIsNone(uo.row("G-Cloud 14 Call-Off Contract with nothing else"))


if __name__ == "__main__":
    unittest.main()
