"""Xếp các câu thuyết minh vào khung thời gian của từng đoạn, tính thời điểm phụ đề.

  python vo_fit.py            → assets/voice/vo_timing.json (+ báo đoạn nào thừa/thiếu thời gian)
  python vo_fit.py --speeds   → ghi thêm assets/voice/speeds.json: tốc độ đọc đề xuất để mỗi đoạn
                                lấp kín khung của nó; sau đó chạy lại voiceover.py cho các đoạn cần đổi.
"""
import json, re, sys, wave
from pathlib import Path
import numpy as np
from narration import SECTIONS, GAP

ROOT = Path(__file__).resolve().parent.parent
VO = ROOT / "assets" / "voice"; CLIPS = VO / "clips"
SPEEDS = VO / "speeds.json"
FR = 0.01            # khung phân tích 10 ms


def load(p):
    with wave.open(str(p)) as w:
        sr, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
        a = np.frombuffer(w.readframes(n), np.int16).astype(np.float32) / 32768.0
    return a.reshape(-1, ch).mean(1), sr


def rms_frames(a, sr):
    h = int(sr * FR); n = len(a) // h
    return np.sqrt((a[: n * h].reshape(n, h) ** 2).mean(1) + 1e-12)


def analyse(cid):
    a, sr = load(CLIPS / f"{cid}.wav")
    r = rms_frames(a, sr); db = 20 * np.log10(r / r.max())
    on = np.where(db > -40)[0]
    i0 = max(0, on[0] - 4); i1 = min(len(r), on[-1] + 8)          # chừa 40 ms đầu, 80 ms cuối
    # các khoảng lặng (>= 60 ms dưới -32 dB) bên trong câu → điểm ngắt phụ đề
    quiet = db[i0:i1] < -32
    pauses, k = [], 0
    while k < len(quiet):
        if quiet[k]:
            j = k
            while j < len(quiet) and quiet[j]: j += 1
            if j - k >= 6 and k > 0 and j < len(quiet): pauses.append((k + j) / 2 * FR)
            k = j
        else:
            k += 1
    return dict(sr=sr, trim0=i0 * FR, dur=(i1 - i0) * FR, pauses=pauses)


def syl(t):
    return sum(8 if re.fullmatch(r"\d{4}[,.!?]*", w) else 1 for w in t.split())


def place(sec, durs, k=1.0):
    """Đặt các câu nối tiếp (thời lượng chia cho k); trả về danh sách thời điểm bắt đầu và lúc kết thúc."""
    t = sec["t0"]; starts = []
    for c, d in zip(sec["clips"], durs):
        t = max(t, c.get("at", 0.0))
        starts.append(t); t += d / k + GAP
    return starts, t - GAP


def main():
    speeds = json.loads(SPEEDS.read_text()) if SPEEDS.exists() else {}
    out = dict(clips=[], subs=[], sections=[]); suggest = {}
    for sec in SECTIONS:
        info = [analyse(c["id"]) for c in sec["clips"]]
        durs = [i["dur"] for i in info]
        starts, end = place(sec, durs)
        sp = float(speeds.get(sec["id"], 1.1))
        # hệ số k để đoạn kết thúc đúng t1 - 0,05 s
        lo, hi = 0.6, 1.6
        for _ in range(40):
            mid = (lo + hi) / 2
            if place(sec, durs, mid)[1] > sec["t1"] - 0.05: lo = mid
            else: hi = mid
        suggest[sec["id"]] = round(min(1.30, max(0.95, sp * hi)), 3)
        slack = sec["t1"] - end
        out["sections"].append(dict(id=sec["id"], t0=sec["t0"], t1=sec["t1"], end=round(end, 3),
                                    slack=round(slack, 3), speed=sp))
        print(f"{sec['id']:<12} {sec['t0']:6.2f}–{sec['t1']:6.2f}  lời kết thúc {end:6.2f}  "
              f"{'THỪA' if slack < 0 else 'trống'} {abs(slack):.2f}s  tốc độ {sp:.3f} → đề xuất {suggest[sec['id']]:.3f}")
        for c, i, t in zip(sec["clips"], info, starts):
            out["clips"].append(dict(id=c["id"], file=f"clips/{c['id']}.wav", start=round(t, 3),
                                     trim0=round(i["trim0"], 3), dur=round(i["dur"], 3)))
            # phụ đề: chia câu theo dấu "|" tại khoảng lặng gần vị trí ước lượng theo số âm tiết nhất
            parts = c["sub"].split("|"); n = [syl(p) for p in parts]
            cuts = [0.0]
            for b in range(1, len(parts)):
                est = i["dur"] * sum(n[:b]) / sum(n)
                near = [p for p in i["pauses"] if abs(p - est) < 0.45 and p > cuts[-1] + 0.4]
                cuts.append(min(near, key=lambda p: abs(p - est)) if near else est)
            cuts.append(i["dur"])
            for b, txt in enumerate(parts):
                out["subs"].append(dict(t0=round(t + cuts[b], 3), t1=round(t + cuts[b + 1], 3), text=txt.strip()))
    # phụ đề nối liền: giữ đến khi câu sau xuất hiện (tối đa +0,5 s)
    S = out["subs"]
    for a, b in zip(S, S[1:]):
        a["t1"] = round(min(b["t0"], a["t1"] + 0.5), 3)
    S[-1]["t1"] = round(min(59.9, S[-1]["t1"] + 0.5), 3)
    (VO / "vo_timing.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    gaps = [(round(b["start"] - (a["start"] + a["dur"]), 2), a["id"], b["id"]) for a, b in zip(out["clips"], out["clips"][1:])]
    print("khoảng nghỉ lớn nhất giữa hai câu:", sorted(gaps)[-3:])
    print("lời bắt đầu", out["clips"][0]["start"], "– kết thúc", round(out["clips"][-1]["start"] + out["clips"][-1]["dur"], 2))
    if "--speeds" in sys.argv:
        SPEEDS.write_text(json.dumps(suggest, indent=1))
        print("đã ghi", SPEEDS)


if __name__ == "__main__":
    main()
