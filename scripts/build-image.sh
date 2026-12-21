#!/bin/sh
# Build a firmware image with ImageBuilder using the locally built packages.
# Usage: build-image.sh <imagebuilder-dir> <packages-dir> [packages...]
set -eu

IB=$(cd "$1" && pwd)
PKGS=$(cd "$2" && pwd)
shift 2

for apk in "$PKGS"/*.apk; do
	cp "$apk" "$IB/packages/"
done

cd "$IB"
make image PROFILE="generic" PACKAGES="$*"

