"""Turn the TTS wavs into WhatsApp-like voice notes: noise at ~15 dB SNR, 16 kHz mono, OGG/Opus.

    powershell -File evals/tts.ps1 && python evals/make_audio.py
"""
from pathlib import Path

import av
import numpy as np

ROOT = Path(__file__).resolve().parent
SRC, OUT = ROOT / "audio_tmp", ROOT / "audio"
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(7)


def read(path):
    with av.open(str(path)) as f:
        rs = av.AudioResampler(format="flt", layout="mono", rate=16000)
        frames = [x for fr in f.decode(audio=0) for x in rs.resample(fr)]
    return np.concatenate([fr.to_ndarray().ravel() for fr in frames])


def noise(n):
    """Bar-ish background: brown-ish rumble plus a few clinks."""
    rumble = np.cumsum(rng.normal(size=n))
    rumble -= np.convolve(rumble, np.ones(400) / 400, "same")  # drop DC drift
    rumble /= np.abs(rumble).max() + 1e-9
    clinks = np.zeros(n)
    for at in rng.integers(0, n - 800, size=max(1, n // 16000)):
        clinks[at:at + 800] += np.sin(np.arange(800) * 0.9) * np.exp(-np.arange(800) / 120)
    return rumble + 0.5 * clinks


def write(path, x):
    with av.open(str(path), "w", format="ogg") as f:
        st = f.add_stream("libopus", rate=16000)
        st.layout = "mono"
        fr = av.AudioFrame.from_ndarray(x.astype(np.float32)[None, :], format="flt", layout="mono")
        fr.sample_rate = 16000
        for p in st.encode(fr):
            f.mux(p)
        for p in st.encode(None):
            f.mux(p)


for wav in sorted(SRC.glob("*.wav"), key=lambda p: int(p.stem)):
    voice = read(wav)
    bg = noise(len(voice))
    bg *= np.sqrt((voice ** 2).mean() / ((bg ** 2).mean() * 10 ** (15 / 10)))  # 15 dB SNR
    mix = voice + bg
    write(OUT / f"{wav.stem}.ogg", mix / max(1.0, np.abs(mix).max()))
print(len(list(OUT.glob("*.ogg"))), "voice notes")
