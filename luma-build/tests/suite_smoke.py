import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from openpyxl import load_workbook
from pptx import Presentation

script = Path(__file__).resolve().parents[1] / "scripts/suite.py"


def run(*args, code=0):
    p = subprocess.run(
        [sys.executable, str(script), *args],
        check=False,
        capture_output=True,
        text=True,
    )
    assert p.returncode == code, (args, p.stdout, p.stderr)
    return p.stdout


with tempfile.TemporaryDirectory() as d:
    os.environ["HOME"] = d
    for name in ["a", "b"]:
        path = Path(d) / name / "demo"
        path.mkdir(parents=True)
        os.chdir(path)
        assert not run("memory")
        assert name + "-note" in run("memory", "--save", name + "-note")
    Path("a.py").write_text("x=1")
    run("backup", "a.py")
    assert not list(Path(d).rglob("manifest.json"))
    snap = run("backup", "a.py", "--apply").splitlines()[-1]
    Path("a.py").write_text("x=2")
    run("restore", snap)
    assert Path("a.py").read_text() == "x=2"
    run("restore", snap, "--apply")
    assert Path("a.py").read_text() == "x=1"
    run("backup", "../a.py", "--apply", code=1)
    Path("a.csv").write_text("Ad,Ölçüm\nİstanbul,0\nİstanbul,\n")
    assert '"duplicate": 1' in run(
        "quality", "a.csv", "--key", "Ad", "--required", "Ölçüm", code=1
    )
    Path("a.csv").write_text("Ad,Ölçüm\nİstanbul,0\nAnkara,=1+1\n")
    run("report", "a.csv", "out")
    assert load_workbook("out/metrics.xlsx").active["B3"].data_type == "s"
    assert len(Presentation("out/metrics.pptx").slides) == 1
    assert Path("out/metrics.pdf").read_bytes().startswith(b"%PDF")
    run("quality", "out/metrics.xlsx", "--key", "Ad")
    sqlite3.connect("db").execute("create table t(x)")
    assert "SCAN" in run("performance", "db", "select * from t")
    run("performance", "db", "delete from t", code=1)
    print("memory, backup, quality, reporting, performance OK", flush=True)
    entries = [
        {
            "request": {"url": "http://localhost/demo?private=value", "method": "GET"},
            "response": {"status": 200},
            "time": t,
        }
        for t in (1, 5, 99)
    ]
    Path("sample.har").write_text(json.dumps({"log": {"entries": entries}}))
    assert json.loads(run("timings", "sample.har", "/demo"))["median_ms"] == 5
    http = ThreadingHTTPServer(("127.0.0.1", 0), SimpleHTTPRequestHandler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{http.server_port}/"
    Path("index.html").write_text('<button style="width:600px"></button>')
    info = run("visual", "before", url)
    assert '"unlabeled": 1' in info and '"overflow": 218' in info, info
    Path("index.html").write_text("<button>OK</button>")
    assert '"changedBox": [' in run("visual", "after", url, "--baseline", "before")
    http.shutdown()
    print("visual, ui OK")
    os.chdir(script.parent)
