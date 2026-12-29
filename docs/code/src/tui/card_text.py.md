# src/tui/card_text.py

The words of the Modern look: the lines under a picture, the labels on it, and the facts in the information area. Plain functions on an entry,
measured in cells, so that wide characters and emoji end inside the card. `meta` keeps the short fact (age, count or size) whole and cuts the name
before it. `sign` is what stands in the place of a picture that will not come; it stays empty while the picture may still arrive, so nothing flashes.
Tests: `src/tests/unit/test_card_text.py`.
`about` is a description without its ornament lines; `comment_lines` cuts comments to whole ones. Text from strangers loses its
control characters (`printable`) and is escaped.

`comment_lines` gives every comment whole; the frame scrolls, so nothing is cut to fit.

Reviewed: 4e5bc164 comment_lines and the card pictures behave as described; only names changed
