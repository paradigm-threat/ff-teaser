"""Reframe the teaser for full-screen phones and vertical social playback."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
FPS = 30
SIZE = (1080, 1920)
CUT = ROOT / 'teaser-cut-v4.json'
FONT_PATHS = [
    Path('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'),
    Path('/System/Library/Fonts/Supplemental/Arial Bold.ttf'),
]
# Fractions of the available horizontal travel. The default keeps faces and
# landscape subjects near the center while allowing a slow lateral reveal.
PORTRAIT_CENTERS = {
    12.84: .76, 25.8: .40, 46.68: .42, 104.78: .57, 169.02: .52,
    176.32: .56, 184.62: .38, 209.02: .42, 229.65: .61, 232.0: .42,
}
PORTRAIT_TRAVEL = {25.8: (.19, .59), 204.0: (.13, .85)}
VIDEO_OPTIONS = (
    '-c:v', 'libx264', '-threads', '2', '-preset', 'veryfast', '-crf', '20',
    '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709',
    '-color_trc', 'bt709',
)


def ffmpeg(*args):
    subprocess.run(
        ['ffmpeg', '-nostdin', '-hide_banner', '-loglevel', 'error', '-y', *map(str, args)],
        check=True,
    )


def probe(path):
    return json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-show_format', '-show_streams', '-of', 'json', str(path),
    ]))


def to_frame(timestamp):
    minutes, seconds = timestamp.split(':')
    return round((int(minutes) * 60 + float(seconds)) * FPS)


def portrait_graphics(scratch, font_path):
    def label(draw, text, y, size, color='#fff4e7'):
        draw.text((540, y), text, font=ImageFont.truetype(str(font_path), size), anchor='mm', fill=color)

    def branded(background, headline):
        image = background.convert('RGBA')
        width, height = image.size
        shade = Image.linear_gradient('L').resize((width, height)).point(lambda value: min(195, max(0, (value - 85) * 2)))
        overlay = Image.new('RGBA', image.size, '#080910')
        overlay.putalpha(shade)
        image = Image.alpha_composite(image, overlay)
        logo = Image.open(ROOT / 'social/portrait-wordmark.webp').convert('RGBA')
        image.alpha_composite(logo, ((width - logo.width) // 2, 720))
        draw = ImageDraw.Draw(image)
        label(draw, headline, 1070, 81)
        label(draw, 'CONCEPT TEASER · AI-GENERATED VISUALS', 1160, 28)
        return image.convert('RGB')

    moon = Image.open(ROOT / 'release-v2/capacitor-charges.png')
    cover = branded(ImageOps.fit(moon, SIZE, centering=(.54, .5)), 'STARS DIE')
    cover.save(scratch / 'cover.jpg', quality=93, optimize=True)

    disclosure = Image.new('RGB', SIZE, '#090b12')
    draw = ImageDraw.Draw(disclosure)
    label(draw, 'Concept teaser only', 875, 72)
    label(draw, 'All visuals are AI-generated.', 992, 41, '#d8dce4')
    disclosure.save(scratch / 'disclosure.png')

    dossier = Image.new('RGB', SIZE, '#17171e')
    draw = ImageDraw.Draw(dossier)
    draw.rounded_rectangle((82, 432, 998, 1430), radius=12, fill='#e5dac0')
    draw.rectangle((118, 468, 962, 1394), outline='#a29478', width=3)
    label(draw, 'ARCHIVIST RECORD / FILE C0', 570, 29, '#39332b')
    draw.line((165, 635, 915, 635), fill='#39332b', width=3)
    label(draw, 'LUNAR INSTALLATION', 731, 49, '#212024')
    label(draw, 'INTERCEPTION AND SUPPRESSION', 830, 27, '#39332b')
    label(draw, 'QUATRAIN X-72', 910, 32, '#39332b')
    for y, x in ((1003, 890), (1070, 845), (1137, 735)):
        draw.rectangle((164, y, x, y + 26), fill='#212024')
    label(draw, 'ACCESS RESTRICTED', 1290, 32, '#962e29')
    dossier.save(scratch / 'dossier.png')

    title = branded(Image.new('RGB', SIZE, '#090b12'), 'STARS DIE')
    title.save(scratch / 'title.png')


def fit_caption(message, font_path, width):
    for size in range(45, 35, -1):
        font = ImageFont.truetype(str(font_path), size)
        lines = []
        line = ''
        for word in message.split():
            candidate = f'{line} {word}' if line else word
            if line and font.getlength(candidate) > width:
                lines.append(line)
                line = word
            else:
                line = candidate
        if line:
            lines.append(line)
        if len(lines) <= 3 and all(font.getlength(line) <= width for line in lines):
            return font, lines
    raise ValueError(f'Caption is too long for the portrait frame: {message}')


def caption_images(captions, scratch, font_path):
    size = (880, 184)
    blank = scratch / 'blank.png'
    Image.new('RGBA', size).save(blank)
    cues = []
    for index, block in enumerate(captions.read_text(encoding='utf-8').strip().split('\n\n')[1:]):
        timing, *lines = block.splitlines()
        start, end = map(to_frame, timing.split(' --> '))
        if cues and start < cues[-1][1]:
            raise ValueError(f'Unexpected overlapping caption {timing}')
        message = re.sub(r'<v ([^>]+)>', r'\1: ', ' '.join(lines))
        message = re.sub(r'<[^>]+>', '', message)
        caption = scratch / f'caption-{index:03}.png'
        image = Image.new('RGBA', size)
        draw = ImageDraw.Draw(image)
        font, wrapped = fit_caption(message, font_path, size[0] - 48)
        draw.rounded_rectangle((4, 4, size[0] - 4, len(wrapped) * 51 + 24), radius=15, fill=(11, 9, 13, 215))
        for offset, line in enumerate(wrapped):
            draw.text((440, 13 + offset * 51), line, font=font, anchor='mt', fill='white')
        image.save(caption)
        cues.append((start, end, caption))
    return blank, cues


def shot_captions(blank, cues, start, end, manifest):
    clips = []

    def append(image, frames):
        if frames:
            clips.append(f"file '{image.name}'\noption framerate 30\nduration {frames/FPS:.9f}\n")

    previous = start
    for cue_start, cue_end, image in cues:
        a, b = max(start, cue_start), min(end, cue_end)
        if a < b:
            append(blank, a - previous)
            append(image, b - a)
            previous = b
    append(blank, end - previous)
    clips.append("file 'blank.png'\noption framerate 30\n")
    manifest.write_text(''.join(clips), encoding='utf-8')


def frame_shot(entry, index, start, end, scratch, blank, cues, last):
    cards = {0: 'disclosure.png', 7.32: 'dossier.png', 297.75: 'title.png'}
    at = entry['at']
    frames = end - start
    animated = 'video' in entry
    source = scratch / cards[at] if at in cards else ROOT / (entry.get('image') or entry['video'])
    filters = [f'fps={FPS}']
    if not animated:
        filters.append(f'loop=loop={frames-1}:size=1:start=0')
    if at not in cards:
        center = PORTRAIT_CENTERS.get(at, .5)
        swing = (-1 if index % 2 else 1) * min(.13, .055 + frames / FPS * .005)
        phase = f'(1-cos(PI*n/{max(1,frames-1)}))/2'
        a, b = PORTRAIT_TRAVEL.get(at, (center-swing, center+swing))
        x = f'(iw-ow)*({a:.5f}+{b-a:.5f}*{phase})'
        filters.append(f"crop=w='trunc(ih*9/32)*2':h='trunc(ih/2)*2':x='{x}':y=0")
        filters.append('scale=1080:1920:flags=lanczos:out_color_matrix=bt709')
    filters += ['setsar=1', 'format=yuv420p']
    if index == 0:
        filters.append('fade=t=in:n=19')
    if last:
        filters.append(f'fade=t=out:s={frames-18}:n=17')
    manifest = scratch / f'shot-{index:03}.ffconcat'
    shot_captions(blank, cues, start, end, manifest)
    result = scratch / f'shot-{index:03}.mp4'
    ffmpeg('-i', source, '-f', 'concat', '-safe', '0', '-i', manifest, '-filter_complex_threads', 1,
           '-filter_complex', f"[0:v]{','.join(filters)}[picture];[picture][1:v]overlay=75:1232:eof_action=pass[out]",
           '-map', '[out]', '-frames:v', frames, '-an', *VIDEO_OPTIONS, result)
    print(f'Framed shot {index + 1}: {at:g}s', flush=True)
    return result


def verify_video(path, elapsed, frames=None):
    data = probe(path)
    video = next(stream for stream in data['streams'] if stream['codec_type'] == 'video')
    audio = next(stream for stream in data['streams'] if stream['codec_type'] == 'audio')
    if (video['width'], video['height'], video['avg_frame_rate']) != (*SIZE, '30/1'):
        raise ValueError(f'Unexpected portrait dimensions or frame rate: {path}')
    if audio['channels'] != 2 or abs(float(data['format']['duration']) - elapsed) > .12:
        raise ValueError(f'Unexpected audio or duration: {path}')
    if frames is not None and int(video['nb_frames']) != frames:
        raise ValueError(f'Unexpected portrait frame count: {path}')


def render_short(full, title, output):
    ffmpeg('-ss', '65.56', '-i', full, '-i', title, '-t', '29.1',
           '-filter_complex_threads', 1, '-filter_complex',
           "[0:v][1:v]overlay=enable='gte(t,26.3)':eof_action=repeat,"
           "fade=t=in:d=0.18,fade=t=out:st=28.7:d=0.4[out]",
           '-map', '[out]', '-map', '0:a:0', '-map_chapters', '-1', '-map_metadata', '-1',
           '-af', 'afade=t=in:d=0.18,afade=t=out:st=28.5:d=0.6',
           *VIDEO_OPTIONS, '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', output)


def render(master, captions, output, jobs, cut=CUT):
    output.mkdir(parents=True, exist_ok=True)
    font_path = next(path for path in FONT_PATHS if path.is_file())
    master_probe = probe(master)
    frames = int(next(stream for stream in master_probe['streams'] if stream['codec_type'] == 'video')['nb_frames'])
    entries = json.loads(cut.read_text(encoding='utf-8'))
    starts = [round(entry['at'] * FPS) for entry in entries]
    with TemporaryDirectory(prefix='portrait-teaser-') as directory:
        scratch = Path(directory)
        portrait_graphics(scratch, font_path)
        blank, cues = caption_images(captions, scratch, font_path)
        ends = starts[1:] + [frames]

        def encode(job):
            index, entry, start, end = job
            return frame_shot(entry, index, start, end, scratch, blank, cues, index == len(entries) - 1)

        with ThreadPoolExecutor(max_workers=jobs) as executor:
            shots = list(executor.map(encode, zip(range(len(entries)), entries, starts, ends)))
        concat = scratch / 'portrait.ffconcat'
        concat.write_text(''.join(
            f"file '{shot.name}'\nduration {(end-start)/FPS:.8f}\n"
            for shot, start, end in zip(shots, starts, ends)
        ), encoding='utf-8')
        full = output / 'teaser-portrait.mp4'
        ffmpeg('-f', 'concat', '-safe', '1', '-i', concat, '-i', master,
               '-map', '0:v:0', '-map', '1:a:0', '-map_chapters', '1', '-map_metadata', '1',
               '-c', 'copy', '-movflags', '+faststart', full)
        verify_video(full, float(master_probe['format']['duration']), frames)
        social = output / 'vertical-short.mp4'
        render_short(full, scratch / 'title.png', social)
        verify_video(social, 29.1)
        (output / 'cover.jpg').write_bytes((scratch / 'cover.jpg').read_bytes())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('master', type=Path)
    parser.add_argument('captions', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--jobs', type=int, default=2, choices=range(1, 9))
    parser.add_argument('--cut', type=Path, default=CUT)
    args = parser.parse_args()
    render(args.master, args.captions, args.output, args.jobs, args.cut)
