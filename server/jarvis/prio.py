"""Süreç önceliği: Görev Zamanlayıcı görevleri varsayılan olarak DÜŞÜK öncelikle başlatır (Priority=7).

23 Ara ölçümü: servis işlemci "normalin altında", disk "düşük", bellek önceliği 2 ile çalışıyordu. PC yoğunken (oyun, derleme,
oturum açılışı) basit bir istek 2-12 sn takılıyor, Whisper 3 sn yerine 60-280 sn'de yükleniyor, bellek diske atılıyordu.
Normale almak yönetici izni istemez; alt süreçler (sunucu, claude) bunu miras alır.
"""

from __future__ import annotations

import logging
import sys

log = logging.getLogger("jarvis.prio")


def normal_priority() -> bool:
    """Bu süreci normal işlemci/disk/bellek önceliğine alır. Olmazsa False (servis yine çalışır)."""
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes as w

    try:
        k32, nt = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.WinDLL("ntdll")
        k32.GetCurrentProcess.restype = w.HANDLE
        k32.SetPriorityClass.argtypes = [w.HANDLE, w.DWORD]
        nt.NtSetInformationProcess.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.ULONG]
        me = k32.GetCurrentProcess()
        ok = bool(k32.SetPriorityClass(me, 0x20))  # NORMAL_PRIORITY_CLASS
        for info, value in ((33, 2), (39, 5)):     # ProcessIoPriority = normal, ProcessPagePriority = normal
            v = w.ULONG(value)
            ok = nt.NtSetInformationProcess(me, info, ctypes.byref(v), 4) == 0 and ok
        return ok
    except (OSError, AttributeError) as e:
        log.warning("Süreç önceliği ayarlanamadı: %s", e)
        return False
