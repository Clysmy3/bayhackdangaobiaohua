#!/usr/bin/env python3
"""使用 Python 3 核对《同一笔》的交付文件。只读取本地文件。"""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "制作" / "交付校验.json"
PACKAGE = ROOT / "同一笔-提交包.zip"


def digest(stream):
    value = hashlib.sha256()
    for block in iter(lambda: stream.read(1048576), b""):
        value.update(block)
    return value.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", action="store_true", help="只检查提交包和其中 13 个文件")
    options = parser.parse_args()
    data = json.loads(REPORT.read_text(encoding="utf-8"))
    checks = data["files"]
    wanted = [PACKAGE.name] if options.zip else list(checks)
    errors = []
    for name in wanted:
        target = ROOT / name
        ref = checks[name]
        if ROOT not in target.resolve().parents or not target.is_file():
            errors.append("文件缺失或路径不符  " + name)
        elif target.stat().st_size != ref["bytes"]:
            errors.append("大小有变  " + name)
        else:
            with target.open("rb") as f:
                if digest(f) != ref["sha256"]:
                    errors.append("内容有变  " + name)
    if PACKAGE.is_file() and ROOT in PACKAGE.resolve().parents:
        try:
            with zipfile.ZipFile(PACKAGE) as z:
                if z.namelist() != data["package_files"]:
                    errors.append("提交包文件列表有变")
                else:
                    for name in data["package_files"]:
                        with z.open(name) as f:
                            if digest(f) != checks[name]["sha256"]:
                                errors.append("包内文件有变  " + name)
        except (zipfile.BadZipFile, RuntimeError, OSError):
            errors.append("提交包无法正常解读")
    if errors:
        print(*errors, sep="\n")
        return 1
    print(f"校验通过。已核对 {len(wanted)} 个文件和提交包内的 {len(data['package_files'])} 个项目。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
