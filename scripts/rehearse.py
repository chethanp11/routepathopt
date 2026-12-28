"""Local distribution rehearsal. Supply a separately built Routing Decider wheel."""

import email
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tempfile
import tarfile
import zipfile

retired = {"hal.py", "hal_scicode.py", "sandbox.py", "release.py", "resolver.py", "overhead.py"}
python = sys.executable
companion = Path(sys.argv[1]).resolve(strict=True)
with tempfile.TemporaryDirectory() as root:
    out = Path(root)
    subprocess.run(
        [
            python,
            "-c",
            "import sys, setuptools.build_meta as b; b.build_sdist(sys.argv[1])",
            root,
        ],
        check=True,
    )
    (archive,) = out.glob("*.tar.gz")
    licence = Path("LICENSE").read_bytes()
    with tarfile.open(archive) as source:
        assert not any(
            any(part in x.name for part in ("/teaching/","/samples/","/examples/","/tests/")) for x in source.getmembers()
        )
        assert not retired.intersection(Path(name).name for name in source.getnames())
        (notice,) = [p for p in source.getmembers() if p.name.endswith("/LICENSE")]
        assert source.extractfile(notice).read() == licence
    subprocess.run(
        [
            python,
            "-m",
            "pip",
            "wheel",
            "--no-index",
            "--no-cache-dir",
            "--no-deps",
            "--no-build-isolation",
            "-w",
            root,
            str(archive),
        ],
        check=True,
    )
    (wheel,) = out.glob("routing_optimizer-*.whl")
    with zipfile.ZipFile(wheel) as z:
        assert all(
            x.startswith(("routing_optimizer/", "routing_optimizer-"))
            for x in z.namelist()
        )
        assert not any(x.endswith((".env", ".pyc", ".key")) for x in z.namelist())
        assert not any(
            x.endswith(("cards.py", "benchmark.py", ".json")) for x in z.namelist()
        )
        assert not retired.intersection(Path(name).name for name in z.namelist())
        (meta,) = [n for n in z.namelist() if n.endswith("/METADATA")]
        m = email.message_from_bytes(z.read(meta))
        assert m["Name"] == "routing-optimizer" and m["Version"] in wheel.name
        assert m["Requires-Python"] == ">=3.10"
        assert {u.split(", ")[1] for u in m.get_all("Project-URL")} == {
            "https://github.com/chethanp11/routing-optimizer",
            "https://github.com/chethanp11/routing-optimizer#documentation",
            "https://github.com/chethanp11/routing-optimizer/issues",
            "https://github.com/chethanp11/routing-optimizer/blob/main/CHANGELOG.md",
            "https://chethan-space.vercel.app/projects/model-routing-toolkit",
        }
        assert m["License-Expression"] == "MIT"
        assert m.get_all("License-File") == ["LICENSE"]
        assert (
            z.read(str(PurePosixPath(meta).parent / "licenses" / "LICENSE")) == licence
        )
        print(m["Version"], "Licence:", m["License-Expression"])
    subprocess.run([python, "-m", "venv", str(out / "venv")], check=True)
    scripts = out / "venv" / ("Scripts" if sys.platform == "win32" else "bin")

    def run(cmd, *args, code=0):
        r = subprocess.run(
            [str(scripts / cmd), *args], cwd=root, text=True, capture_output=True
        )
        if r.returncode != code:
            raise RuntimeError(r.stderr)
        return r.stdout

    run("python", "-m", "pip", "install", "--no-index", str(companion), str(wheel))
    run("python", "-m", "pip", "check")
    assert "--nomination" in run("routing-decider", "--help")
    help_text = run("routing-optimizer", "--help")
    assert "Routing Optimizer" in help_text and "Routing Decider" in help_text
    assert help_text.index("studio") < help_text.index("simulate")
    tests = str(Path("tests").resolve())
    # Generate private, disposable observations outside both installed packages.
    fixture = """import sys, json
sys.path.insert(0, sys.argv[1])
from test_handoff_audit import priced
print(json.dumps(priced()))
"""
    recording = json.loads(run("python", "-I", "-c", fixture, tests))
    for key in ("qualified", "missing", "rejected"):
        data = json.loads(json.dumps(recording))
        if key == "missing":
            data["holdout"][0]["evaluation_usd"] = None
        if key == "rejected":
            data["holdout"][0]["accepted"] = False
        (out / "recording.json").write_text(json.dumps(data))
        run("routing-optimizer", "rank", "--config", "recording.json")
        run("routing-optimizer", "nominate", "--config", "recording.json",
            "--output", key, code=0 if key == "qualified" else 2)
        packet = json.loads((out / key).read_text())
        assert packet["schema"] == "routing-nomination/4"
        assert (packet["result"]["status"] == "qualified") == (key == "qualified")
        review = json.loads(run("routing-decider", "--nomination", key, "--json"))
        assert review["plan_id"] == packet["id"]
        assert review["status"] == "gather evidence"
        assert review["experiment"] == packet["result"]["experiment"]
    for retired_module in retired:
        name = "routing_optimizer." + Path(retired_module).stem
        run("python", "-I", "-c", f"import importlib.util; assert importlib.util.find_spec({name!r}) is None")
    run("routing-optimizer", "studio", "--help")
    run("routing-optimizer", "rank", "--help")
    print("Clean install verified", wheel.name)
