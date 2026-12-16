"""PC'de ajanın küçük durum şeridi + onay kutusu (tkinter, kendi iş parçacığında).

Pencere odağı ÇALMAZ (WS_EX_NOACTIVATE, SW_SHOWNOACTIVATE): ajanın çalıştığı uygulama önde kalır.
Ekran görüntüsüne de girmez (WDA_EXCLUDEFROMCAPTURE): Gemini kendi şeridini görüp ona tıklamaya kalkmaz.
"""

from __future__ import annotations

import ctypes
import logging
import queue
import threading
from typing import Callable

log = logging.getLogger("jarvis.agent")

GWL_EXSTYLE = -20
WS_EX_TOPMOST, WS_EX_TOOLWINDOW, WS_EX_NOACTIVATE = 0x8, 0x80, 0x08000000
SW_SHOWNOACTIVATE = 4
WDA_EXCLUDEFROMCAPTURE = 0x11

BG, FG, ACCENT, DIM = "#0b1622", "#d8ecff", "#3fa9f5", "#7f93a8"


class Overlay:
    def __init__(self) -> None:
        self.q: queue.Queue = queue.Queue()
        self.thread = threading.Thread(target=self._run, name="agent-overlay", daemon=True)
        self.ready = threading.Event()
        self.ok = False
        self.thread.start()
        self.ready.wait(5)

    # --- dış arayüz (her iş parçacığından) ---
    def status(self, text: str) -> None:
        self.q.put(("status", text))

    def ask(self, text: str, on_answer: Callable[[bool], None]) -> None:
        self.q.put(("ask", (text, on_answer)))

    def end_ask(self) -> None:
        self.q.put(("end_ask", None))

    def note(self, text: str, seconds: float = 8) -> None:
        """Son mesajı gösterip pencereyi kapatır."""
        self.q.put(("note", (text, seconds)))

    def close(self) -> None:
        self.q.put(("close", None))

    # --- tkinter iş parçacığı ---
    def _run(self) -> None:
        try:
            import tkinter as tk
        except ImportError:
            self.ready.set()
            return
        try:
            root = tk.Tk()
        except Exception as e:  # noqa: BLE001 (masaüstü yok: kilitli oturum, servis hesabı)
            log.warning("Ajan şeridi açılamadı: %s", e)
            self.ready.set()
            return
        root.withdraw()
        root.overrideredirect(True)
        root.configure(bg=BG, highlightthickness=1, highlightbackground=ACCENT)
        root.attributes("-topmost", True)
        title = tk.Label(root, text="JARVIS  ·  bilgisayar ajanı", bg=BG, fg=ACCENT, font=("Segoe UI", 9, "bold"),
                         anchor="w")
        title.pack(fill="x", padx=12, pady=(8, 0))
        msg = tk.Label(root, text="", bg=BG, fg=FG, font=("Segoe UI", 10), justify="left", anchor="w",
                       wraplength=420)
        msg.pack(fill="x", padx=12, pady=(2, 4))
        hint = tk.Label(root, text="Durdurmak: Esc'e iki kez bas ya da \"dur\" de  ·  ekran Gemini'ye (Google) gider",
                        bg=BG, fg=DIM, font=("Segoe UI", 8), anchor="w")
        hint.pack(fill="x", padx=12, pady=(0, 8))
        buttons = tk.Frame(root, bg=BG)
        state: dict = {"cb": None}

        def answer(v: bool) -> None:
            cb, state["cb"] = state["cb"], None
            buttons.pack_forget()
            if cb:
                threading.Thread(target=cb, args=(v,), daemon=True).start()

        tk.Button(buttons, text="Evet, yap", command=lambda: answer(True), bg=ACCENT, fg="#00111f", relief="flat",
                  font=("Segoe UI", 10, "bold"), padx=14, takefocus=0).pack(side="left", padx=(0, 8))
        tk.Button(buttons, text="Hayır", command=lambda: answer(False), bg="#24384d", fg=FG, relief="flat",
                  font=("Segoe UI", 10), padx=14, takefocus=0).pack(side="left")

        root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id()) or root.winfo_id()
        u32 = ctypes.windll.user32
        u32.SetWindowLongW(hwnd, GWL_EXSTYLE,
                           u32.GetWindowLongW(hwnd, GWL_EXSTYLE) | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE)
        try:
            u32.SetWindowDisplayAffinity(hwnd, WDA_EXCLUDEFROMCAPTURE)
        except (AttributeError, OSError):
            pass

        def place() -> None:
            root.update_idletasks()
            w, h = 460, root.winfo_reqheight()
            sw = root.winfo_screenwidth()
            root.geometry(f"{w}x{h}+{sw - w - 24}+24")
            u32.ShowWindow(hwnd, SW_SHOWNOACTIVATE)

        def pump() -> None:
            try:
                while True:
                    kind, arg = self.q.get_nowait()
                    if kind == "status":
                        msg.configure(text=arg, fg=FG)
                        place()
                    elif kind == "ask":
                        text, cb = arg
                        state["cb"] = cb
                        msg.configure(text="Onay gerekiyor: " + text, fg="#ffd479")
                        buttons.pack(fill="x", padx=12, pady=(0, 10))
                        place()
                    elif kind == "end_ask":
                        state["cb"] = None
                        buttons.pack_forget()
                        place()
                    elif kind == "note":
                        text, sec = arg
                        buttons.pack_forget()
                        hint.configure(text="")
                        msg.configure(text=text, fg=FG)
                        place()
                        root.after(int(sec * 1000), root.destroy)
                        return
                    elif kind == "close":
                        root.destroy()
                        return
            except queue.Empty:
                pass
            root.after(100, pump)

        self.ok = True
        self.ready.set()
        root.after(50, pump)
        root.mainloop()
