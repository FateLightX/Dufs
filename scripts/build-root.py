#!/usr/bin/env python3
"""Assemble an OpenWrt install root for dufs or luci-app-dufs."""
import argparse
import hashlib
import os
import shutil
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import lmo  # noqa: E402

APK_LIST_DIR = Path("lib/apk/packages")

os.umask(0o022)


def write_file(path, data, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str):
        data = data.encode()
    path.write_bytes(data)
    path.chmod(mode)


def chmod_dirs(root):
    for path in [root, *root.rglob("*")]:
        if path.is_dir():
            path.chmod(0o755)


def copy_file(src, dst, mode=0o644):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    dst.chmod(mode)


def write_apk_metadata(root, package, files, conffiles=()):
    files = sorted(files)
    write_file(root / APK_LIST_DIR / f"{package}.list", "".join(f"/{f}\n" for f in files))
    if conffiles:
        write_file(root / APK_LIST_DIR / f"{package}.conffiles", "".join(f"/{f}\n" for f in conffiles))
        rows = []
        for rel in conffiles:
            digest = hashlib.sha256((root / rel).read_bytes()).hexdigest()
            rows.append(f"/{rel} {digest}\n")
        write_file(root / APK_LIST_DIR / f"{package}.conffiles_static", "".join(rows))


def build_dufs(root, binary):
    files = ["etc/config/dufs", "etc/init.d/dufs", "usr/bin/dufs"]
    copy_file(binary, root / "usr/bin/dufs", 0o755)
    copy_file(PROJECT / "dufs/files/dufs.init", root / "etc/init.d/dufs", 0o755)
    copy_file(PROJECT / "dufs/files/dufs.config", root / "etc/config/dufs", 0o644)
    write_apk_metadata(root, "dufs", files, conffiles=["etc/config/dufs"])


def build_luci(root):
    view = "www/luci-static/resources/view/dufs.js"
    menu = "usr/share/luci/menu.d/luci-app-dufs.json"
    acl = "usr/share/rpcd/acl.d/luci-app-dufs.json"
    catalog = "usr/lib/lua/luci/i18n/dufs.zh-cn.lmo"

    copy_file(PROJECT / "luci-app-dufs/htdocs/luci-static/resources/view/dufs.js", root / view, 0o644)
    copy_file(PROJECT / "luci-app-dufs/root/usr/share/luci/menu.d/luci-app-dufs.json", root / menu, 0o644)
    copy_file(PROJECT / "luci-app-dufs/root/usr/share/rpcd/acl.d/luci-app-dufs.json", root / acl, 0o644)

    po = (PROJECT / "luci-app-dufs/po/zh_Hans/dufs.po").read_text()
    target = root / catalog
    target.parent.mkdir(parents=True, exist_ok=True)
    lmo.write_catalog(po, target)
    target.chmod(0o644)

    write_apk_metadata(root, "luci-app-dufs", [view, menu, acl, catalog])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--package", required=True, choices=["dufs", "luci-app-dufs"])
    parser.add_argument("--binary", type=Path)
    args = parser.parse_args()

    if args.root.exists():
        shutil.rmtree(args.root)
    args.root.mkdir(parents=True)

    if args.package == "dufs":
        if not args.binary or not args.binary.is_file():
            raise SystemExit("--binary is required for dufs")
        build_dufs(args.root, args.binary)
    else:
        build_luci(args.root)

    chmod_dirs(args.root)
    print(f"Built {args.package} root at {args.root}")


if __name__ == "__main__":
    main()

