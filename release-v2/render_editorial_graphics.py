"""Build the teaser’s editorial cards and end-of-broadcast animation."""

from math import exp, sin
from pathlib import Path
from random import Random
import subprocess

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
MENLO = '/System/Library/Fonts/Menlo.ttc'
BASKERVILLE = '/System/Library/Fonts/Supplemental/Baskerville.ttc'
SIZE = 1920, 1080
FPS = 30


def concept_disclosure():
    slate = Image.new('RGB', SIZE, '#090b12')
    draw = ImageDraw.Draw(slate)
    headline = ImageFont.truetype(BASKERVILLE, 96)
    disclosure = ImageFont.truetype(MENLO, 42)
    center = SIZE[0] // 2
    draw.text((center, 475), 'Concept teaser only',
              anchor='mm', fill='#f4eee2', font=headline)
    draw.text((center, 608), 'All visuals are AI-generated.',
              anchor='mm', fill='#d8dce4', font=disclosure)
    slate.save(ROOT / 'concept-disclosure.png')


def dossier():
    page = Image.new('RGB', SIZE, '#111521')
    draw = ImageDraw.Draw(page)
    draw.rectangle((300, 110, 1620, 970), fill='#e5dac0')
    draw.rectangle((355, 163, 1565, 913), outline='#a69980', width=2)
    label = ImageFont.truetype(MENLO, 31)
    title = ImageFont.truetype(MENLO, 57)
    ink = '#212024'
    draw.text((420, 235), 'ARCHIVIST RECORD   /   FILE C0', fill=ink, font=label)
    draw.line((420, 315, 1500, 315), fill=ink, width=3)
    draw.text((420, 371), 'LUNAR INSTALLATION', fill=ink, font=title)
    draw.text((420, 478), 'INTERCEPTION AND SUPPRESSION', fill=ink, font=label)
    draw.text((420, 530), 'QUATRAIN X-72', fill=ink, font=label)
    for box in [(420, 636, 1320, 668), (420, 703, 1474, 735), (420, 770, 1120, 802)]:
        draw.rectangle(box, fill=ink)
    draw.text((1149, 850), 'ACCESS RESTRICTED', fill='#962e29', font=label)
    page.save(ROOT / 'classified-record.png')


def signal():
    frames = 313
    rng = Random(19286)
    command = ['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
               '-s', f'{SIZE[0]}x{SIZE[1]}', '-r', str(FPS), '-i', '-', '-an',
               '-c:v', 'libx264', '-preset', 'fast', '-crf', '17', '-pix_fmt', 'yuv420p',
               '-movflags', '+faststart', str(ROOT / 'crt-trace.mp4')]
    tube = Image.new('RGB', SIZE, (5, 7, 9))
    draw = ImageDraw.Draw(tube)
    draw.rounded_rectangle((230, 134, 1690, 946), radius=125, fill='#151919', outline='#28302d', width=7)
    draw.rounded_rectangle((266, 170, 1654, 910), radius=108, fill='#111613', outline='#202c25', width=3)
    for y in range(206, 893, 5):
        draw.line((306, y, 1614, y), fill=(14, 22, 19), width=1)
    with subprocess.Popen(command, stdin=subprocess.PIPE) as encode:
        for frame in range(frames):
            time = frame / FPS
            image = tube.copy()
            layer = ImageDraw.Draw(image)
            collapse = exp(-max(0, time - 2.8) * 1.23)
            power = max(0, min(1, (8.9 - time) / 2.3))
            for row in range(-6, 7):
                center = 540 + row * 42 * collapse
                curve = [(x, center + (sin(x * .058 + time * 5 + row * .33) * 9
                                       + rng.uniform(-4, 4)) * collapse)
                         for x in range(326, 1595, 14)]
                gain = power * max(collapse, .26) * (1 if row == 0 else collapse)
                layer.line(curve, fill=(int(80 * gain), int(168 * gain), int(132 * gain)), width=2)
            if collapse < .2:
                bright = power * (1 - collapse)
                layer.line((350, 540, 1570, 540), fill=(int(106 * bright), int(220 * bright),
                                                        int(165 * bright)), width=2)
            encode.stdin.write(image.tobytes())
        encode.stdin.close()
        if encode.wait():
            raise SystemExit('Could not encode the broadcast animation')


if __name__ == '__main__':
    concept_disclosure()
    dossier()
    signal()
