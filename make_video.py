#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
make_video.py — Ghép battle_938.mp4 từ các frame đã render.

  render/frames/frame_0001..0900.png   cảnh 3D (độ phân giải theo --quality khi render)
  render/text/text_0001..0900.png      lớp chữ RGBA 1080x1920 (battle_938.py --text-pass)
  audio/mix.wav                        voice Adam + nhạc + SFX (audio.py)

Xuất: battle_938.mp4 — H.264 High, 1080x1920 (9:16), 30 fps, yuv420p, AAC 48 kHz stereo,
loudness chuẩn hóa ~ -14 LUFS (2 lượt loudnorm), fade-in từ màn hình tối, fade-out cuối.
"""
import argparse
import glob
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
W, H, FPS, NFR = 1080, 1920, 30, 900


def run(cmd, capture=False):
    print("$", " ".join(cmd[:6]), "…" if len(cmd) > 6 else "")
    r = subprocess.run(cmd, capture_output=capture, text=True)
    if r.returncode != 0:
        if capture:
            sys.stderr.write(r.stderr[-4000:])
        raise SystemExit(f"Lỗi lệnh: {cmd[0]} (mã {r.returncode})")
    return r


def check_frames(d, pattern, n):
    miss = [i for i in range(1, n + 1) if not os.path.exists(os.path.join(d, pattern % i))]
    small = [i for i in range(1, n + 1) if i not in miss and os.path.getsize(os.path.join(d, pattern % i)) < 2000]
    return miss, small


def loudnorm_params(wav):
    r = run(["ffmpeg", "-hide_banner", "-nostats", "-i", wav, "-af",
             "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"], capture=True)
    txt = r.stderr
    js = json.loads(txt[txt.rindex("{"):txt.rindex("}") + 1])
    return js


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", default=os.path.join(ROOT, "render", "frames"))
    ap.add_argument("--text", default=os.path.join(ROOT, "render", "text"))
    ap.add_argument("--audio", default=os.path.join(ROOT, "audio", "mix.wav"))
    ap.add_argument("--out", default=os.path.join(ROOT, "battle_938.mp4"))
    ap.add_argument("--crf", default="16")
    a = ap.parse_args()

    miss, small = check_frames(a.frames, "frame_%04d.png", NFR)
    if miss or small:
        raise SystemExit(f"Thiếu frame 3D: {miss[:20]}… ({len(miss)}), frame hỏng/placeholder: {small[:20]} ({len(small)})")
    tmiss, _ = check_frames(a.text, "text_%04d.png", NFR)
    if tmiss:
        raise SystemExit(f"Thiếu frame chữ: {tmiss[:20]} ({len(tmiss)})")

    ln = loudnorm_params(a.audio)
    af = ("loudnorm=I=-14:TP=-1.5:LRA=11:linear=true:"
          f"measured_I={ln['input_i']}:measured_TP={ln['input_tp']}:measured_LRA={ln['input_lra']}:"
          f"measured_thresh={ln['input_thresh']}:offset={ln['target_offset']},aresample=48000")
    vf = (f"[0:v]scale={W}:{H}:flags=lanczos,unsharp=5:5:0.35:5:5:0.0,setsar=1[bg];"
          f"[1:v]format=rgba[tx];"
          f"[bg][tx]overlay=0:0:format=auto,"
          f"fade=t=in:st=0:d=0.8,fade=t=out:st=29.35:d=0.65,format=yuv420p[v]")
    cmd = ["ffmpeg", "-hide_banner", "-y",
           "-framerate", str(FPS), "-start_number", "1", "-i", os.path.join(a.frames, "frame_%04d.png"),
           "-framerate", str(FPS), "-start_number", "1", "-i", os.path.join(a.text, "text_%04d.png"),
           "-i", a.audio,
           "-filter_complex", vf, "-map", "[v]", "-map", "2:a", "-af", af,
           "-frames:v", str(NFR),
           "-c:v", "libx264", "-preset", "slow", "-crf", a.crf, "-profile:v", "high", "-level", "4.2",
           "-pix_fmt", "yuv420p", "-r", str(FPS), "-g", "60", "-bf", "2",
           "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
           "-t", "30", "-movflags", "+faststart", a.out]
    run(cmd)
    # kiểm tra đầu ra
    pr = run(["ffprobe", "-v", "error", "-show_entries",
              "stream=codec_name,width,height,r_frame_rate,nb_frames,pix_fmt,sample_rate,channels:format=duration,size",
              "-of", "json", a.out], capture=True)
    info = json.loads(pr.stdout)
    print(json.dumps(info, indent=1))
    v = [s for s in info["streams"] if s.get("width")][0]
    assert (v["width"], v["height"]) == (W, H), "sai độ phân giải"
    assert v["r_frame_rate"] == f"{FPS}/1", "sai fps"
    assert abs(float(info["format"]["duration"]) - 30.0) < 0.1, "sai thời lượng"
    print("OK:", a.out)


if __name__ == "__main__":
    main()
