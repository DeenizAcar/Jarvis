"""PC'de sessiz Windows bildirimi: telefona ulaşılamadığında Deniz yine de haberdar olsun (22 Ara).

Ek paket yok: Windows PowerShell 5.1 WinRT bildirim API'si. Metin ortam değişkeniyle geçer (betiğe karışmaz).
Oturum kilitliyken gösterilmez; bildirim telefonun giden kutusunda zaten bekliyor.
"""

from __future__ import annotations

import logging
import os
import subprocess
from xml.sax.saxutils import escape

from jarvis.testguard import real_effect

log = logging.getLogger("jarvis.toast")
# Kayıtlı bir uygulama kimliği şart; Windows PowerShell'inki her kurulumda var.
_APP_ID = r"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe"
_SCRIPT = """
$ErrorActionPreference = 'Stop'
[void][Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
[void][Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime]
$x = New-Object Windows.Data.Xml.Dom.XmlDocument
$x.LoadXml($env:JARVIS_TOAST_XML)
$t = New-Object Windows.UI.Notifications.ToastNotification $x
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($env:JARVIS_TOAST_APP).Show($t)
"""


def _clean(text: str, limit: int) -> str:
    """XML'e konabilecek metin: denetim karakterleri atılır, uzunsa kısaltılır."""
    text = "".join(c for c in text if c == "\n" or ord(c) >= 32)
    return escape(text if len(text) <= limit else text[: limit - 1] + "…")


def xml(title: str, body: str) -> str:
    return ('<toast><visual><binding template="ToastGeneric">'
            f"<text>{_clean(title, 100)}</text><text>{_clean(body, 300)}</text>"
            '</binding></visual><audio silent="true"/></toast>')


@real_effect(False)
def show(title: str, body: str) -> bool:
    from jarvis.modules import pc_voice

    if not pc_voice.session_unlocked():
        return False
    env = {**os.environ, "JARVIS_TOAST_XML": xml(title, body), "JARVIS_TOAST_APP": _APP_ID}
    try:
        r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", _SCRIPT], env=env,
                           capture_output=True, text=True, timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
    except (OSError, subprocess.TimeoutExpired) as e:
        log.warning("Windows bildirimi gösterilemedi: %s", e)
        return False
    if r.returncode:
        log.warning("Windows bildirimi gösterilemedi: %s", (r.stderr or "").strip()[:200])
    return r.returncode == 0
