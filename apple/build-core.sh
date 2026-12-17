#!/bin/sh
# Builds build/apple/ReLoq.xcframework from the shared C core when it is
# missing or older than its sources. Xcode runs this before compiling the
# app and extension; it can also be run directly.
#
# ReLoq C
# Copyright (C) 2026 Karl Eick and ReLoq C contributors
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu

ROOT=$(cd "$(dirname "$0")/.." && pwd)
OUT="$ROOT/build/apple"
FRAMEWORK="$OUT/ReLoq.xcframework"
STAMP="$OUT/.xcframework-stamp"

if [ -d "$FRAMEWORK" ] && [ -f "$STAMP" ] && [ "${RELOQ_FORCE_CORE:-0}" = 0 ]; then
    newer=$(find "$ROOT/src" "$ROOT/include" "$ROOT/eci/reloq_eci_fixed_math.c" \
        "$ROOT/vendor/openevv61" "$ROOT/tools/apple/Makefile" \
        -newer "$STAMP" -type f -print -quit)
    if [ -z "$newer" ]; then
        echo "ReLoq core is up to date."
        exit 0
    fi
fi

# Xcode exports SDK and architecture settings for its own targets; the core
# Makefile chooses its SDKs itself, so run it with a minimal environment.
JOBS=$(sysctl -n hw.ncpu 2>/dev/null || echo 4)
env -i PATH="/usr/bin:/bin:/usr/sbin:/sbin" HOME="${HOME:-/tmp}" \
    ${DEVELOPER_DIR:+DEVELOPER_DIR="$DEVELOPER_DIR"} \
    make -j"$JOBS" -f "$ROOT/tools/apple/Makefile" OUT="$OUT" xcframework
touch "$STAMP"
