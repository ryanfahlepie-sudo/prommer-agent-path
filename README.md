# Can an AI agent get a buyer to Thomas Prommer?

Four real requests (hire, book a call, invite to a podcast, check who he is) walked through prommer.net/llms.txt.
A 200 is not a pass: the page must have real content, be the right page, and let the visitor act.

- `python check.py` writes the report and a fixed llms.txt to `docs/`
- `python check.py --self-test` tests the rules
- Standard library only, no model call, about 20 requests a day
