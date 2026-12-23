# Stars Die · Forgotten Future teaser

The full 5:01 cut pairs Porcupine Tree’s **Stars Die** with 49 illustrated shots. The camera movement comes from slow pans and zooms on still artwork. The first half follows the Great Fry and the breaking Moon. The broadcast gives way to salvage, reconstruction, and Cradle Zero.

- [Watch on Forgotten Future](https://www.forgottenfuturebook.com/media/)
- [MP4](https://ff-teaser-12140e.gitlab.io/releases/stars-die/v1/teaser.mp4) · [Descriptive transcript](https://ff-teaser-12140e.gitlab.io/releases/stars-die/v1/transcript.html)
- [Shot list and camera moves](teaser-cut.json)
- [English captions](stars-die.en.vtt)

## Render a local copy

Use Python 3.9 or later and FFmpeg with `ffprobe`, H.264 (`libx264`), and AAC.

```sh
python3 render_teaser.py --audio /path/to/stars-die.mp3 --output stars-die-teaser.mp4
```

The cut expects the 301.256-second master used on the site. Local audio and video are ignored by Git. The renderer produces a 1920×1080, 30 fps MP4 with web streaming metadata and chapters, and checks frame count and soundtrack length before replacing the output. `--height 360` makes a smaller review copy.

## Edit the cut

Each shot in [teaser-cut.json](teaser-cut.json) records an absolute start time, artwork path, camera motion, and description. The last shot ends with the recording. Major section cuts follow the musical transitions. Many interior cuts follow peaks in the 55–155 Hz band around the editorial cue. The broadcast keeps longer holds and uses the [radio listeners](05_interlude_nixon/03_broadcast_listeners/broadcast-listeners.prompt.md) and [lunar salvage](05_interlude_nixon/04_lunar_salvage/lunar-salvage.prompt.md) stills.

Edit the shot list and rerender to change the trailer. The numbered directories retain the concept artwork and development notes, including alternates. Use the [story canon](https://gitlab.com/clevertree/ff-story) when revising scenes. Review the cut and captions around any changed timing.

## Publish

Open a GitLab merge request to `main`. After merging, GitLab Pages renders from the committed stills and the pinned, checksum-verified soundtrack. The public video, captions, and descriptive transcript share the `/releases/stars-die/v1/` path. For future cuts, update the path in the project pipeline and the website together so the browser can cache each release independently. Verify playback and seeking after the Pages job succeeds, then merge the website change.
