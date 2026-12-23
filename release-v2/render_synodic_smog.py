from math import pi, sin
from pathlib import Path
from random import Random
import subprocess

from PIL import Image, ImageChops, ImageDraw, ImageFilter

WIDTH, HEIGHT, FPS, FRAMES = 1920, 1080, 30, 260
SIZE = WIDTH, HEIGHT
CLOUD_SIZE = 384, 216
OUT = Path(__file__).with_name("synodic-smog.mp4")
rng = Random(25042)


def smooth_noise(width, height, layers):
    field = Image.new("L", (width, height), 128)
    for columns, rows, weight in layers:
        cells = Image.new("L", (columns, rows))
        cells.putdata([rng.randrange(256) for _ in range(columns * rows)])
        field = Image.blend(field, cells.resize(field.size, Image.Resampling.BICUBIC), weight)
    return field


def ramp(stops):
    column = Image.new("RGB", (1, HEIGHT))
    draw = ImageDraw.Draw(column)
    for (low, a), (high, b) in zip(stops, stops[1:]):
        for y in range(low, high + 1):
            blend = (y - low) / (high - low)
            draw.point((0, y), tuple(round(x + (z - x) * blend) for x, z in zip(a, b)))
    return column.resize(SIZE)


sky = ramp([(0, (3, 8, 22)), (400, (12, 26, 48)), (740, (61, 63, 78)),
            (806, (120, 88, 74)), (1079, (120, 88, 74))])
stars = Image.new("RGB", SIZE)
draw = ImageDraw.Draw(stars)
for _ in range(790):
    x, y = rng.randrange(WIDTH), rng.randrange(717)
    light = int(14 + 205 * rng.random() ** 3)
    radius = 1 if light >= 135 else 0
    color = (int(light * .82), int(light * .9), light)
    draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=color)
sky = ImageChops.add(sky, ImageChops.add(stars, stars.filter(ImageFilter.GaussianBlur(2))))
haze = ramp([(0, (5, 9, 17)), (500, (17, 21, 26)), (755, (52, 46, 48)),
             (806, (86, 62, 58)), (1079, (86, 62, 58))])
cloud_noise = smooth_noise(780, 270, [(7, 4, .63), (23, 10, .35), (84, 34, .17)])
shore = Image.new("RGBA", SIZE)
draw = ImageDraw.Draw(shore)
for level, color, amplitude in [(799, (33, 35, 44, 255), 33), (812, (18, 24, 33, 255), 15)]:
    ridge = [(x, level - amplitude * (.6 * sin(x * .0036 + level) ** 2
              + .3 * sin(x * .0104) ** 2 + .1 * sin(x * .033) ** 2))
             for x in range(0, WIDTH + 8, 8)]
    draw.polygon(ridge + [(WIDTH, HEIGHT), (0, HEIGHT)], fill=color)
water_top = 817
water = ramp([(0, (22, 28, 38)), (817, (33, 40, 49)), (1079, (7, 12, 21))]).crop(
    (0, water_top, WIDTH, HEIGHT))
ripples = [(rng.randrange(WIDTH), 2 + int(rng.random() ** 1.8 * 258), rng.randrange(4, 110),
            rng.random() * 2 * pi) for _ in range(2050)]
cloud_glow = Image.new("RGB", SIZE, (143, 104, 79))

command = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS),
           "-i", "pipe:0", "-an", "-c:v", "libx264", "-crf", "17", "-preset", "fast",
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(OUT)]
with subprocess.Popen(command, stdin=subprocess.PIPE) as ffmpeg:
    for i in range(FRAMES):
        t = i / (FRAMES - 1)
        offset = 89 - round(t * 76)
        scroll = cloud_noise.crop((offset, 23, offset + CLOUD_SIZE[0], 23 + CLOUD_SIZE[1]))
        values = []
        rim = []
        for index, n in enumerate(scroll.getdata()):
            x, y = index % CLOUD_SIZE[0], index // CLOUD_SIZE[0]
            front = -150 + 640 * t + 50 * sin(y * .023 + .9) + 17 * sin(y * .078)
            edge = front - x + (n - 128) * 1.45
            coverage = max(0.0, min(1.0, edge / 95))
            bank = max(0, min(255, round(255 * coverage * coverage * (3 - 2 * coverage))))
            values.append(bank)
            rim.append(max(0, round((41 - abs(edge - 36)) * .54)) * min(1, y / 85))
        mask = Image.new("L", CLOUD_SIZE)
        mask.putdata(values)
        cloud = ImageChops.add(haze, scroll.resize(SIZE, Image.Resampling.BICUBIC)
                               .point(lambda n: max(0, (n - 106) // 3)).convert("RGB"))
        frame = Image.composite(cloud, sky, mask.resize(SIZE, Image.Resampling.BICUBIC))
        edge_mask = Image.new("L", CLOUD_SIZE)
        edge_mask.putdata([round(x) for x in rim])
        frame = Image.composite(cloud_glow, frame, edge_mask.resize(SIZE, Image.Resampling.BICUBIC))
        frame.paste(shore, (0, 0), shore)
        surface = water.copy()
        brush = ImageDraw.Draw(surface)
        for x, y, length, phase in ripples:
            glint = (1 + sin(phase + t * (8 + y / 35))) * (1 - y / 400)
            shift = round((y / 45 + .5) * sin(phase / 2 + t * 4))
            light = int(4 + 8 * glint * (1 - .65 * t))
            shade = (13 + light, 21 + light, 31 + light)
            brush.line((x + shift, y, x + shift + max(2, int(length * (.2 + y / 315))), y), fill=shade)
        frame.paste(surface, (0, water_top))
        ffmpeg.stdin.write(frame.tobytes())
    ffmpeg.stdin.close()
    if ffmpeg.wait():
        raise SystemExit("Could not encode the animation")
print(OUT)
