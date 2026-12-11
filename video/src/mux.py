#!/usr/bin/env python3
"""Ghép hình + tiếng, chuẩn hoá độ lớn -14 LUFS (2 lượt loudnorm).
Dùng: python3 mux.py video_noaudio.mp4 audio.wav out.mp4"""
import json
import re
import subprocess
import sys

vid, wav, out = sys.argv[1:4]
TARGET = 'I=-14:TP=-1.0:LRA=11'

r = subprocess.run(['ffmpeg', '-hide_banner', '-i', wav, '-af', f'loudnorm={TARGET}:print_format=json', '-f', 'null', '-'],
                   capture_output=True, text=True, check=True)
m = json.loads(re.search(r'\{[^{}]*"input_i"[^{}]*\}', r.stderr, re.S).group(0))
print('measured:', {k: m[k] for k in ('input_i', 'input_tp', 'input_lra', 'input_thresh', 'target_offset')})
af = (f"loudnorm={TARGET}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
      f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
subprocess.run(['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-i', vid, '-i', wav, '-map', '0:v:0', '-map', '1:a:0',
                '-af', af, '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-ar', '44100', '-shortest',
                '-movflags', '+faststart', out], check=True)
print('wrote', out)
