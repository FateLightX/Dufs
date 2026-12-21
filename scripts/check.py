#!/usr/bin/env python3
"""Static consistency checks for the LuCI view, PO catalog and UCI config."""
import json
import re
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
VIEW = PROJECT / "luci-app-dufs/htdocs/luci-static/resources/view/dufs.js"
PO = PROJECT / "luci-app-dufs/po/zh_Hans/dufs.po"
CONFIG = PROJECT / "dufs/files/dufs.config"
INIT = PROJECT / "dufs/files/dufs.init"


def po_msgids(text):
    return set(re.findall(r'^msgid "(.+)"$', text, re.M))


def js_msgids(text):
    ids = set()
    for raw in re.findall(r"_\(\s*'((?:[^'\\]|\\.)*)'\s*\)", text):
        ids.add(raw.replace("\\'", "'"))
    return ids


def main():
    errors = []
    js = VIEW.read_text()
    po = PO.read_text()
    config = CONFIG.read_text()
    init = INIT.read_text()

    for path in [
        PROJECT / "luci-app-dufs/root/usr/share/luci/menu.d/luci-app-dufs.json",
        PROJECT / "luci-app-dufs/root/usr/share/rpcd/acl.d/luci-app-dufs.json",
    ]:
        json.loads(path.read_text())

    missing_po = js_msgids(js) - po_msgids(po)
    if missing_po:
        errors.append("missing PO msgids: " + ", ".join(sorted(missing_po)))

    options = set(re.findall(r"(?:option|list)\s+([a-z_]+)\s+'", config))
    used = set(re.findall(r"form\.(?:Flag|Value|DynamicList|ListValue),\s*'([a-z_]+)'", js))
    if used - options:
        errors.append("JS options missing from dufs.config: " + ", ".join(sorted(used - options)))

    for flag in ["allow_hash", "allow_archive", "render_try_index"]:
        if f'"{flag}"' not in init:
            errors.append(f"dufs.init does not handle {flag}")

    if "5244" in js:
        errors.append("dufs.js still has the 5244 default port")

    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print("check.py: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())

