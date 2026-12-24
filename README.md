# Stars Die · Forgotten Future teaser

The revised 5:01 cut pairs Porcupine Tree’s **Stars Die** with an opening concept and AI-visual disclosure followed by 44 illustrated and animated shots. The Great Fry and the breaking Moon give way to the broadcast, salvage, reconstruction, and Cradle Zero. The Great Fry restores the original glowing-Moon art, and the Pillar of Fire battle starts at 3:24. The failing CRT, advancing smog, and coastal lightning use original animation.

- [Watch on Forgotten Future](https://www.forgottenfuturebook.com/media/)
- [Revised MP4](https://ff-teaser-12140e.gitlab.io/releases/stars-die/v4/teaser.mp4) · [Descriptive transcript](https://ff-teaser-12140e.gitlab.io/releases/stars-die/v4/transcript.html) · [Previous revision](https://ff-teaser-12140e.gitlab.io/releases/stars-die/v3/teaser.mp4) · [Original cut](https://ff-teaser-12140e.gitlab.io/releases/stars-die/v1/teaser.mp4)
- [Revised shot list](teaser-cut-v4.json)
- [English captions](stars-die.en.vtt)

## Render a local copy

Use Python 3.9 or later and FFmpeg with `ffprobe`, H.264 (`libx264`), and AAC.

```sh
python3 render_teaser.py --audio /path/to/stars-die.mp3 --cut teaser-cut-v4.json --output stars-die-teaser.mp4
```

The cut expects the 301.256-second master used on the site. Local audio and video are ignored by Git. The renderer produces a 1920×1080, 30 fps MP4 with web streaming metadata and chapters, and checks frame count and soundtrack length before replacing the output. `--height 360` makes a smaller review copy.

## Edit the cut

Each shot in [teaser-cut-v4.json](teaser-cut-v4.json) records an absolute start time, source path, framing, and description. The last shot ends with the recording. Major section cuts follow the musical transitions. Many interior cuts follow peaks in the 55–155 Hz band around the editorial cue. The broadcast alternates between the failing TV, radio listeners, and a lunar salvage crew.

Edit the shot list and rerender to change the trailer. The numbered directories retain the concept artwork and development notes, including alternates. Use the [story canon](https://gitlab.com/clevertree/ff-story) when revising scenes. Review the cut and captions around any changed timing.

## Validate and package v5

GitLab validates the v5 timeline and captions on ordinary pushes and merge requests. The source-only checkout expects the locally saved harbor image at release-v2/harbor-street-after-fry.png when rendering. Keep the approved soundtrack and generated files in the local media library.

Build widescreen and portrait from teaser-cut-v5-harbor.json and use stars-die-v5.en.vtt for the captions. Export the timeline as teaser-cut-v5-harbor.json and the captions as captions.en.vtt next to teaser-v5-harbor.mp4 and transcript.html. The portrait renderer produces the two mobile MP4s and cover in mobile/.

Run the package_local_teaser job on a trusted shell runner tagged ff-local-render. Set FF_TEASER_RENDER_DIR to the absolute path to the render folder on that runner. The runner needs Python 3 and FFprobe. The job validates the files and uploads them as a GitLab job artifact. It makes no media downloads or Pages deployment.

## Prepare the revised cut

[The v4 timeline](teaser-cut-v4.json) lists the intended subjects and shot timings. Use the source paths in the timeline when changing artwork. The original concept files remain in their existing folders. For a 1080p release, make full-frame moving stills at 2560×1440 or better and inspect the center of interest at 100% in a rendered frame. Where a sharp widescreen still has fewer pixels, use the approved dark matte and preserve its native size. The matte supports sharp widescreen stills at 1600 pixels wide or more, with at least 1.42 megapixels of native detail. The television uses this framing too. Moving sources are silent and must cover their full slot at 30 frames per second. The original soundtrack supplies the audio.

Render the cut and generate the transcript from the same timeline. The original Great Fry and battle artwork is intentionally scaled to fill the frame. For cuts that require native-size sources, use `--check-only` to check for missing artwork, repeated sources, insufficient resolution, and short motion sources.

```sh
python3 render_teaser.py --audio /path/to/stars-die.mp3 --cut teaser-cut-v4.json --output stars-die-v4.mp4
python3 scripts/publish_teaser_transcript.py /path/to/transcript.html --cut teaser-cut-v4.json
```

Review the entire local render with captions, including the handoff into the broadcast and the final Cradle Zero sequence. Verify the v4 video, transcript, and checksum on GitLab Pages before updating the website’s archive URL, playback path, and checksum.


## Mobile and social files

The Pages pipeline publishes the [v4 widescreen cut](https://ff-teaser-12140e.gitlab.io/releases/stars-die/v4/teaser.mp4) and makes the [portrait teaser](https://ff-teaser-12140e.gitlab.io/releases/stars-die/v4/mobile/teaser-portrait.mp4) and [YouTube Shorts and Instagram Reels cut](https://ff-teaser-12140e.gitlab.io/releases/stars-die/v4/mobile/vertical-short.mp4) from the same v4 shot list. The opening restores the glowing-Moon Great Fry artwork, the Pillar of Fire battle starts at 3:24, and the opening captions are aligned to the recording. The two mobile edits are full-bleed 1080×1920 with English captions in the image. The portrait cut reframes original artwork with timed horizontal pans and portrait versions of the disclosure, dossier, and end title. The [vertical cover](https://ff-teaser-12140e.gitlab.io/releases/stars-die/v4/mobile/cover.jpg) and [YouTube thumbnail](social/youtube-thumbnail.jpg) are also published.

To render locally, install Pillow and a supported bold font (DejaVu Sans or macOS Arial), then run:

```sh
python3 scripts/render_portrait.py teaser.mp4 stars-die.en.vtt output/mobile --cut teaser-cut-v4.json
```
