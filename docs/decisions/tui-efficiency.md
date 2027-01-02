# TUI efficiency

## 2027-01-02 — Measure waits by the work they protect

Keep input debounces, server holds and process deadlines. Remove delays after work has finished or when the UI can start a worker directly. Use the existing Textual workers and the offline stage. Replacing the event loop or shrinking all timeouts would risk lost requests on slower machines. The first milestone is in [feeds and paging](feeds-and-paging.md).

## 2027-01-02 — Tie cleanup to the player that started

This supersedes the process-name scan in [concurrency](concurrency.md). Stop returns control to the UI before waiting on mpv. A launch owns its child until exit, including a cancellation during spawn. Each Unix socket names the owning app PID. Startup asks only a dead owner's private socket to quit. A command-line match could terminate another active session. Unknown older socket names stay untouched. Windows retains its audio pipe for compatibility with the launcher.

## 2027-01-02 — Queue playback keys per session

A synchronous command waited behind a player poll and for its own reply on the UI thread. One worker drains each session's pause and seek commands in order, then exits. Starting a separate worker per key could reorder them. Stop drops the pending queue and bypasses it. An in-flight command stays bound to its old socket.

## 2027-01-02 — Give the UI one set of tuning values

Keep timing, request budgets, paging, playback and notice defaults in `src/tuning.py`. The launcher can import it without loading Textual or yt-dlp. Units and purpose sit beside each value. User settings, layout measurements, protocol constants and file formats retain their existing owners. Moving the runtime values changes imports across 43 files. This accounts for much of the branch size. Separate commits cover loading, card scheduling, player lifetime, playback controls and review fixes.

Read cached Home ids and age together so freshness and rows describe the same file. Apply the display limit after hiding played rows. Reuse fresh detail fields without carrying over playback history or renewing their age. Keep deliberate waits for key repeat, retries with work left, and shutdown deadlines. The [handoff](../plans/2027-01-02-HANDOFF.md) lists the checks and remaining platform limits.
