"""Test the actual macOS launcher with a disposable, offline project library."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import httpx

root = Path(__file__).resolve().parents[2]
app = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else root / ".run/macos/image/Kewat AI Video Analyzer Pro.app"
exe = app / "Contents/MacOS/Kewat"
with tempfile.TemporaryDirectory(dir=root / ".run/macos", prefix="test-") as tmp:
    support = Path(tmp)
    proc = subprocess.Popen([exe], env=dict(os.environ, KEWAT_SUPPORT_DIR=tmp, KEWAT_OPEN="0"))
    try:
        endpoint = support/"dashboard.url"
        for attempt in range(220):
            if endpoint.is_file():
                break
            assert proc.poll() is None, "Launcher exited at startup"
            time.sleep(.4)
        url = endpoint.read_text().strip()
        print("Launched", url, flush=True)
        with httpx.Client(base_url=url, headers={"X-Kewat":"local"},trust_env=False,timeout=15) as c:
            assert "Kewat AI" in c.get('/').raise_for_status().text
            c.get('/api/v1/session').raise_for_status()
            def state():
                return c.get('/api/v1/state').raise_for_status().json()
            s=state()
            assert not s['online'] and not s['projects']
            assert Path(s['system']['root']) == support / "data"
            print({k:v for k,v in s["system"]["tools"].items() if v},flush=True)
            for k in ('base','tiny','vision','projector','eng','hin','mar'):
                assert s["models"][k]["bundled"] and not s["models"][k]["managed"],k
            def job(path, params):
                jid=c.post("/api/v1"+path,json=params).raise_for_status().json()
                last = None
                for _ in range(420):
                    row=next(j for j in state()['jobs'] if j['id']==jid)
                    if last!=(row['status'],row['stage']):
                        last=row['status'],row['stage']
                        print(*last,flush=True)
                    if row["status"] not in ("queued","running","cancelling") and row["ended"]:
                        assert row["status"]=="complete",row["error"]
                        return row['result']
                    time.sleep(.5)
                raise RuntimeError("Queue timeout")
            if os.getenv("CHECK_MEDIA","1") == "1":
                sample=(root/".run/controlled.mp4").read_bytes()
                pid=c.post("/api/v1/projects",files={"file":("test.mp4",sample)}).raise_for_status().json()["id"]
                path="/projects/"+pid
                assert c.get('/api/v1'+path+'/media').raise_for_status().content == sample
                job(path+"/analysis",{"mode":"Custom","modules":["scenes","ocr","transcription","script","audio","frames","assets"],"model":"base"})
                info=c.get("/api/v1"+path).raise_for_status().json()
                assert len(info["scenes"])==2
                assert "NEXT STEP" in str(info["scenes"])
                assert "americans" in info["voice"]["text"].lower()
                for name in ("Complete_Video_Analysis.md","Visual_Script.pdf"):
                    job(path+"/export?name="+name,{})
                    exported=c.get("/api/v1"+path+"/files/exports/"+name).raise_for_status()
                    assert b"NEXT STEP" in exported.content if name.endswith(".md") else exported.content.startswith(b"%PDF")
                    print("Verified",name,len(exported.content),flush=True)
            if os.getenv("CHECK_VISION","1")=="1":
                print(job("/models/test",{}),flush=True)
            print("All selected Mac tests passed",flush=True)
    finally:
        (support / "stop").touch()
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait(timeout=4)
        if (support/"server.log").is_file():
            print((support/"server.log").read_text()[-1700:])
        assert not (support/"dashboard.url").exists()
