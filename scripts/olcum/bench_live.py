"""Live /health x20 over one kept-alive connection (first request shown separately) + server process deltas."""
from common import *
import http.client, time, subprocess, statistics
def proc():
    return subprocess.run(["powershell","-NoProfile","-Command","Get-CimInstance Win32_Process | ?{ $_.CommandLine -match 'jarvis.main' -and $_.WorkingSetSize -gt 10MB } | %{ \"WS=$([int]($_.WorkingSetSize/1MB))MB faults=$($_.PageFaults) cpu_s=$([int](($_.KernelModeTime+$_.UserModeTime)/1e7))\" }; 'load%=' + (Get-CimInstance Win32_Processor).LoadPercentage"],capture_output=True,text=True,creationflags=0x08000000).stdout.split()
print("before", proc())
c = http.client.HTTPConnection("127.0.0.1", 8765, timeout=40); xs = []
for i in range(20):
    t = time.perf_counter(); c.request("GET", "/health"); c.getresponse().read(); xs.append((time.perf_counter()-t)*1000); time.sleep(0.5)
s = sorted(xs)
print(f"first {xs[0]:.0f} ms | med {statistics.median(s):.1f} p95 {s[18]:.1f} max {s[-1]:.1f} n=20")
print("all", [round(x) for x in xs]); print("after ", proc())
