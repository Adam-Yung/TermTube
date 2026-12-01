# scripts/demo/pixelart.py

Draws the demo's thumbnails and channel avatars: eight scenes (sunset, space, kitchen, terminal, mountains, synth, ocean, city)
on a 64x36 canvas, seeded by the video id, scaled up ten times with nearest-neighbour so the edges stay hard. The half-block
renderer then shows them as clean pixels. `square=True` crops the middle for an avatar.

Nothing here is copied or downloaded: every picture is drawn by these functions.
