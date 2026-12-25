"""Hoparlörde çalan sesi kısaca dinleyip SAYILARA çevirir (tempo, bas, sertlik). Ses saklanmaz, gönderilmez; WASAPI loopback, ek paket yok."""

from __future__ import annotations

import ctypes
import logging
import time
from ctypes import wintypes

from jarvis.testguard import real_effect

log = logging.getLogger("jarvis.dongu")


class _Bicim(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("tag", wintypes.WORD), ("kanal", wintypes.WORD), ("hiz", wintypes.DWORD), ("bps", wintypes.DWORD),
                ("blok", wintypes.WORD), ("bit", wintypes.WORD), ("ek", wintypes.WORD)]


@real_effect(None)
def yakala(sn: float = 6.0):
    """(tek kanal float32 dizi, örnekleme hızı) ya da None."""
    import uuid

    import numpy as np

    from jarvis.modules import pc

    P, U = ctypes.c_void_p, ctypes.c_uint
    guid = lambda s: (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(s).bytes_le)  # noqa: E731
    ole = ctypes.OleDLL("ole32")
    cli = cap = None
    try:
        dev, call = pc._aygit()
        cli, wf, cap = P(), P(), P()
        call(dev, 3, guid("1CB9AD4C-DBFA-4c32-B178-C2F568A703B2"), 23, None, ctypes.byref(cli), types=(P, U, P, P))
        call(cli, 8, ctypes.byref(wf), types=(P,))  # GetMixFormat
        b = _Bicim.from_address(wf.value)
        hiz, kanal, bit = b.hiz, b.kanal, b.bit
        if bit != 32:
            ole.CoTaskMemFree(wf)
            return None
        # Initialize(shared, LOOPBACK, 1 sn arabellek)
        call(cli, 3, 0, 0x00020000, 10_000_000, 0, wf, None, types=(ctypes.c_int, wintypes.DWORD, ctypes.c_longlong, ctypes.c_longlong, P, P))
        ole.CoTaskMemFree(wf)
        call(cli, 14, guid("C8ADBD64-E71E-48a0-A4DE-185C395CD317"), ctypes.byref(cap), types=(P, P))  # GetService
        call(cli, 10)  # Start
        out, son = [], time.monotonic() + sn
        while time.monotonic() < son:
            time.sleep(0.05)
            n = ctypes.c_uint32()
            call(cap, 5, ctypes.byref(n), types=(P,))
            while n.value:
                veri, kare, bay = P(), ctypes.c_uint32(), wintypes.DWORD()
                call(cap, 3, ctypes.byref(veri), ctypes.byref(kare), ctypes.byref(bay), None, None, types=(P, P, P, P, P))
                if bay.value & 2 or not veri.value:
                    out.append(np.zeros(kare.value, np.float32))
                else:
                    x = np.ctypeslib.as_array(ctypes.cast(veri, ctypes.POINTER(ctypes.c_float)), (kare.value * kanal,))
                    out.append(x.reshape(-1, kanal).mean(axis=1).astype(np.float32))
                call(cap, 4, kare.value, types=(ctypes.c_uint32,))
                call(cap, 5, ctypes.byref(n), types=(P,))
        call(cli, 11)  # Stop
        return (np.concatenate(out), hiz) if out else None
    except (OSError, ValueError) as e:
        log.warning("Çalan ses dinlenemedi: %s", e)
        return None
    finally:
        for o in (cap, cli):
            if o is not None and o.value:
                try:
                    call(o, 2)  # Release
                except OSError:
                    pass


def olc(x, hiz: int) -> dict | None:
    """{"bpm", "bas" (0-100), "sertlik" (0-100: ne kadar sıkışık/yüksek), "vurus" (0-100: ritim ne kadar belirgin)}; sessizse None."""
    import numpy as np

    x = np.asarray(x, np.float32)
    if len(x) < hiz * 3 or float(np.sqrt((x ** 2).mean())) < 0.002:
        return None
    n, hop = 2048, 512
    kare = np.lib.stride_tricks.sliding_window_view(x, n)[::hop] * np.hanning(n)
    s = np.abs(np.fft.rfft(kare, axis=1))
    f = np.fft.rfftfreq(n, 1 / hiz)
    guc = (s ** 2).sum(axis=0)
    bas = guc[(f > 25) & (f < 150)].sum() / max(guc[f > 25].sum(), 1e-9)
    ak = np.maximum(np.diff(np.log1p(50 * s), axis=0), 0).sum(axis=1)
    ak = ak - np.convolve(ak, np.ones(16) / 16, "same")
    oto = np.correlate(ak, ak, "full")[len(ak) - 1:]
    fps = hiz / hop
    bpm = np.arange(65, 186)
    puan = np.array([np.interp(60 * fps / b, np.arange(len(oto)), oto) * np.exp(-0.5 * (np.log2(b / 115) / 0.8) ** 2) for b in bpm])
    i = int(puan.argmax())
    tepe = float(np.percentile(np.abs(x), 99.5)) or 1.0
    return {"bpm": int(bpm[i]), "bas": round(100 * float(bas)), "sertlik": round(100 * min(1.0, float(np.sqrt((x ** 2).mean())) / tepe * 1.8)),
            "vurus": round(100 * max(0.0, min(1.0, float(puan[i] / max(oto[0], 1e-9)) * 1.6)))}
