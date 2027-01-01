# Downloads

## 2027-01-01: description and art are stored beside the file and inside it
Owner request: keep the description and thumbnail of a download on disk in a proper format, without breaking older downloads.
Beside the file: `.info.json` (already), `.jpg`, and now `.description` as plain text. Inside new mp3 and mp4 files: tags and cover art,
through the managed ffmpeg (no `mutagen`). Older downloads get the two side files on the next Library read, once; their media is not
rewritten. Rejected: a version check with a one-off migration, since filling in what is missing is safe to run at any time.
