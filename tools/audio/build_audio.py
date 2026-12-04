"""Renders the Requiem hatch soundtrack with earshot and mixes it onto the hatch timeline.

Usage: <earshot venv>/bin/python tools/audio/build_audio.py [--earshot PATH]
Writes assets/audio/HatchRequiem.ogg (upload this to Roblox) plus a .wav master.
Cue times come from src/shared/HatchTimeline.json, the same file the cinematic reads,
so audio hits stay locked to the visuals.
"""
import json, os, subprocess, sys

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
EARSHOT = sys.argv[sys.argv.index("--earshot") + 1] if "--earshot" in sys.argv else "earshot"
SR = 48000
STEMS = os.path.join(ROOT, "assets", "audio", "stems")
os.makedirs(STEMS, exist_ok=True)

timeline = json.load(open(os.path.join(ROOT, "src", "shared", "HatchTimeline.json")))
mix_spec = json.load(open(os.path.join(os.path.dirname(__file__), "hatch_mix.json")))
# One cue per typed lore character, matching the client's typewriter effect.
timeline["LoreChars"] = [line["At"] + i * timeline["TypeInterval"]
                         for line in timeline["Lore"] for i, ch in enumerate(line["Text"]) if ch != " "]


def render(stem):
    path = os.path.join(STEMS, stem["name"] + ".wav")
    cmd = [EARSHOT, "make", "--sound", stem["sound"], "--seed", str(stem.get("seed", 1)),
           "--no-loop", "-o", path, *stem.get("args", [])]
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    audio, sr = sf.read(path, always_2d=True)
    audio = audio.mean(axis=1) if audio.shape[1] > 1 else audio[:, 0]
    if sr != SR:
        audio = resample_poly(audio, SR, sr)
    rate = stem.get("rate", 1.0)
    if rate != 1.0:  # play slower: deeper and bigger
        audio = resample_poly(audio, int(round(1000 / rate)), 1000)
    drive = stem.get("drive", 0.0)
    if drive:  # saturation: grit for creature voices
        peak = max(1e-9, np.max(np.abs(audio)))
        audio = np.tanh(audio / peak * (1 + drive)) * peak / np.tanh(1 + drive)
    return audio


def envelope_peak(audio):
    win = int(0.01 * SR)
    env = np.convolve(np.abs(audio), np.ones(win) / win, mode="same")
    return int(np.argmax(env))


total = np.zeros(int(timeline["Duration"] * SR) + SR)
for stem in mix_spec["stems"]:
    audio = render(stem) * 10 ** (stem.get("gain", 0) / 20)
    cues = timeline[stem["at"]]
    for cue in cues if isinstance(cues, list) else [cues]:
        t = int((cue + stem.get("offset", 0.0)) * SR)
        align = stem.get("align", "start")
        if align == "peak":
            t -= envelope_peak(audio)
        elif align == "end":
            t -= len(audio)
        src = audio[max(0, -t):]
        t = max(0, t)
        n = min(len(src), len(total) - t)
        total[t:t + n] += src[:n]
    print(f"{stem['name']:<18} {stem['sound']:<16} {len(audio) / SR:5.2f}s")

total = total[: int(timeline["Duration"] * SR)]
fade = int(1.5 * SR)
total[-fade:] *= np.linspace(1, 0, fade) ** 2
# Soft-clip the stacked burst instead of letting it hard-clip, then normalise to -1 dBFS.
total = np.tanh(total * 1.4) / np.tanh(1.4)
total *= 10 ** (-1 / 20) / max(1e-9, np.max(np.abs(total)))

out_dir = os.path.join(ROOT, "assets", "audio")
wav = os.path.join(out_dir, "HatchRequiem.wav")
sf.write(wav, total.astype(np.float32), SR)
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-c:a", "libvorbis", "-q:a", "6",
                os.path.join(out_dir, "HatchRequiem.ogg")], check=True)
for cue in ("Land", "Eclipse", "Eyes", "Silhouette", "Burst", "Roar", "Jackpot"):
    s = int(timeline[cue] * SR)
    print(f"cue {cue:<8} t={timeline[cue]:.2f}s  level={20 * np.log10(np.max(np.abs(total[s:s + SR // 10])) + 1e-9):6.1f} dBFS")
print("WROTE", os.path.join(out_dir, "HatchRequiem.ogg"))
