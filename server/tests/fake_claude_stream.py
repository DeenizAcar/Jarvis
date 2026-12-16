"""test_brain_live için sahte `claude -p --input-format stream-json`: her satır bir soru, cevap "result" olayı.

Sorudaki anahtar sözcükler: "öl" → süreç çıkar, "uyu" → cevap vermez (zaman aşımı), "limit" → kota hatası.
"""
import json
import os
import sys
import uuid

args = sys.argv[1:]
sid = args[args.index("--resume") + 1] if "--resume" in args else str(uuid.uuid4())
print(json.dumps({"type": "system", "subtype": "init", "session_id": sid}), flush=True)
for line in sys.stdin.buffer:  # UTF-8 (Windows varsayılanı cp1254 "ö"yü bozar)
    q = json.loads(line.decode("utf-8"))["message"]["content"]
    if "öl" in q:
        sys.exit(3)
    if "uyu" in q:
        continue
    if "limit" in q:
        print(json.dumps({"type": "result", "is_error": True, "api_error_status": 429,
                          "result": "You've hit your usage limit", "session_id": sid}), flush=True)
        continue
    print(json.dumps({"type": "assistant", "session_id": sid}), flush=True)
    print(json.dumps({"type": "result", "is_error": False, "session_id": sid, "result": "",
                      "structured_output": {"speak": f"{q} | pid {os.getpid()}", "display": q}}), flush=True)
