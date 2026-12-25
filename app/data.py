"""Fictional sample data for the demo store "Maple & Co. Home Goods".

Nothing here is a real customer. Swap this module for your order system
(Shopify, a database, an API) - the tools only need the same lookups.
"""

from datetime import date

TODAY = date(2026, 12, 25)  # fixed "today" so tests and evals are repeatable

ORDERS = {
    "MC-1042": {
        "name": "Dana Reyes",
        "zip": "89101",
        "status": "shipped",
        "carrier": "UPS",
        "eta": "December 29",
        "items": ["linen throw blanket"],
        "delivered_on": None,
        "total": 64.00,
    },
    "MC-1057": {
        "name": "Sam Ortiz",
        "zip": "73301",
        "status": "processing",
        "carrier": None,
        "eta": "December 31",
        "items": ["ceramic table lamp"],
        "delivered_on": None,
        "total": 89.00,
    },
    "MC-0988": {
        "name": "Lee Park",
        "zip": "10001",
        "status": "delivered",
        "carrier": "USPS",
        "eta": None,
        "items": ["oak serving board", "set of 4 mugs"],
        "delivered_on": date(2026, 12, 12),
        "total": 72.50,
    },
    "MC-0871": {
        "name": "Kim Nguyen",
        "zip": "60601",
        "status": "delivered",
        "carrier": "UPS",
        "eta": None,
        "items": ["wool rug 5x7"],
        "delivered_on": date(2026, 10, 30),
        "total": 210.00,
    },
}

POLICIES = {
    "returns": "Unused items can be returned within 30 days of delivery for a full refund to the original payment. Return shipping is free.",
    "shipping": "Standard shipping takes 3 to 6 business days. Orders over 50 dollars ship free.",
    "hours": "Phone support is open Monday to Friday, 9 AM to 6 PM Central time. The online help center is open any time.",
    "damaged": "If an item arrives damaged, we send a free replacement or a full refund once we have a photo of the damage.",
}

RETURN_WINDOW_DAYS = 30
