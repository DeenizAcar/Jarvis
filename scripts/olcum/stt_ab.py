"""Whisper A/B: varsayılan 6 sıcaklık / [0.0] / [0.0, 0.2]. Girdi: TTS önbelleğindeki kayıtlar, gürültülü kopyaları, saf gürültü. ~1 dk."""
import os, sys, time, pathlib, statistics as st
os.environ["JARVIS_NO_SCHEDULER"]="1"; import tempfile; os.environ["JARVIS_DATA_DIR"]=tempfile.mkdtemp()
import numpy as np
from faster_whisper.audio import decode_audio
from jarvis.voice import stt, tts
t0=time.time(); m=stt._ensure(); print("yükleme %.1f sn"%(time.time()-t0), stt._device, flush=True)
cache=pathlib.Path(os.environ["LOCALAPPDATA"])/"Jarvis"/"tts_cache"
files=[p for p in sorted(cache.glob("*.mp3"), key=lambda p:-p.stat().st_mtime) if 15000<p.stat().st_size<140000][:8]
rng=np.random.default_rng(1); clips=[]
for p in files:
    x=decode_audio(str(p),sampling_rate=16000); r=np.sqrt((x**2).mean())
    clips.append(("temiz",x))
    for db in (5,-3): clips.append((f"snr{db}", (x+rng.standard_normal(len(x)).astype("float32")*r/10**(db/20))))
for s in (1.5,3,6): clips.append(("gürültü", (rng.standard_normal(int(16000*s))*0.05).astype("float32")))
clips=[(k,(x*(0.9/np.abs(x).max())).astype("float32")) for k,x in clips]
def run(x,temps):
    kw={} if temps is None else {"temperature":temps}
    t=time.perf_counter(); segs=list(m.transcribe(x,language="tr",beam_size=5,vad_filter=False,condition_on_previous_text=False,hotwords=stt.HOTWORDS,**kw)[0])
    return " ".join(s.text.strip() for s in segs), (sum(s.avg_logprob for s in segs)/len(segs) if segs else 0), (time.perf_counter()-t)*1000
run(clips[0][1],[0.0])
res={}
for name,temps in (("varsayılan",None),("[0]",[0.0]),("[0,0.2]",[0.0,0.2])):
    res[name]=[run(x,temps) for _,x in clips]
    print(name, flush=True)
    for kind in ("temiz","snr5","snr-3","gürültü"):
        ms=sorted(r[2] for r,(k,_) in zip(res[name],clips) if k==kind); un=sum(1 for r,(k,_) in zip(res[name],clips) if k==kind and (r[1]<-1.0 and r[0]))
        print(f"   {kind:8} medyan {st.median(ms):7.0f} ms  en çok {ms[-1]:7.0f} ms  emin değil {un}/{len(ms)}", flush=True)
same=lambda a,b: sum(1 for x,y in zip(res[a],res[b]) if x[0]==y[0])
print("aynı metin: [0] %d/%d  [0,0.2] %d/%d"%(same("varsayılan","[0]"),len(clips),same("varsayılan","[0,0.2]"),len(clips)))
diff=[(k,a,b) for (k,_),a,b in zip(clips,res["varsayılan"],res["[0]"]) if a[0]!=b[0]]
for k,a,b in diff: print(k, "güven %.2f → %.2f, uzunluk %d → %d"%(a[1],b[1],len(a[0]),len(b[0])))
