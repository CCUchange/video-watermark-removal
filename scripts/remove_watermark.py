#!/usr/bin/env python3
'''Cross-platform local watermark remover powered by ffmpeg delogo.

No cloud CLI / mediakit-cli required. Works on Windows, macOS and Linux as
long as ffmpeg and ffprobe are installed and on PATH (or passed explicitly).

The same normalized box JSON format as the cloud mode is used:
    [{'top_left_x': 0.62, 'top_left_y': 0.02,
      'bottom_right_x': 0.98, 'bottom_right_y': 0.16}, ...]

Usage:
    python remove_watermark.py input.mp4 --boxes boxes.json
    python remove_watermark.py input.mp4 --box 0.62,0.02,0.98,0.16 --box 0.02,0.84,0.36,0.97
    python remove_watermark.py input.mp4 --boxes boxes.json --output out.mp4
    python remove_watermark.py input.mp4 --boxes boxes.json --dry-run

Output is written next to the source as '<stem>_去水印<ext>'. The source file
is never overwritten; if the output name already exists, a numeric suffix is
added.

Quality note: delogo interpolates pixels from the edges of the box. It works
best for static, roughly rectangular logos on simple/uniform backgrounds.
For complex textures (faces, trees, busy walls) use the cloud AI mode
(mediakit-cli erase-video-subtitle-pro) when available.
'''

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


def find_tool(exe_name, env_name):
    '''Locate ffmpeg/ffprobe: explicit env var first, then PATH.'''
    env_path = os.environ.get(env_name)
    if env_path and Path(env_path).is_file():
        return env_path
    found = shutil.which(exe_name)
    if found:
        return found
    return None


def probe_size(ffprobe, video_path):
    '''Return (width, height) of the first video stream via ffprobe.'''
    cmd = [
        ffprobe, '-v', 'error',
        '-select_streams', 'v:0',
        '-show_entries', 'stream=width,height',
        '-of', 'json',
        str(video_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True,
                          encoding='utf-8', errors='replace')
    if proc.returncode != 0:
        sys.exit('ffprobe failed to read video: ' + proc.stderr.strip())
    try:
        streams = json.loads(proc.stdout)['streams']
        return int(streams[0]['width']), int(streams[0]['height'])
    except (KeyError, IndexError, ValueError):
        sys.exit('ffprobe returned no video stream metadata.')


def load_boxes(boxes_file, cli_boxes):
    boxes = []
    if boxes_file:
        data = json.loads(Path(boxes_file).read_text(encoding='utf-8-sig'))
        if not isinstance(data, list):
            sys.exit('boxes JSON must be an array of box objects.')
        boxes.extend(data)
    for raw in cli_boxes or []:
        vals = [float(v) for v in raw.split(',')]
        if len(vals) != 4:
            sys.exit('bad --box (need 4 numbers x0,y0,x1,y1): ' + raw)
        x0, y0, x1, y1 = vals
        boxes.append({
            'top_left_x': x0, 'top_left_y': y0,
            'bottom_right_x': x1, 'bottom_right_y': y1,
        })
    if not boxes:
        sys.exit('no boxes given: use --boxes boxes.json or --box x0,y0,x1,y1')
    if len(boxes) > 20:
        print('warning: ' + str(len(boxes)) + ' boxes exceeds the recommended '
              '20; the filter chain may be slow.', file=sys.stderr)
    return boxes


def to_pixel_boxes(boxes, width, height, inset=1):
    '''Convert normalized [0,1] boxes to integer pixels, kept inside frame.'''
    pixel_boxes = []
    for b in boxes:
        try:
            x0 = float(b['top_left_x'])
            y0 = float(b['top_left_y'])
            x1 = float(b['bottom_right_x'])
            y1 = float(b['bottom_right_y'])
        except (KeyError, TypeError, ValueError):
            sys.exit('invalid box object: ' + repr(b))
        if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
            sys.exit('box out of [0,1] range or inverted: ' + repr(b))

        x = round(x0 * width)
        y = round(y0 * height)
        x2 = round(x1 * width)
        y2 = round(y1 * height)

        # delogo needs surrounding pixels; keep the rectangle at least 1px
        # away from every frame edge and at least 2px wide/tall.
        x = max(inset, min(x, width - 2))
        y = max(inset, min(y, height - 2))
        x2 = max(x + 2, min(x2, width - inset))
        y2 = max(y + 2, min(y2, height - inset))
        pixel_boxes.append((x, y, x2 - x, y2 - y))
    return pixel_boxes


def pick_encoder(ffmpeg):
    '''Prefer libx264; fall back to the native mpeg4 encoder.'''
    proc = subprocess.run([ffmpeg, '-hide_banner', '-encoders'],
                          capture_output=True, text=True,
                          encoding='utf-8', errors='replace')
    encoders = proc.stdout or ''
    if 'libx264' in encoders:
        return 'libx264', ['-preset', 'medium', '-crf', '20']
    print('warning: this ffmpeg lacks libx264; falling back to mpeg4 '
          '(larger file, lower quality). Install a full ffmpeg build for '
          'H.264 output.', file=sys.stderr)
    return 'mpeg4', ['-q:v', '3']


def has_filter(ffmpeg, filter_name):
    '''Check whether this ffmpeg build includes a filter (e.g. delogo).'''
    proc = subprocess.run([ffmpeg, '-hide_banner', '-filters'],
                          capture_output=True, text=True,
                          encoding='utf-8', errors='replace')
    return filter_name in (proc.stdout or '')


def default_output_path(video_path):
    p = Path(video_path)
    candidate = p.with_name(p.stem + '_去水印' + p.suffix)
    index = 1
    while candidate.exists():
        candidate = p.with_name(p.stem + '_去水印_' + str(index) + p.suffix)
        index += 1
    return candidate


def main():
    ap = argparse.ArgumentParser(
        description='Remove fixed watermarks/logos locally with ffmpeg delogo.')
    ap.add_argument('video', help='input video path')
    ap.add_argument('--boxes', help='JSON file with normalized box array')
    ap.add_argument('--box', action='append', default=[],
                    help='one normalized box x0,y0,x1,y1; repeatable')
    ap.add_argument('--output', help='output path (default: <stem>_去水印.ext)')
    ap.add_argument('--ffmpeg', help='path to ffmpeg executable')
    ap.add_argument('--ffprobe', help='path to ffprobe executable')
    ap.add_argument('--dry-run', action='store_true',
                    help='print the ffmpeg command without running it')
    args = ap.parse_args()

    video_path = Path(args.video)
    if not video_path.is_file():
        sys.exit('input video not found: ' + str(video_path))

    ffmpeg = args.ffmpeg or find_tool('ffmpeg', 'FFMPEG_BIN')
    ffprobe = args.ffprobe or find_tool('ffprobe', 'FFPROBE_BIN')
    if not ffmpeg:
        sys.exit('ffmpeg not found. Install it and add to PATH, or pass '
                 '--ffmpeg <path>. See references/local-ffmpeg.md.')
    if not ffprobe:
        sys.exit('ffprobe not found. It ships with ffmpeg; install a full '
                 'ffmpeg build or pass --ffprobe <path>.')
    if not has_filter(ffmpeg, 'delogo'):
        sys.exit(
            "this ffmpeg build does not include the 'delogo' filter "
            '(common with stripped/bundled builds such as app-internal '
            'ffmpeg.exe). Install a full ffmpeg build and put it on PATH, '
            'or pass --ffmpeg/--ffprobe to it. See references/local-ffmpeg.md.'
        )

    boxes = load_boxes(args.boxes, args.box)
    width, height = probe_size(ffprobe, video_path)
    pixel_boxes = to_pixel_boxes(boxes, width, height)

    filter_chain = ','.join(
        'delogo=x=' + str(x) + ':y=' + str(y) + ':w=' + str(w) + ':h=' + str(h)
        for x, y, w, h in pixel_boxes
    )

    output_path = Path(args.output) if args.output else default_output_path(video_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    encoder, encoder_args = pick_encoder(ffmpeg)
    cmd = [
        ffmpeg, '-y', '-i', str(video_path),
        '-vf', filter_chain,
        '-c:v', encoder, *encoder_args,
        '-pix_fmt', 'yuv420p',
        '-c:a', 'copy',
        '-movflags', '+faststart',
        str(output_path),
    ]

    print('video: ' + str(video_path) + ' (' + str(width) + 'x' + str(height) + ')')
    print('boxes: ' + str(len(pixel_boxes)) + ' -> ' + str(pixel_boxes))
    print('output: ' + str(output_path))
    print('command: ' + ' '.join(('"' + c + '"') if ' ' in c else c for c in cmd))

    if args.dry_run:
        print('dry-run: not executed.')
        return

    proc = subprocess.run(cmd)
    if proc.returncode != 0:
        sys.exit('ffmpeg failed with exit code ' + str(proc.returncode) + '.')

    if not output_path.is_file() or output_path.stat().st_size < 100 * 1024:
        sys.exit('output missing or smaller than 100KB; check ffmpeg output above.')

    size_mb = output_path.stat().st_size / 1024 / 1024
    print('done: ' + str(output_path) + ' (' + format(size_mb, '.2f') + ' MB)')
    print('note: delogo is a local interpolation fallback; for complex '
          'backgrounds use the cloud AI mode when mediakit-cli is available.')


if __name__ == '__main__':
    main()
