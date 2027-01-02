# TUI efficiency

## 2027-01-02 — Measure waits by the work they protect

Keep input debounces, server holds and process deadlines. Remove delays after work has finished or when the UI can start a worker directly. Use the existing Textual workers and the offline stage. Replacing the event loop or shrinking all timeouts would risk lost requests on slower machines. The first milestone is in [feeds and paging](feeds-and-paging.md).
