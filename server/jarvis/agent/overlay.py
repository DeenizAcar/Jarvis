"""PC'de ajanın küçük durum şeridi + onay kutusu.

AYRI SÜREÇTE çalışır (`python -m jarvis.agent.overlay`): tkinter servis içinde ayrı iş parçacığında çalışınca
çöp toplayıcı Tcl'i yanlış iş parçacığından silip süreci düşürebiliyor (Tcl_AsyncDelete). Haberleşme: stdin'e
satır satır JSON komut, stdout'tan {"answer": true|false}.

Pencere odağı ÇALMAZ (WS_EX_NOACTIVATE, SWP_NOACTIVATE): ajanın çalıştığı uygulama önde kalır.
Ekran görüntüsüne de girmez (WDA_EXCLUDEFROMCAPTURE): Gemini kendi şeridini görüp ona tıklamaya kalkmaz.
"""

from __future__ import annotations

import json
import logging
import subprocess
import sys
import threading
from typing import Callable

log = logging.getLogger("jarvis.agent")

GWL_EXSTYLE = -20
WS_EX_TOPMOST, WS_EX_TOOLWINDOW, WS_EX_NOACTIVATE = 0x8, 0x80, 0x08000000
WDA_EXCLUDEFROMCAPTURE = 0x11
SWP_NOACTIVATE, SWP_SHOWWINDOW = 0x10, 0x40

BG, FG, ACCENT, DIM = "#0b1622", "#d8ecff", "#3fa9f5", "#7f93a8"


def _tema() -> str:
    """Şerit, HUD'la aynı renkte olsun: "111,208,255|Jarvis"."""
    try:
        from jarvis.modules import ultron

        d = ultron.durum()
        return f"{d['renkler'][0]}|{'Ultron' if d['mod'] == 'ultron' else 'Jarvis'}"
    except Exception:  # noqa: BLE001 - renk yüzünden şerit açılmamazlık etmesin
        return "111,208,255|Jarvis"


class Overlay:
    """Servis tarafı: şerit sürecini yönetir. Şerit açılamazsa sessizce devam eder (onay telefondan/sesle)."""

    def __init__(self) -> None:
        self.cb: Callable[[bool], None] | None = None
        self.ask_id = 0
        self.proc: subprocess.Popen | None = None
        try:
            exe = sys.executable.replace("python.exe", "pythonw.exe") if sys.executable.endswith("python.exe") \
                else sys.executable
            from jarvis.config import SERVER_DIR

            import ctypes

            fg = ctypes.windll.user32.GetForegroundWindow() or 0  # şerit açılınca odak buna geri verilir
            self.proc = subprocess.Popen([exe, "-m", "jarvis.agent.overlay", str(fg), _tema()], cwd=str(SERVER_DIR),
                                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                         encoding="utf-8", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            threading.Thread(target=self._read, daemon=True).start()
        except OSError as e:
            log.warning("Ajan şeridi başlatılamadı: %s", e)

    def _send(self, **cmd) -> None:
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.stdin.write(json.dumps(cmd, ensure_ascii=False) + "\n")  # type: ignore[union-attr]
                self.proc.stdin.flush()  # type: ignore[union-attr]
            except OSError:
                pass

    def _read(self) -> None:
        for line in self.proc.stdout:  # type: ignore[union-attr]
            try:
                d = json.loads(line)
                ans, ask_id = d.get("answer"), d.get("id")
            except (ValueError, AttributeError):
                continue
            if ask_id != self.ask_id:
                continue  # önceki soruya geç basılmış düğme: yeni soruyu cevaplamasın
            cb, self.cb = self.cb, None
            if cb is not None and ans is not None:
                cb(bool(ans))

    def status(self, text: str) -> None:
        self._send(kind="status", text=text)

    def ask(self, text: str, on_answer: Callable[[bool], None]) -> None:
        self.ask_id += 1
        self.cb = on_answer
        self._send(kind="ask", text=text, id=self.ask_id)

    def end_ask(self) -> None:
        self.cb = None
        self._send(kind="end_ask")

    def note(self, text: str, seconds: float = 8) -> None:
        """Son mesajı gösterir; şerit birkaç saniye sonra kendiliğinden kapanır."""
        self._send(kind="note", text=text, seconds=seconds)

    def highlight(self, rect: tuple[int, int, int, int], text: str, seconds: float = 8) -> None:
        """Ekrana tıklanmayan bir çerçeve + yazı çizer (öğret modu, Skydive raporu B3). rect: sol, üst, sağ, alt."""
        self._send(kind="highlight", rect=list(rect), text=text, seconds=seconds)

    def hide(self) -> None:
        """Soru cevaplandı, adımlar kürenin yanında: şerit çekilir ama süreç bir sonraki soruya hazır bekler."""
        self._send(kind="hide")

    def close(self) -> None:
        self._send(kind="close")


def _ui() -> None:
    """Şerit süreci."""
    import ctypes
    import queue
    import tkinter as tk

    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except (AttributeError, OSError):
        pass
    q: queue.Queue = queue.Queue()

    def stdin_reader() -> None:
        for line in sys.stdin:
            try:
                q.put(json.loads(line))
            except ValueError:
                pass
        q.put({"kind": "close"})  # servis gitti

    threading.Thread(target=stdin_reader, daemon=True).start()

    def reply(v: bool) -> None:
        sys.stdout.write(json.dumps({"answer": v, "id": asking.get("id")}) + "\n")
        sys.stdout.flush()

    renk, _, ad = (sys.argv[2] if len(sys.argv) > 2 else "111,208,255|Jarvis").partition("|")
    ACCENT = "#%02x%02x%02x" % tuple(int(v) for v in renk.split(","))
    BG = "#1a0a0c" if ad == "Ultron" else "#0a1220"
    prev = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 0
    root = tk.Tk()
    root.withdraw()
    root.update_idletasks()
    # Yeni süreç ön plan hakkını alıyor: ajanın çalıştığı pencereye hemen geri ver
    if prev and ctypes.windll.user32.GetForegroundWindow() != prev:
        ctypes.windll.user32.SetForegroundWindow(prev)
    root.overrideredirect(True)
    root.configure(bg=BG, highlightthickness=1, highlightbackground=ACCENT)
    tk.Label(root, text=f"{ad} çalışıyor", bg=BG, fg=ACCENT, font=("Segoe UI Variable Text", 10, "bold"),
             anchor="w").pack(fill="x", padx=18, pady=(12, 0))
    msg = tk.Label(root, text="", bg=BG, fg=FG, font=("Segoe UI Variable Text", 11), justify="left", anchor="w", wraplength=440)
    msg.pack(fill="x", padx=18, pady=(3, 5))
    hint = tk.Label(root, text="Ekran görüntüsü Gemini'ye (Google) gider",
                    bg=BG, fg=DIM, font=("Segoe UI", 8), anchor="w")
    hint.pack(fill="x", padx=18, pady=(0, 12))
    buttons = tk.Frame(root, bg=BG)
    asking = {"on": False}

    def answer(v: bool) -> None:
        if asking["on"]:
            asking["on"] = False
            buttons.pack_forget()
            msg.configure(text="Tamam, yapıyorum." if v else "Tamam, yapmıyorum.", fg=FG)
            reply(v)
            place()

    tk.Button(buttons, text="Evet, yap", command=lambda: answer(True), bg=ACCENT, fg="#00111f", relief="flat",
              font=("Segoe UI", 10, "bold"), padx=14, takefocus=0).pack(side="left", padx=(0, 8))
    tk.Button(buttons, text="Hayır", command=lambda: answer(False), bg="#24384d", fg=FG, relief="flat",
              font=("Segoe UI", 10), padx=14, takefocus=0).pack(side="left")

    root.update_idletasks()
    u32 = ctypes.windll.user32
    hwnd = u32.GetParent(root.winfo_id()) or root.winfo_id()
    u32.SetWindowLongW(hwnd, GWL_EXSTYLE,
                       u32.GetWindowLongW(hwnd, GWL_EXSTYLE) | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE)
    try:
        u32.SetWindowDisplayAffinity(hwnd, WDA_EXCLUDEFROMCAPTURE)
    except (AttributeError, OSError):
        pass

    try:  # Windows 11: yuvarlak köşe (DWMWA_WINDOW_CORNER_PREFERENCE = yuvarlak)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(ctypes.c_int(2)), 4)
    except (AttributeError, OSError):
        pass
    shown = {"on": False}

    def place() -> None:
        root.update_idletasks()
        w, h = 470, max(60, root.winfo_reqheight())
        sw = u32.GetSystemMetrics(0)  # birincil monitör genişliği (gerçek piksel)
        root.geometry(f"{w}x{h}+{sw - w - 24}+24")
        root.update_idletasks()
        if not shown["on"]:
            u32.ShowWindow(hwnd, 4)  # SW_SHOWNOACTIVATE (Tk'nin deiconify'ı odağı çalıyor)
            shown["on"] = True
        u32.SetWindowPos(hwnd, -1, sw - w - 24, 24, w, h, SWP_NOACTIVATE | SWP_SHOWWINDOW)  # HWND_TOPMOST

    def draw_highlight(rect, text: str, seconds: float) -> None:
        """Şeffaf, tıklanmayan, ekran görüntüsüne girmeyen pencerede hedefin etrafına çerçeve + kısa yazı."""
        x0, y0, x1, y1 = (int(v) for v in rect)
        pad, lab = 10, 30
        x, y = x0 - pad, y0 - pad - lab
        w, h = (x1 - x0) + 2 * pad, (y1 - y0) + 2 * pad + lab
        key = "#010203"
        top = tk.Toplevel(root)
        top.overrideredirect(True)
        top.configure(bg=key)
        top.attributes("-transparentcolor", key)
        cv = tk.Canvas(top, width=w, height=h, bg=key, highlightthickness=0)
        cv.pack()
        cv.create_rectangle(3, lab + 3, w - 3, h - 3, outline=ACCENT, width=4)
        cv.create_text(6, lab // 2, text=text[:60], anchor="w", fill=ACCENT, font=("Segoe UI", 12, "bold"))
        top.update_idletasks()
        th = u32.GetParent(top.winfo_id()) or top.winfo_id()
        u32.SetWindowLongW(th, GWL_EXSTYLE, u32.GetWindowLongW(th, GWL_EXSTYLE) | WS_EX_TOPMOST | WS_EX_TOOLWINDOW
                           | WS_EX_NOACTIVATE | 0x20 | 0x80000)  # WS_EX_TRANSPARENT | WS_EX_LAYERED: tıklama geçer
        try:
            u32.SetWindowDisplayAffinity(th, WDA_EXCLUDEFROMCAPTURE)
        except (AttributeError, OSError):
            pass
        u32.ShowWindow(th, 4)
        u32.SetWindowPos(th, -1, x, y, w, h, SWP_NOACTIVATE | SWP_SHOWWINDOW)
        root.after(int(seconds * 1000), top.destroy)

    def pump() -> None:
        try:
            while True:
                c = q.get_nowait()
                kind = c.get("kind")
                if kind == "status":
                    if not asking["on"]:
                        msg.configure(text=c.get("text", ""), fg=FG)
                        place()
                elif kind == "ask":
                    asking["on"], asking["id"] = True, c.get("id")
                    msg.configure(text="Onay gerekiyor: " + c.get("text", ""), fg="#ffd479")
                    buttons.pack(fill="x", padx=12, pady=(0, 10))
                    place()
                elif kind == "end_ask":
                    asking["on"] = False
                    buttons.pack_forget()
                    place()
                elif kind == "hide":
                    u32.ShowWindow(hwnd, 0)
                    shown["on"] = False
                elif kind == "highlight":
                    draw_highlight(c.get("rect") or [0, 0, 0, 0], c.get("text", ""), float(c.get("seconds", 8)))
                elif kind == "note":
                    asking["on"] = False
                    buttons.pack_forget()
                    hint.configure(text="")
                    msg.configure(text=c.get("text", ""), fg=FG)
                    place()
                    root.after(int(float(c.get("seconds", 8)) * 1000), root.destroy)
                    return
                elif kind == "close":
                    root.destroy()
                    return
        except queue.Empty:
            pass
        root.after(100, pump)

    root.after(50, pump)
    root.mainloop()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdin.reconfigure(encoding="utf-8")
    _ui()
