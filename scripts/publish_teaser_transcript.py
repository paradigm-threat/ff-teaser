"""Build the static text alternative from the shot list and caption cues."""

import argparse
from html import escape
import json
from pathlib import Path
import re

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('output', type=Path)
parser.add_argument('--cut', type=Path, default=root / 'teaser-cut.json')
args = parser.parse_args()
shots = json.loads(args.cut.read_text(encoding='utf-8'))
captions = (root / 'stars-die.en.vtt').read_text(encoding='utf-8')
entries = [(shot['at'], 'Picture', shot['scene']) for shot in shots]
speaker = ''
for cue in captions.strip().split('\n\n')[1:]:
    interval, *lines = cue.splitlines()
    minutes, seconds = interval.split(' --> ')[0].split(':')
    text = ' '.join(lines)
    voice = re.match(r'<v ([^>]+)>', text)
    if voice:
        speaker = voice[1]
        text = text[voice.end():]
    entries.append((int(minutes) * 60 + float(seconds), 'Sound' if text.startswith('[') else speaker, text))

items = []
for start, source, text in sorted(entries):
    minutes, seconds = divmod(int(start), 60)
    items.append(f'<li><time datetime="PT{start:g}S">{minutes}:{seconds:02}</time> '
                 f'<strong>{escape(source)}</strong> {escape(text)}</li>')

args.output.write_text(
    """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Stars Die Teaser · Descriptive transcript</title>
<style>html{color-scheme:light dark}body{font:1.125rem/1.6 system-ui,sans-serif;max-width:48rem;margin:2rem auto;padding:0 1rem}li{margin:.5em 0}time{font-variant-numeric:tabular-nums;margin-right:.5ch}</style>
<main><h1>Stars Die Teaser</h1><p>Descriptive transcript. Music by Porcupine Tree.</p>
<p><a href="https://www.forgottenfuturebook.com/media/">Watch the teaser</a></p>
<ol>""" + '\n'.join(items) + '</ol></main></html>\n', encoding='utf-8',
)
