#!/usr/bin/env python3
"""Prepare identical review packets and verify separately returned reports. Python 3.10+."""
import argparse
import hashlib
import json
import re
import secrets
import shutil
import stat
import sys
from datetime import datetime, timezone
from pathlib import Path, PureWindowsPath

TEMPLATE = Path(__file__).resolve().parents[1] / "references" / "reviewer.md"
MODES = {
    "independent": "允许在本地自行编写小型核查程序或手算。随稿代码只读，不直接执行。",
    "read": "本轮仅可阅读和纸面推算，不运行分析程序。",
    "rerun": "可独立编写核查程序。仅在已授权且审查确认安全时，才可在 work/ 的隔离副本上运行随稿分析程序。",
}
STATEMENT = "<!-- independence: clear -->"
BLOCKED = {
    "agents.md", "agents.override.md", "claude.md", "skill.md", "auth.json",
    "report.md", "request.md", "id_rsa", "id_ed25519", "009-temp-not-for-codex",
    "credentials.json", "credentials", "secrets.json", "token.json", "tokens.json",
    "passwords.txt", "id_ed25519.pub", ".git", ".aws", ".ssh", ".netrc",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(file):
    h = hashlib.sha256()
    with file.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def write_new(path, data):
    with path.open("xb") as f:
        f.write(data)


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def normal(path, directory=False):
    info = path.lstat()
    ok = stat.S_ISDIR if directory else stat.S_ISREG
    require(ok(info.st_mode) and not getattr(info, "st_file_attributes", 0) & 1024,
            f"拒绝链接、重解析点或非普通路径: {path}")
    if not directory:
        require(info.st_nlink == 1, f"拒绝硬链接: {path}")
    return path


def base_path(path):
    path = path.absolute()
    for part in path.parts:
        require(part != ".." and part.casefold() not in BLOCKED
                and not part.casefold().startswith(".env"), "拒绝受保护的根路径或父级跳转")
    return path


def safe_name(name):
    require(name and not PureWindowsPath(name).anchor, "只允许送审目录内的相对文件名")
    parts = name.replace("\\", "/").split("/")
    for part in parts:
        require(part and not part.startswith(".") and not part.endswith((" ", "."))
                and part.casefold() not in BLOCKED and not PureWindowsPath(part).is_reserved()
                and not re.search(r'[\x00-\x1f<>:"|?*\x60]', part)
                and not part.lower().endswith((".key", ".pem", ".pfx", ".p12")),
                f"拒绝不安全或非送审路径: {name}")
    return "/".join(parts)


def selected(source, names):
    paths = {}
    for item in names:
        name = safe_name(item)
        require(name.casefold() not in {k.casefold() for k in paths}, "送审文件重名")
        file = source
        for part in name.split("/")[:-1]:
            file = normal(file / part, True)
        paths[name] = normal(source / name)
    require(any(f.stat().st_size > 0 for f in paths.values()), "材料为空")
    return paths


def inventory(base, allowed):
    def walk(parent):
        for f in parent.iterdir():
            name = f.relative_to(base).as_posix()
            require(name in allowed or any(k.startswith(name + "/") for k in allowed),
                    "送审目录多出未列入清单的文件或目录")
            info = f.lstat()
            if stat.S_ISDIR(info.st_mode):
                yield from walk(normal(f, True))
            else:
                yield normal(f)
    return {f.relative_to(base).as_posix(): digest(f) for f in walk(normal(base, True))}


def prompt(args, files):
    web = ("本轮离线，不联网。" if args.offline else
           "可用公开的通用方法词或已发表的文献题名核查公开来源，不发送保密信息。")
    for label in (args.venue, args.language):
        require(label.strip() and len(label) <= 180 and not re.search(r"[\r\n{}]", label),
                "期刊和语言限单行中性名称")
    values = dict(venue=args.venue, language=args.language, web=web, mode=MODES[args.mode],
                  files="\n".join(f"- input/{k}  SHA-256 {v}" for k, v in files.items()))
    body = re.sub(r"{{(\w+)}}", lambda m: values[m[1]], TEMPLATE.read_text(encoding="utf-8"))
    return body.encode("utf-8")


def create_slot(root, paths, request):
    slot = root / secrets.token_hex(6)
    slot.mkdir()
    (slot / "work").mkdir()
    (slot / "input").mkdir()
    for name, src in paths.items():
        dest = slot / "input" / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        with src.open("rb") as f, dest.open("xb") as g:
            shutil.copyfileobj(f, g)
    write_new(slot / "request.md", request)
    return slot.name


def checked_slots(root, manifest):
    ids = manifest["slots"]
    require(len(ids) == manifest["count"] in (2, 3) and len(set(ids)) == len(ids),
            "人数或目录不一致")
    slots = []
    for sid in ids:
        require(re.fullmatch("[0-9a-f]{12}", sid), "目录标识异常")
        slot = normal(root / sid, True)
        require(digest(normal(slot / "request.md")) == manifest["request_sha256"],
                f"指令变动: {sid}")
        require(inventory(slot / "input", manifest["files"]) == manifest["files"],
                f"材料变动: {sid}")
        slots.append(slot)
    return slots


def seal_manifest(root, manifest):
    checked_slots(root, manifest)
    manifest["created_utc"] = datetime.now(timezone.utc).isoformat()
    data = encode(manifest)
    seal = sha(data)
    write_new(root / f"manifest-{seal}.json", data)
    if "replaces_seal" in manifest:
        write_new(root / ("retired-" + manifest["replaces_seal"]), seal.encode())
    print("seal", seal)
    for code, sid in zip("ABC", manifest["slots"]):
        print(code, root / sid)


def prepare(args):
    source = normal(base_path(args.source), True)
    root = base_path(args.out)
    paths = selected(source, args.files)
    files = {name: digest(f) for name, f in paths.items()}
    request = prompt(args, files)
    root.mkdir(parents=True, exist_ok=False)
    ids = [create_slot(root, paths, request) for _ in range(args.count)]
    manifest = dict(schema=1, count=args.count, slots=ids, files=files,
                    request_sha256=sha(request), blind=args.blind,
                    mode=args.mode, offline=args.offline)
    seal_manifest(root, manifest)


def load_round(args):
    root = normal(base_path(args.out), True)
    seal = args.seal.lower()
    require(re.fullmatch("[a-f0-9]{64}", seal), "请提供送审时记录的完整 seal")
    require(not (root / f"retired-{seal}").exists(), "原清单已被补派后的新清单取代")
    raw = normal(root / f"manifest-{seal}.json").read_bytes()
    require(sha(raw) == seal, "清单校验不符")
    manifest = json.loads(raw)
    return root, manifest, checked_slots(root, manifest)


def reissue(args, root, manifest, slots):
    index = "ABC".index(args.slot)
    require(index < len(slots), "本轮无此席位")
    reference = slots[(index + 1) % len(slots)]
    paths = selected(reference / "input", manifest["files"])
    sid = create_slot(root, paths, (reference / "request.md").read_bytes())
    manifest["slots"][index] = sid
    manifest["replaces_seal"] = args.seal.lower()
    manifest["reissued"] = args.slot
    seal_manifest(root, manifest)


def assemble(seal, hashes, manifest, slots):
    require(len(hashes) == len(slots), "回执不足或多于预定人数")
    request = (slots[0] / "request.md").read_bytes()
    require(sha(request) == manifest["request_sha256"], "指令不一致")
    parts = [b"# " + "AI 模拟外审原件\n\n".encode(),
             f"有效回执数 {len(slots)}。清单 SHA-256 为 {seal}。\n\n".encode(),
             "## 共同指令原文\n\n".encode(), request]
    seen = set()
    receipts = {}
    for code, slot, returned in zip("ABC", slots, hashes):
        raw = normal(slot / "report.md").read_bytes()
        require(sha(raw) == returned.lower(), f"{code} 报告与回执不符")
        lines = raw.decode("utf-8-sig").strip().splitlines()
        body = " ".join(" ".join(lines[:-1]).split())
        require(body and lines[-1].strip() == STATEMENT and STATEMENT not in body
                and "CONTAMINATED" not in body, f"{code} 无有效隔离声明或无正文")
        require(body not in seen, "发现正文相同的报告，需核对会话来源")
        seen.add(body)
        receipts[code] = sha(raw)
        parts.extend([f"\n\n---\n\n## 审稿人 {code} 原文\n\n".encode(), raw])
    bundle = b"".join(parts) + b"\n"
    evidence = dict(seal=seal, report_sha256=receipts, bundle_sha256=sha(bundle))
    return bundle, evidence


def collect(args, root, manifest, slots):
    bundle, evidence = assemble(args.seal, args.hashes, manifest, slots)
    checked_slots(root, manifest)
    output = root / "collected"
    output.mkdir()
    write_new(output / "referee-reports.md", bundle)
    write_new(output / "checksums.json", encode(evidence))
    print(output / "referee-reports.md")
    print("已核对文件和回执。会话来源、报告完整性和学术判断仍需编者核实。")


def audit(output, seal, manifest, slots):
    normal(output, True)
    evidence = json.loads(normal(output / "checksums.json").read_bytes())
    hashes = [evidence["report_sha256"][k] for k in "ABC"[:len(slots)]]
    bundle, rebuilt = assemble(seal, hashes, manifest, slots)
    require(evidence == rebuilt and
            normal(output / "referee-reports.md").read_bytes() == bundle,
            "收卷记录与当前文件不一致")
    print("交卷原件、收卷记录和合订本一致")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    prepare_cmd = commands.add_parser("prepare", help="从已检查的副本制备送审件")
    prepare_cmd.add_argument("--source", type=Path, required=True)
    prepare_cmd.add_argument("--files", nargs="+", required=True)
    prepare_cmd.add_argument("--count", type=int, choices=(2, 3), default=3)
    prepare_cmd.add_argument("--venue", default="本领域一般学术期刊")
    prepare_cmd.add_argument("--language", default="中文")
    prepare_cmd.add_argument("--mode", choices=MODES, default="independent")
    prepare_cmd.add_argument("--blind", choices=("checked", "limited"), required=True)
    prepare_cmd.add_argument("--offline", action="store_true")
    prepare_cmd.add_argument("--out", type=Path, required=True)
    for name in ("check", "reissue", "collect"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--out", type=Path, required=True)
        cmd.add_argument("--seal", required=True)
        if name == "collect":
            cmd.add_argument("--hashes", nargs="+", required=True)
        if name == "reissue":
            cmd.add_argument("--slot", choices=list("ABC"), required=True)
    args = cli.parse_args()
    if args.command == "prepare":
        prepare(args)
        return
    root, manifest, slots = load_round(args)
    if args.command == "check":
        print(f"{len(slots)} 份送审文件与指令校验一致")
        if (root / "collected").exists():
            audit(root / "collected", args.seal, manifest, slots)
        return
    require(not (root / "collected").exists(), "本轮已收卷。请保留，勿覆盖。")
    if args.command == "reissue":
        reissue(args, root, manifest, slots)
    else:
        collect(args, root, manifest, slots)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError) as exc:
        sys.exit(f"未通过: {exc}")
