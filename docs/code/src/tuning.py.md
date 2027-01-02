# src/tuning.py

Keep this module free of imports. The launcher and TUI workers share these defaults before the first screen exists. Each comment gives the reason to change or preserve a value.

Keep the first Home batch smaller than the normal batch. Give focused metadata priority over thumbnail and stream work. Give child cleanup time to finish before forced exit. The ordering checks live in `src/tests/unit/test_tuning.py`.

User preferences belong to Config. Layout dimensions and protocol values stay with the code that interprets them.
