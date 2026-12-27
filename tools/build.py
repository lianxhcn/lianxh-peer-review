"""Build and verify the three public downloads using only the Python standard library."""
import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "downloads"
NAME = "lianxh-peer-review"
WEB = NAME + "-web"
WEB_SRC = ROOT / "chatgpt" / WEB
CODEX_SRC = ROOT / "codex" / NAME
BASE = ["SKILL.md", "agents/openai.yaml"]
CODEX_FILES = BASE + [
    "scripts/panel.py", "evals/test_panel.py", "evals/evals.json",
    "references/editor.md", "references/reviewer.md", "references/runbook.md",
]
REFS = ["01-prepare.md", "02-reviewer.md", "03-editor.md", "04-receipts.md"]
WEB_FILES = BASE + ["references/" + f for f in REFS]


def check(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    check(not path.is_symlink() and path.resolve().is_relative_to(ROOT), path)
    data = path.read_bytes()
    text = data.decode("utf-8")
    check("\ufffd" not in text and data and len(data) < 500_000, path)
    if path.suffix == ".md":
        for link in re.findall(r"\]\(([^)]+)\)", text):
            if not link.startswith("https://"):
                check((path.parent / link).is_file(), f"Missing link in {path.name}: {link}")
    return data


def skill(source, allow):
    extras = {p.relative_to(source).as_posix() for p in source.rglob("*")
              if p.is_file() and "__pycache__" not in p.parts} - set(allow)
    check(not extras, f"Review unexpected files before building: {extras}")
    items = {source.name + "/" + name: read(source / name) for name in allow}
    main = items[source.name + "/SKILL.md"].decode("utf-8")
    check(main.startswith("---\nname: " + source.name + "\n"), source)
    version = re.search(r'^  version: "(\d+\.\d+\.\d+)"$', main, re.M)
    check(version, "Use a quoted major.minor.patch version in SKILL.md")
    return items, version[1]


def pack(files):
    stream = BytesIO()
    with zipfile.ZipFile(stream, "w") as z:
        for name, data in sorted(files.items()):
            entry = zipfile.ZipInfo(name, (2020, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            z.writestr(entry, data, compress_type=zipfile.ZIP_STORED)
    return stream.getvalue()


def archive(filename, files, verify):
    path = OUT / filename
    if not path.exists() and not verify:
        with path.open("xb") as f:
            f.write(pack(files))
    check(path.is_file() and not path.is_symlink(), filename)
    with zipfile.ZipFile(path) as z:
        check(len(z.infolist()) == len(files) and set(z.namelist()) == set(files), filename)
        check(z.testzip() is None, filename)
        for k, value in files.items():
            check(z.read(k) == value, f"{filename}: {k} changed. Increase the version first.")
    return path.read_bytes()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify only, write nothing")
    verify = parser.parse_args().check
    if not verify:
        OUT.mkdir(exist_ok=True)
    codex, cv = skill(CODEX_SRC, CODEX_FILES)
    web, wv = skill(WEB_SRC, WEB_FILES)
    codex_name = f"{NAME}-v{cv}.zip"
    native = f"{WEB}-v{wv}.zip"
    kit_name = f"{NAME}-chatgpt-kit-v{wv}.zip"
    results = {codex_name: archive(codex_name, codex, verify),
               native: archive(native, web, verify)}
    guide = read(ROOT / "chatgpt/START-HERE.md").decode("utf-8")
    check(native in guide, "Update the upload filename in START-HERE.md")
    kit = {"START-HERE.md": guide.replace(WEB + "/references/", "").encode(),
           "00-start.md": read(ROOT / "chatgpt/00-start.md"),
           native: results[native]}
    kit.update({name: web[WEB + "/references/" + name] for name in REFS})
    for link in re.findall(r"\]\(([^)]+)\)", kit["START-HERE.md"].decode()):
        check(link.startswith("https://") or link in kit, link)
    results[kit_name] = archive(kit_name, kit, verify)
    checksums = "".join(f"{sha256(data).hexdigest()}  {name}\n"
                        for name, data in sorted(results.items()))
    index = OUT / "SHA256SUMS.txt"
    if not verify:
        index.write_text(checksums, encoding="ascii", newline="\n")
    check(index.read_text(encoding="ascii") == checksums, "Checksum mismatch")
    print(checksums, end="")


if __name__ == "__main__":
    main()
