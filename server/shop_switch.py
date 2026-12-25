"""One switch for selling: TOHA OS has no shop, so nothing in the app offers to buy anything.

`ENABLED = False` (the shipped value) means:
- the Store shows no paid pack, neither the built-in one (paid_packs.CATALOG) nor one the index marks `paid`;
- the menu shows no locked item for a paid feature (locked_slots.locked);
- a purchase email, a 6-digit code or an activation code is refused here and never leaves this machine
  (license_signin.call, POST /packs/license-code), and no release of a paid pack is looked up.

What stays on either way: the signature check of a paid pack (pack_signing.check_paid), which protects an install.
Tests of the paid parts set it to True first.
"""
ENABLED = False
