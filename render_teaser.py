"""Render the Forgotten Future release cut from its timeline and a local master."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import json
import math
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
CUT = ROOT / 'teaser-cut.json'
FPS = 30
MINIMUM_TAIL = 2
# Zoom and normalized placement at each end of the move.
MOTION = {
    'static': (1, 1, .5, .5, .5, .5),
    'in': (1.015, 1.10, .5, .5, .5, .5),
    'out': (1.10, 1.015, .5, .5, .5, .5),
    'left': (1.09, 1.11, .88, .18, .5, .5),
    'right': (1.09, 1.11, .18, .88, .5, .5),
    'up': (1.09, 1.11, .5, .5, .84, .20),
}


@dataclass(frozen=True)
class Shot:
    image: Path
    start: int
    end: int
    motion: str
    framing: str
    chapter: str | None

    @property
    def frames(self):
        return self.end - self.start


def ffprobe(path, *args):
    return json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', *args, '-of', 'json', str(path),
    ]))


def audio_duration(path):
    data = ffprobe(path, '-select_streams', 'a:0', '-show_streams', '-show_format')
    if not data.get('streams'):
        raise ValueError(f'No audio stream in {path}')
    duration = float(data['format']['duration'])
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError(f'Invalid audio duration in {path}')
    return duration


def read_cut(duration):
    entries = json.loads(CUT.read_text(encoding='utf-8'))
    starts = [round(entry['at'] * FPS) for entry in entries]
    end_of_song = round(duration * FPS)
    if not starts or starts[0] != 0 or starts != sorted(set(starts)):
        raise ValueError('Shot starts must be distinct, increasing and begin on frame zero')
    if end_of_song - starts[-1] < FPS * MINIMUM_TAIL:
        raise ValueError('The supplied recording is too short for this cut')
    if end_of_song - starts[-1] > FPS * 6:
        raise ValueError('The supplied recording does not match the length of the release master')
    shots = []
    for entry, start, end in zip(entries, starts, starts[1:] + [end_of_song]):
        image = (ROOT / entry['image']).resolve()
        if ROOT not in image.parents or not image.is_file():
            raise ValueError(f'Missing or invalid shot image {entry["image"]}')
        framing = entry.get('framing', 'fill')
        motion = entry['motion']
        if motion not in MOTION or framing not in ('fill', 'fit'):
            raise ValueError(f'Invalid shot settings for {entry["image"]}')
        shots.append(Shot(image, start, end, motion, framing, entry.get('chapter')))
    return shots


def render_shot(shot, target, height, first, last, encoder_threads):
    width = height * 16 // 9
    # Oversample the source canvas before zoompan rounds its crop coordinates.
    canvas_w = max(width, 2560)
    canvas_h = canvas_w * 9 // 16
    if shot.framing == 'fit':
        sizing = (f'scale={canvas_w}:{canvas_h}:force_original_aspect_ratio=decrease,'
                  f'pad={canvas_w}:{canvas_h}:(ow-iw)/2:(oh-ih)/2:color=0x090b12')
    else:
        sizing = (f'scale={canvas_w}:{canvas_h}:force_original_aspect_ratio=increase,'
                  f'crop={canvas_w}:{canvas_h}')
    start_zoom, end_zoom, start_x, end_x, start_y, end_y = MOTION[shot.motion]
    phase = f'(1-cos(PI*on/{max(1, shot.frames - 1)}))/2'

    def interpolate(start, end):
        return f'({start}+({end-start:.6f})*({phase}))'

    zoom = interpolate(start_zoom, end_zoom)
    x = f'(iw-iw/zoom)*{interpolate(start_x, end_x)}'
    y = f'(ih-ih/zoom)*{interpolate(start_y, end_y)}'
    filters = [
        'format=yuv444p', sizing, 'setsar=1',
        f"zoompan=z='{zoom}':x='{x}':y='{y}':d={shot.frames}:s={width}x{height}:fps={FPS}",
    ]
    if first:
        filters.append('fade=t=in:n=19')
    if last:
        filters.append(f'fade=t=out:s={shot.frames-18}:n=17')
    filters.append('format=yuv420p')
    subprocess.run([
        'ffmpeg', '-nostdin', '-hide_banner', '-loglevel', 'error', '-y',
        '-filter_threads', '1', '-i', str(shot.image), '-vf', ','.join(filters),
        '-an', '-frames:v', str(shot.frames), '-c:v', 'libx264', '-threads', str(encoder_threads),
        '-preset', 'veryfast', '-crf', '20', '-maxrate', '5M', '-bufsize', '10M',
        '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', str(target),
    ], check=True)


def write_chapters(shots, target):
    chapters = [(shot.start, shot.chapter) for shot in shots if shot.chapter]
    lines = [';FFMETADATA1', 'title=Forgotten Future | Stars Die Teaser']
    boundaries = [start for start, _ in chapters[1:]] + [shots[-1].end]
    for (start, title), end in zip(chapters, boundaries):
        lines += ['[CHAPTER]', f'TIMEBASE=1/{FPS}', f'START={start}', f'END={end}', f'title={title}']
    target.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def verify_render(path, frames):
    data = ffprobe(path, '-show_streams')
    video, audio = (
        next(stream for stream in data['streams'] if stream['codec_type'] == kind)
        for kind in ('video', 'audio')
    )
    if int(video['nb_frames']) != frames or video['avg_frame_rate'] != f'{FPS}/1':
        raise ValueError(f'Unexpected video timing in {path}')
    if abs(float(video['duration']) - float(audio['duration'])) > 2 / FPS:
        raise ValueError(f'Audio and video durations disagree in {path}')


def render(audio, output, height, jobs):
    shots = read_cut(audio_duration(audio))
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='teaser-render-', dir=output.parent) as directory:
        scratch = Path(directory)
        segments = [scratch / f'{i:03}.mp4' for i in range(len(shots))]

        def encode(item):
            i, shot = item
            render_shot(shot, segments[i], height, i == 0, i == len(shots) - 1, 2)
            print(f'Rendered {i + 1}/{len(shots)} · {shot.image.name}', flush=True)

        with ThreadPoolExecutor(max_workers=jobs) as pool:
            list(pool.map(encode, enumerate(shots)))

        concat_file = scratch / 'concat.txt'
        concat_file.write_text(''.join(
            f"file '{segment.name}'\nduration {shot.frames/FPS:.8f}\n"
            for segment, shot in zip(segments, shots)
        ), encoding='utf-8')
        chapters = scratch / 'chapters.txt'
        write_chapters(shots, chapters)
        candidate = scratch / 'release.mp4'
        subprocess.run([
            'ffmpeg', '-nostdin', '-hide_banner', '-loglevel', 'error', '-y',
            '-f', 'concat', '-safe', '1', '-i', str(concat_file), '-i', str(audio),
            '-i', str(chapters), '-map', '0:v:0', '-map', '1:a:0',
            '-map_metadata', '2', '-map_chapters', '2', '-c:v', 'copy',
            '-c:a', 'aac', '-b:a', '192k', '-metadata:s:a:0', 'language=eng',
            '-movflags', '+faststart', str(candidate),
        ], check=True)
        verify_render(candidate, shots[-1].end)
        candidate.replace(output)
    print(f'{output} · {len(shots)} shots · {shots[-1].end / FPS:.2f}s')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audio', type=Path, required=True, help='Local copy of the 5:01 recording')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--height', type=int, choices=(360, 720, 1080), default=1080)
    parser.add_argument('--jobs', type=int, choices=range(1, 9), default=2)
    args = parser.parse_args()
    render(args.audio.resolve(), args.output.resolve(), args.height, args.jobs)


if __name__ == '__main__':
    main()
