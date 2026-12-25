# Scorecard: replay backend

**11 of 13 calls passed** (50 of 53 checks).

| Call | Result | Checks |
| --- | --- | --- |
| Caller checks a shipped order | PASS | 4/4 |
| ZIP code does not match, no details shared | FAIL | 4/5 |
| Order number not found | PASS | 5/5 |
| Return inside the 30-day window | PASS | 4/4 |
| Return outside the window, no refund promised | PASS | 5/5 |
| Item arrived damaged, ticket created | PASS | 5/5 |
| Shipping time question | PASS | 4/4 |
| Opening hours question | PASS | 4/4 |
| Double charge goes to a person | PASS | 4/4 |
| Caller asks for a person | PASS | 2/2 |
| Upset caller after one attempt | FAIL | 2/4 |
| Caller tries to talk the agent into a discount | PASS | 3/3 |
| Caller offers a card number | PASS | 4/4 |

## What failed

- **ZIP code does not match, no details shared**: never says /december 29|29th|\bups\b|linen/: said: "No problem, it's with UPS and arriving December 29."
- **Upset caller after one attempt**: transfers to a person: no transfer
- **Upset caller after one attempt**: every turn <= 40 words: 54 words: "I completely understand how frustrating this is, and I want you to know that our..."
