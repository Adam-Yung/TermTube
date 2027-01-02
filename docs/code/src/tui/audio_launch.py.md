# src/tui/audio_launch.py

The `audio-launch` thread of `AudioController`: resolve the stream (or use `_local_path`), start the SponsorBlock fetch without waiting for it, run a headless mpv with retries, report the outcome. Session rules: `audio_controller.py.md`.

- `_socket_for(session)` lives here so the launch thread and the controller share one rule; the base path is cached once per process.
- Neither player ever hands mpv the browser cookies.
- Without a managed mpv the track fails with `player.mpv_missing`, the text the video player uses too.
- `_AudioCommand` is called once per attempt. From the second attempt it re-resolves the stream URL and keeps the old one when that fails; local files are never re-resolved.
- UI work goes through `app.call_from_thread`. `_launch_worker` catches everything: an escaped exception would leave the bar on "Buffering" forever.

- A local file id without `_local_path` (a History or playlist record whose path was lost) fails at once: `urls.playback_target` returns None for it (`urls.py.md`).
- With `--debug`, mpv writes `<log>-mpv.log` (`player.debug_log_path`).

No notice is raised while the stream resolves or is held: the audio bar's animation shows the wait.

A private track is not added to the played-video suppression list.



A worker hands the child to the controller on the UI thread. The session check and storing the process must run together with respect to Stop and track changes.

Reviewed: 9c1741df Runtime values moved to src/tuning.py. The defaults and calling sequence are unchanged.
