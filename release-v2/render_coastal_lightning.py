"""Render the coastal lightning shot at native 1080p."""

from math import exp, sin
from pathlib import Path
from random import Random
import subprocess

from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent
W, H, FPS = 1920, 1080, 30
HORIZON = 633
SIZE = W, H


def gradient(stops):
    edge = Image.new('RGB', (1, H))
    draw = ImageDraw.Draw(edge)
    for (top, a), (bottom, b) in zip(stops, stops[1:]):
        for y in range(top, bottom + 1):
            ratio = (y - top) / (bottom - top)
            draw.point((0, y), tuple(round(low + (high - low) * ratio) for low, high in zip(a, b)))
    return edge.resize(SIZE)


def ridge(draw, elevation, color, phase, scale):
    points = [(x, elevation - scale * (sin(x * .0031 + phase) ** 2
               + .52 * sin(x * .0089 + phase) ** 2 + .18 * sin(x * .022) ** 2))
              for x in range(0, W + 7, 7)]
    draw.polygon(points + [(W, HORIZON + 1), (0, HORIZON + 1)], fill=color)


def make_coast():
    sky = gradient([(0, (5, 10, 21)), (403, (11, 21, 36)), (632, (46, 53, 63)),
                    (633, (31, 42, 55)), (H - 1, (5, 10, 17))])
    rng = Random(418)
    for columns, rows, strength in [(9, 5, 32), (23, 10, 10)]:
        cells = Image.new('L', (columns, rows))
        cells.putdata([rng.randrange(strength) for _ in range(columns * rows)])
        clouds = cells.resize((W, 607), Image.Resampling.BICUBIC)
        sky.paste(ImageChops.add(sky.crop((0, 0, W, 607)), clouds.convert('RGB')), (0, 0))
    draw = ImageDraw.Draw(sky)
    ridge(draw, 622, (42, 52, 65), .9, 46)
    ridge(draw, 641, (25, 36, 49), 2.1, 24)
    draw.polygon([(0, 753), (144, 712), (277, 692), (396, 681), (541, 682), (679, 661),
                  (903, 650), (778, 699), (562, 752), (440, 850), (272, H), (0, H)], fill='#0c121c')
    return sky


def discharge(x, origin, seed):
    rng = Random(seed)
    points = [(origin, 198)]
    while points[-1][1] < 592:
        prev_x, prev_y = points[-1]
        towards = (x - prev_x) * .13
        points.append((round(prev_x + towards + rng.randint(-56, 49)), prev_y + rng.randint(19, 33)))
    branches = []
    for i, side in [(3, -1), (7, 1), (11, -1)]:
        branch = [points[i]]
        for _ in range(5):
            bx, by = branch[-1]
            branch.append((bx + side * rng.randrange(15, 36), by + rng.randrange(6, 27)))
        branches.append(branch)
    light = Image.new('RGB', SIZE)
    brush = ImageDraw.Draw(light)
    for branch in branches:
        brush.line(branch, fill=(83, 116, 163), width=2)
    brush.line(points, fill=(157, 199, 250), width=4)
    brush.line(points, fill=(211, 233, 255), width=2)
    brush.ellipse((x - 24, 600, x + 24, 612), fill=(40, 60, 86))
    return ImageChops.add(light, light.filter(ImageFilter.GaussianBlur(18)))


rng = Random(25908)
wavelets = [(rng.randrange(280, W), rng.randrange(HORIZON + 4, H - 1),
            rng.randrange(5, 113), rng.random() * 6.28) for _ in range(1950)]


def water(draw, time, light_x, glow):
    for x, y, length, phase in wavelets:
        depth = (y - HORIZON) / (H - HORIZON)
        shore = max(0, 720 - (y - HORIZON) * 3)
        if x < shore:
            continue
        reflected = max(0, 1 - abs(x - light_x) / (80 + 240 * depth)) * glow
        variation = (1 + sin(phase + time * (1.5 + depth * 1.2))) * (1 - depth * .7)
        value = int((3 + 5 * variation + 42 * reflected) * (.8 + .2 * depth))
        draw.line((x, y, x + max(1, int(length * (.13 + depth * .72))), y),
                  fill=(12 + value, 20 + value, 32 + value), width=1)


def storm():
    scene = make_coast()
    strikes = [(1.87, 1390, discharge(1390, 1199, 11)),
               (7.40, 1040, discharge(1040, 1194, 19)),
               (11.20, 1645, discharge(1645, 1476, 32))]
    command = ['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
               '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-an', '-c:v', 'libx264',
               '-preset', 'fast', '-crf', '17', '-pix_fmt', 'yuv420p',
               '-movflags', '+faststart', str(ROOT / 'coastal-lightning.mp4')]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as encode:
        for tick in range(444):
            t = tick / FPS
            when, location, light = min(strikes, key=lambda strike: abs(strike[0] - t))
            age = t - when
            image = scene.copy()
            reflection = exp(-age * 2.2) if age >= 0 else 0
            water(ImageDraw.Draw(image), t, location, reflection)
            if 0 <= age < .8:
                strength = exp(-age * 5)
                image = ImageChops.add(image, Image.blend(Image.new('RGB', SIZE), light, strength))
            encode.stdin.write(image.tobytes())
        encode.stdin.close()
        if encode.wait():
            raise SystemExit('Could not encode the coastal lightning')


if __name__ == '__main__':
    storm()
