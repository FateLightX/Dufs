#!/usr/bin/env python3
"""Pack a prepared install root as OpenWrt 25.12 APK (apk-tools v3) or 24.10 IPK."""
import argparse
import gzip
import hashlib
import io
import os
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path

PACKAGES = {
    "dufs": {
        "description": "Dufs Chinese enhanced - web file server and WebDAV",
        "license": "MIT OR Apache-2.0",
        "url": "https://github.com/JunWan666/dufs",
        "origin": "dufs",
        "section": "net",
        "depends": [],
        "conffiles": ["/etc/config/dufs"],
    },
    "luci-app-dufs": {
        "description": "LuCI support for dufs",
        "license": "Apache-2.0",
        "url": "https://github.com/JunWan666/dufs",
        "origin": "luci-app-dufs",
        "section": "luci",
        "depends": ["luci-base", "dufs"],
        "conffiles": [],
    },
}

MAINTAINER = "FateLightX"
MACHINES = {"x86_64": 62, "aarch64_cortex-a53": 183, "aarch64_cortex-a72": 183, "aarch64_generic": 183}

POSTINST_DEFAULT = """#!/bin/sh
[ "${IPKG_NO_SCRIPT}" = "1" ] && exit 0
[ -s "${IPKG_INSTROOT}/lib/functions.sh" ] || exit 0
. ${IPKG_INSTROOT}/lib/functions.sh
export root="${IPKG_INSTROOT}"
export pkgname="{package}"
add_group_and_user
default_postinst
"""

POSTINST_UPGRADE = POSTINST_DEFAULT.replace(
    'export root="${IPKG_INSTROOT}"\n',
    'export root="${IPKG_INSTROOT}"\nexport PKG_UPGRADE=1\n',
)

PRERM_DEFAULT = """#!/bin/sh
[ -s "${IPKG_INSTROOT}/lib/functions.sh" ] || exit 0
. ${IPKG_INSTROOT}/lib/functions.sh
export root="${IPKG_INSTROOT}"
export pkgname="{package}"
default_prerm
"""

POSTINST_LUCI = """#!/bin/sh
[ -n "${IPKG_INSTROOT}" ] || {
	rm -f /tmp/luci-indexcache.*
	rm -rf /tmp/luci-modulecache/
	/etc/init.d/rpcd reload 2>/dev/null
	exit 0
}
"""

POSTINST_LUCI_OPKG = """#!/bin/sh
[ -n "${IPKG_INSTROOT}" ] || { rm -f /tmp/luci-indexcache.*; rm -rf /tmp/luci-modulecache/; /etc/init.d/rpcd reload 2>/dev/null; exit 0; }
"""


def package_scripts(package, apk):
    if package == "dufs":
        post = POSTINST_DEFAULT.replace("{package}", package)
        if apk:
            return {
                "post-install": post,
                "post-upgrade": POSTINST_UPGRADE.replace("{package}", package),
                "pre-deinstall": PRERM_DEFAULT.replace("{package}", package),
            }
        return {"postinst": post, "prerm": PRERM_DEFAULT.replace("{package}", package)}
    post = POSTINST_LUCI if apk else POSTINST_LUCI_OPKG
    return {"post-install": post, "post-upgrade": post} if apk else {"postinst": post}


def validate_binary(root, arch):
    binary = root / "usr/bin/dufs"
    if not binary.exists():
        return
    header = binary.read_bytes()[:20]
    if not header.startswith(b"\x7fELF\x02\x01") or int.from_bytes(header[18:20], "little") != MACHINES[arch]:
        raise SystemExit(f"dufs binary does not match architecture {arch}")


def build_apk(package, root, output, version, arch, apk_tool):
    meta = PACKAGES[package]
    apk_tool = apk_tool or os.environ.get("APK") or shutil.which("apk")
    if not apk_tool or not Path(apk_tool).exists():
        raise SystemExit("apk tool not found; pass --apk /path/to/apk-tools-3")

    validate_binary(root, arch)

    with tempfile.TemporaryDirectory() as tmp:
        scripts = package_scripts(package, apk=True)
        cmd = [str(apk_tool), "mkpkg",
               "--info", f"name:{package}",
               "--info", f"version:{version}",
               "--info", f"description:{meta['description']}",
               "--info", f"arch:{arch}",
               "--info", f"license:{meta['license']}",
               "--info", f"origin:{meta['origin']}",
               "--info", f"url:{meta['url']}",
               "--info", f"maintainer:{MAINTAINER}",
               "--info", f"tags:openwrt:section={meta['section']}"]
        if meta["depends"]:
            cmd += ["--info", "depends:" + " ".join(meta["depends"])]
        for kind, content in scripts.items():
            script = Path(tmp) / kind
            script.write_text(content)
            script.chmod(0o755)
            cmd += ["--script", f"{kind}:{script}"]
        cmd += ["--files", str(root), "--output", str(output)]

        env = os.environ.copy()
        env["SOURCE_DATE_EPOCH"] = "0"
        run_apk_with_root_owner(cmd, root, env)


def run_apk_with_root_owner(cmd, root, env):
    """apk mkpkg records file ownership; make the root appear root-owned."""
    if os.geteuid() == 0:
        subprocess.run(cmd, check=True, env=env)
        return

    sudo = shutil.which("sudo")
    if sudo and subprocess.run([sudo, "-n", "true"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
        uid, gid = os.getuid(), os.getgid()
        subprocess.run([sudo, "-n", "chown", "-R", "0:0", str(root)], check=True)
        try:
            subprocess.run(cmd, check=True, env=env)
        finally:
            subprocess.run([sudo, "-n", "chown", "-R", f"{uid}:{gid}", str(root)], check=True)
        return

    fakeroot = shutil.which("fakeroot")
    if fakeroot:
        subprocess.run([fakeroot] + cmd, check=True, env=env)
        return
    subprocess.run(cmd, check=True, env=env)


def tar_add_bytes(tar, name, content, mode):
    info = tarfile.TarInfo(name)
    info.size = len(content)
    info.mode = mode
    info.uid = info.gid = 0
    info.uname = info.gname = "root"
    info.mtime = 0
    tar.addfile(info, io.BytesIO(content))


def build_ipk(package, root, output, version, arch):
    meta = PACKAGES[package]
    validate_binary(root, arch)

    installed_size = sum(p.stat().st_size for p in root.rglob("*") if p.is_file())
    depends = ", ".join(meta["depends"])
    control = "\n".join(filter(None, [
        f"Package: {package}",
        f"Version: {version}",
        f"Depends: {depends}" if depends else "",
        f"Section: {meta['section']}",
        f"Architecture: {arch}",
        f"Installed-Size: {installed_size}",
        f"Maintainer: {MAINTAINER}",
        f"License: {meta['license']}",
        f"Description: {meta['description']}",
        "",
    ])).encode()

    conffiles = "\n".join(meta["conffiles"]).encode() + b"\n" if meta["conffiles"] else b""
    scripts = package_scripts(package, apk=False)

    control_buf = io.BytesIO()
    with gzip.GzipFile(fileobj=control_buf, mode="wb", mtime=0) as gz:
        with tarfile.open(fileobj=gz, mode="w|", format=tarfile.GNU_FORMAT) as tar:
            tar_add_bytes(tar, "./control", control, 0o644)
            if conffiles:
                tar_add_bytes(tar, "./conffiles", conffiles, 0o644)
            for name, content in scripts.items():
                tar_add_bytes(tar, f"./{name}", content.encode(), 0o755)
    control_tgz = control_buf.getvalue()

    data_buf = io.BytesIO()
    with gzip.GzipFile(fileobj=data_buf, mode="wb", mtime=0) as gz:
        with tarfile.open(fileobj=gz, mode="w|", format=tarfile.GNU_FORMAT) as tar:
            def filt(info):
                info.uid = info.gid = 0
                info.uname = info.gname = "root"
                info.mtime = 0
                return info
            for item in sorted(root.iterdir()):
                if item.name == "lib":
                    continue
                tar.add(item, arcname="./" + item.name, filter=filt)
            lib = root / "lib"
            if lib.exists():
                for item in sorted(lib.iterdir()):
                    if item.name != "apk":
                        tar.add(item, arcname="./lib/" + item.name, filter=filt)
    data_tgz = data_buf.getvalue()

    outer_buf = io.BytesIO()
    with gzip.GzipFile(fileobj=outer_buf, mode="wb", mtime=0) as gz:
        with tarfile.open(fileobj=gz, mode="w|", format=tarfile.GNU_FORMAT) as tar:
            tar_add_bytes(tar, "./debian-binary", b"2.0\n", 0o644)
            tar_add_bytes(tar, "./control.tar.gz", control_tgz, 0o644)
            tar_add_bytes(tar, "./data.tar.gz", data_tgz, 0o644)
    output.write_bytes(outer_buf.getvalue())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("package", choices=sorted(PACKAGES))
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--version", default="1.1.0-r1")
    parser.add_argument("--arch", required=True, choices=sorted(MACHINES))
    parser.add_argument("--apk", help="path to apk-tools 3 binary (for .apk output)")
    args = parser.parse_args()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.suffix == ".apk":
        build_apk(args.package, args.root, args.output, args.version, args.arch, args.apk)
    elif args.output.suffix == ".ipk":
        build_ipk(args.package, args.root, args.output, args.version, args.arch)
    else:
        raise SystemExit("output must end with .apk or .ipk")
    print(f"Wrote {args.output} ({args.output.stat().st_size} bytes)")


if __name__ == "__main__":
    main()

