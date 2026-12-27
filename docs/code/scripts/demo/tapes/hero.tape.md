# scripts/demo/tapes/hero.tape

The hero recording: start, move through Home, search "night walk", play audio, seek, queue two more, open the queue, open a
channel, then History and Library. Takes seven stills on the way: the six in the README's grid, plus `home.png`, which the
website uses as the video poster and the link-preview image.

- The first line defines a shell function `termtube` at 1 ms per key and clears the screen; `record.sh` cuts that part, so the
  take starts with `termtube` typed at a human speed.
- No `Hide`, no comment before `Source`, no `Set Shell "bash"`: with any of them, VHS 0.12 lost its terminal connection once
  the app was running ("use of closed network connection").
- The stage opens in the Modern look, where `Right` moves to the next card. `Down` moves a whole row, and does nothing when the
  results fit one row. `Right` in the last column turns the page, so after a few cards check where the take really is: comfortable cards make
  a row three wide, and the second video queued is reached with `Down`.

Reviewed: 2e6284d3 keys and order of the recording adapted to Modern; mirror says so
