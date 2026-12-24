"""Ultron sesi: hazır mp3'ü kalın ve metalik yapar (yalnız numpy + PyAV, kredi harcamaz).

Efekt zinciri Open Ultron'daki `src/ultron/ultron_voice.py`'den uyarlandı (Apache 2.0, Copyright 2026 Nitish;
docs/UCUNCU-TARAF.md): geri beslemeli tarak + gecikmeli ikinci ses + alt bant + halka modülasyonu.
"""

from __future__ import annotations

import io

SR = 44100
SURUM = "u1"      # efekt değişince artır: önbellek kimliğine girer
KALIN = 0.89      # çalma hızı oranı: ~2 yarım ton kalın, %12 uzun
GUC = 0.9


def isle(x, sr: int = SR):
    import numpy as np

    x = np.asarray(x, np.float32)
    n = int(len(x) / KALIN)
    x = np.interp(np.arange(n) * KALIN, np.arange(len(x)), x).astype(np.float32)
    d = int(sr * 0.0085)
    comb = x.copy()
    for i in range(d, n, d):  # y[n] = x[n] - 0.5·y[n-d]; d uzunluğunda parçalar birbirinden bağımsız
        p = comb[i:i + d]
        p -= 0.5 * comb[i - d:i - d + len(p)]
    g = int(sr * 0.021)
    late = np.concatenate([np.zeros(g, np.float32), x])[:n]
    f = np.fft.rfftfreq(n, 1 / sr)
    low = np.fft.irfft(np.fft.rfft(x) / np.sqrt(1 + (f / 260) ** 4), n)
    ring = x * np.sin(2 * np.pi * 46 * np.arange(n) / sr)
    y = x + GUC * (0.32 * comb + 0.28 * late + 0.55 * low + 0.12 * ring)
    tepe = float(np.abs(y).max()) if n else 0.0
    return (y / tepe * 0.9 if tepe > 1e-4 else y).astype(np.float32)


def ultron(mp3: bytes) -> bytes:
    import av
    import numpy as np

    parca = []
    with av.open(io.BytesIO(mp3)) as c:
        rs = av.AudioResampler(format="flt", layout="mono", rate=SR)
        for k in c.decode(audio=0):
            parca += [f.to_ndarray().reshape(-1) for f in rs.resample(k)]
        parca += [f.to_ndarray().reshape(-1) for f in rs.resample(None)]
    y = isle(np.concatenate(parca))
    cikti = io.BytesIO()
    with av.open(cikti, "w", format="mp3") as c:
        s = c.add_stream("libmp3lame", rate=SR)
        s.bit_rate, s.layout, s.format = 128000, "mono", "fltp"
        boy = 1152
        for i in range(0, len(y), boy):
            k = av.AudioFrame.from_ndarray(y[None, i:i + boy].copy(), format="fltp", layout="mono")
            k.sample_rate, k.pts = SR, i
            c.mux(s.encode(k))
        c.mux(s.encode(None))
    return cikti.getvalue()
