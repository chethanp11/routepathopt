"""Local distribution rehearsal. Supply a separately built RouteCostCheck wheel."""
import email
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

python = sys.executable
companion = Path(sys.argv[1]).resolve(strict=True)
with tempfile.TemporaryDirectory() as root:
    out = Path(root)
    subprocess.run([python, "-c", "import sys, setuptools.build_meta as b; b.build_sdist(sys.argv[1])",
                    root], check=True)
    archive, = out.glob("*.tar.gz")
    subprocess.run([python,"-m","pip","wheel","--no-index","--no-cache-dir","--no-deps",
                    "--no-build-isolation","-w",root,str(archive)],check=True)
    wheel, = out.glob("routepathopt*.whl")
    with zipfile.ZipFile(wheel) as z:
        assert all(x.startswith(("routepathopt/", "routepathopt-")) for x in z.namelist())
        assert not any(x.endswith((".env",".pyc",".key")) for x in z.namelist())
        meta, = [n for n in z.namelist() if n.endswith("/METADATA")]
        m = email.message_from_bytes(z.read(meta))
        assert m["Name"] == "routepathopt" and m["Version"] in wheel.name
        assert m["Requires-Python"] == ">=3.10"
        assert {u.split(", ")[1] for u in m.get_all("Project-URL")} == {
            "https://github.com/chethanp11/routepathopt",
            "https://chethan-space.vercel.app/projects/routepathopt"}
        print(m["Version"], "Licence:", m["License-Expression"] or "owner decision pending")
    subprocess.run([python,"-m","venv",str(out/"venv")],check=True)
    scripts=out/"venv"/("Scripts" if sys.platform=="win32" else "bin")

    def run(cmd, *args, code=0):
        r = subprocess.run([str(scripts/cmd),*args],cwd=root,text=True,capture_output=True)
        if r.returncode != code:
            raise RuntimeError(r.stderr)
        return r.stdout

    run("python","-m","pip","install","--no-index",str(companion),str(wheel))
    run("python","-m","pip","check")
    assert "Recommendation: C" in run("routecostcheck")
    run("routepathopt","example","card_portfolio","case.json")
    run("routepathopt","example","card_portfolio","case.json",code=2)
    sim=json.loads(run("routepathopt","simulate","--config","case.json"))
    assert sim["baselines"]["fixed"]["monthly_usd"]==900
    report=json.loads(run("routepathopt","optimise","--config","case.json","--compare","2000"))
    assert report["recommendation"]["monthly_usd"]==740
    assert report["comparison"]["recommendation"]["monthly_usd"]==180
    run("routepathopt","example","no_coverage","fail.json")
    run("routepathopt","optimise","--config","fail.json","--policy","bad.json",code=2)
    assert not (out/"bad.json").exists()
    print(run("python", str(Path("scripts/check_bridge.py").resolve())))
    print(run("python", str(Path("scripts/check_lifecycle.py").resolve())))
    print("Clean install verified",wheel.name)
