# TUI efficiency

## 2027-01-02 — Measure waits by the work they protect

Keep input debounces, server holds and process deadlines. Remove delays after work has finished or when the UI can start a worker directly. Use the existing Textual workers and the offline stage. Replacing the event loop or shrinking all timeouts would risk lost requests on slower machines. The first milestone is in [feeds and paging](feeds-and-paging.md).

## 2027-01-02 — Tie cleanup to the player that started

This supersedes the process-name scan in [concurrency](concurrency.md). Stop returns control to the UI before waiting on mpv. A launch owns its child until exit, including a cancellation during spawn. Each Unix socket names the owning app PID. Startup asks only a dead owner's private socket to quit. A command-line match could terminate another active session. Unknown older socket names stay untouched. Windows retains its audio pipe for compatibility with the launcher.

## 2027-01-02 — Queue playback keys per session

A synchronous command waited behind a player poll and for its own reply on the UI thread. One worker drains each session's pause and seek commands in order, then exits. Starting a separate worker per key could reorder them. Stop drops the pending queue and bypasses it. An in-flight command stays bound to its old socket.
