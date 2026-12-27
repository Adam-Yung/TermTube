# src/tui/widgets/card_info.py

The bottom of the Modern look. `CardInfo` is a `DetailPanel` without a picture (`HAS_PICTURE = False`, so none is loaded for it): title, facts, file and
playlist line, then as much of the description as fits. It is one text that is cut to its box; the heights come from the stylesheet and never from
the content, so details that arrive late move nothing.

`CardBar` is the `ActionBar` beside it, or under it in a narrow window, with as many rows as the stylesheet gives. In fewer than four rows the
player shows its time in the title line. The question before a removal takes the same place, and in a narrow window as many rows as it needs
(`-asking`), so that its answers are never cut off. The channel of the playing track follows its title where the line has room. Tests: `src/tests/tui/test_modern_look.py`.
