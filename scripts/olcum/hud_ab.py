"""HUD çizim maliyeti: önce (git caa5dcd^) / sonra (şimdiki). Görünmez, sessiz Edge; jetonsuz (#demo yok, mikrofon yok). ~30 sn."""
import subprocess, tempfile, pathlib, time
from playwright.sync_api import sync_playwright
R=r"C:\GitHub\Jarvis"
old=subprocess.run(["git","-C",R,"show","caa5dcd^:hud/index.html"],capture_output=True).stdout
new=pathlib.Path(R,"hud","index.html").read_bytes()
d=pathlib.Path(tempfile.mkdtemp())
probe=b"""<script>(()=>{const o=window.requestAnimationFrame.bind(window);window.__n=0;window.__ms=0;window.requestAnimationFrame=f=>o(t=>{const a=performance.now();f(t);window.__ms+=performance.now()-a;window.__n++;});})();</script>"""
with sync_playwright() as p:
    b=p.chromium.launch(channel="msedge",headless=True,args=["--mute-audio"])
    for name,src in (("önce",old),("sonra",new)):
        f=d/(name.encode("ascii","ignore").decode()+".html"); f.write_bytes(src.replace(b"<head>",b"<head>"+probe,1))
        pg=b.new_page(viewport={"width":1100,"height":800}); errs=[]; pg.on("pageerror",lambda e:errs.append(str(e)[:120]))
        pg.goto(f.as_uri()); time.sleep(1.5)
        c=pg.context.new_cdp_session(pg); c.send("Performance.enable")
        m=lambda:{x["name"]:x["value"] for x in c.send("Performance.getMetrics")["metrics"]}
        for st in ("idle","speaking"):
            pg.evaluate("s=>window.hud&&hud.setState&&hud.setState(s)",st); time.sleep(.5)
            a=m(); n0=pg.evaluate("[__n,__ms]"); time.sleep(5); z=m(); n1=pg.evaluate("[__n,__ms]")
            n=max(1,n1[0]-n0[0]); print(f"{name:6}{st:9} kare/sn {n/5:5.0f}  JS {(n1[1]-n0[1])/n:5.2f} ms/kare  ana iş parçacığı %{(z['TaskDuration']-a['TaskDuration'])/5*100:4.0f}  hata {len(errs)} {errs[:1]}",flush=True)
        pg.screenshot(path=str(d/("hud_"+("once" if name=="önce" else "sonra")+".png"))); pg.close()
    b.close()
