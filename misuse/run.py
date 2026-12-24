#!/usr/bin/env python3
"""What a program does wrong with the binding, and what stops it.

    python3 misuse/run.py [dz]

Each file in misuse/refused is a small program `dz check` must refuse, with the error its first
line names, the first `dz` gives. Each in misuse/stopped compiles, and `dz run` must end as its first
line says: with a panic whose text it gives, or well.
"""
import os, pathlib, re, shutil, subprocess, sys

here = pathlib.Path(__file__).resolve().parent
dz = sys.argv[1] if len(sys.argv) > 1 else "dz"
work = here.parent / "build" / "misuse"
(work / "src").mkdir(parents=True, exist_ok=True)
(work / "dazzle.toml").write_text(f"""[module]
name    = "misuse"
sources = ["src/**/*.dz"]

[dependencies]
std = {{ open = true }}
sdl = {{ path = "{here.parent.as_posix()}" }}
""")
# The file dialogs' `zenity`, which answers after a second.
fake = work / "bin" / "zenity"
fake.parent.mkdir(exist_ok=True)
fake.write_text("#!/bin/sh\n[ \"$1\" = --version ] && echo 4.0.0 && exit 0\nsleep 1\necho /tmp/a\n")
fake.chmod(0o755)
env = {**os.environ, "PATH": f"{fake.parent}{os.pathsep}{os.environ['PATH']}", "SDL_FILE_DIALOG_DRIVER": "zenity"}
bad = 0


def run(case, *args):
    shutil.copy(case, work / "src" / "main.dz")
    r = subprocess.run([dz, *args], cwd=work, env=env, capture_output=True, text=True, timeout=600)
    return r.returncode, r.stdout + r.stderr


def tell(case, ok, text):
    global bad
    print(f"  {'ok  ' if ok else 'FAIL'}  {case.parent.name}/{case.stem}")
    if not ok:
        bad += 1
        print("\n".join("        " + l for l in text.splitlines()[:40]))


for case in sorted((here / "refused").glob("*.dz")):
    want = re.match(r"// error\[(DZ\d+)\]", case.read_text())[1]
    code, out = run(case, "check", ".")
    got = re.findall(r"^error\[(DZ\d+)\]", out, re.M)
    tell(case, code != 0 and got[:1] == [want], f"wanted {want}, got {got}\n{out}")

for case in sorted((here / "stopped").glob("*.dz")):
    want = re.match(r"// (panic: (.*)|ends well)", case.read_text())
    code, out = run(case, "run", ".")
    if want[2]:
        ok = code != 0 and "panic: " + want[2] in out
    else:
        ok = code == 0
    tell(case, ok, f"wanted {want[1]!r}, exit {code}\n{out}")

sys.exit(1 if bad else 0)
