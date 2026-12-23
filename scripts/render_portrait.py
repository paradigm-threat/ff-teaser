"""Make the mobile and Instagram versions of the published landscape teaser."""

import argparse
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from textwrap import wrap

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FPS = 30
FONT_PATHS = [
    Path('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'),
    Path('/System/Library/Fonts/Supplemental/Arial Bold.ttf'),
]


def ffmpeg(*args):
    subprocess.run(
        ['ffmpeg', '-nostdin', '-hide_banner', '-loglevel', 'error', '-y', *map(str, args)],
        check=True,
    )


def to_frame(timestamp):
    minutes, seconds = timestamp.split(':')
    return round((int(minutes) * 60 + float(seconds)) * FPS)


def caption_manifest(captions, scratch, font_path):
    size = (900, 198)
    font = ImageFont.truetype(str(font_path), 38)
    blank = scratch / 'blank.png'
    Image.new('RGBA', size).save(blank)
    clips = []

    def append(path, frames):
        if frames > 0:
            clips.append(f"file '{path.name}'\noption framerate 30\nduration {frames/FPS:.9f}\n")

    previous = 0
    blocks = captions.read_text(encoding='utf-8').strip().split('\n\n')[1:]
    for index, block in enumerate(blocks):
        timing, *lines = block.splitlines()
        start, end = map(to_frame, timing.split(' --> '))
        if start < previous:
            raise ValueError(f'Unexpected overlapping caption {timing}')
        append(blank, start - previous)
        message = re.sub(r'<v ([^>]+)>', r'\1: ', ' '.join(lines))
        message = re.sub(r'<[^>]+>', '', message)
        caption = scratch / f'caption-{index:03}.png'
        image = Image.new('RGBA', size)
        draw = ImageDraw.Draw(image)
        width = 39
        wrapped = wrap(message, width)
        while max(font.getlength(line) for line in wrapped) > size[0] - 32:
            width -= 1
            wrapped = wrap(message, width)
        if len(wrapped) > 3:
            raise ValueError(f'Caption needs more than three lines: {timing}')
        draw.rounded_rectangle((2, 2, size[0] - 2, len(wrapped) * 49 + 24), radius=14, fill=(11, 9, 13, 230))
        for line_index, line in enumerate(wrapped):
            draw.text((450, 14 + line_index * 49), line, font=font, anchor='mt', fill='white')
        image.save(caption)
        append(caption, end - start)
        previous = end

    manifest = scratch / 'captions.ffconcat'
    manifest.write_text(''.join(clips) + "file 'blank.png'\noption framerate 30\n", encoding='utf-8')
    return manifest


def probe(path):
    return json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-show_format', '-show_streams', '-of', 'json', str(path),
    ]))


def verify_video(path, duration):
    data = probe(path)
    video = next(stream for stream in data['streams'] if stream['codec_type'] == 'video')
    audio = next(stream for stream in data['streams'] if stream['codec_type'] == 'audio')
    if (video['width'], video['height'], video['avg_frame_rate']) != (1080, 1920, '30/1'):
        raise ValueError(f'Unexpected portrait dimensions or frame rate: {path}')
    if audio['channels'] != 2 or abs(float(data['format']['duration']) - duration) > .12:
        raise ValueError(f'Unexpected audio or duration: {path}')


def render(master, captions, output):
    output.mkdir(parents=True, exist_ok=True)
    font_path = next(path for path in FONT_PATHS if path.is_file())
    cover = Image.open(ROOT / 'social/portrait-cover.jpg').convert('RGB')
    if cover.size != (1080, 1920):
        raise ValueError('Unexpected portrait cover dimensions')
    draw = ImageDraw.Draw(cover)
    disclosure_font = ImageFont.truetype(str(font_path), 26)
    draw.text((540, 592), 'CONCEPT TEASER · AI-GENERATED VISUALS', font=disclosure_font,
              anchor='mm', fill='#fff4e7')
    cover.save(output / 'cover.jpg', quality=92, optimize=True)

    with TemporaryDirectory(prefix='portrait-teaser-') as directory:
        scratch = Path(directory)
        plate = scratch / 'plate.png'
        cover.save(plate)
        manifest = caption_manifest(captions, scratch, font_path)
        full = output / 'teaser-portrait.mp4'
        video_options = ('-c:v', 'libx264', '-threads', '3', '-preset', 'veryfast', '-crf', '21',
                         '-pix_fmt', 'yuv420p', '-r', str(FPS), '-movflags', '+faststart')
        ffmpeg('-i', master, '-loop', '1', '-framerate', FPS, '-i', plate,
               '-f', 'concat', '-safe', '0', '-i', manifest, '-filter_complex_threads', '2',
               '-filter_complex',
               '[0:v]scale=960:540:flags=lanczos,setsar=1[picture];'
               '[1:v][picture]overlay=60:625:shortest=1[vertical];'
               '[vertical][2:v]overlay=78:1180:eof_action=pass:format=yuv420[out]',
               '-map', '[out]', '-map', '0:a:0', '-map_chapters', '-1', '-map_metadata', '-1',
               *video_options, '-c:a', 'copy', full)
        reel = output / 'instagram-reel.mp4'
        ffmpeg('-ss', '55.90', '-i', full, '-t', '29.1', '-map', '0:v:0', '-map', '0:a:0',
               '-vf', 'fade=t=in:d=0.20,fade=t=out:st=28.75:d=0.35',
               '-af', 'afade=t=in:d=0.18,afade=t=out:st=28.5:d=0.6',
               *video_options, '-c:a', 'aac', '-b:a', '192k', reel)
        verify_video(full, float(probe(master)['format']['duration']))
        verify_video(reel, 29.1)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('master', type=Path)
    parser.add_argument('captions', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    render(args.master, args.captions, args.output)
