#!/bin/bash
# Build the "before the fix" workspaces: plain files, no git history, no worktrees, no Tutor root (it holds secrets).
# Usage: make-copies.sh <ilmx-tutor folder> <platform checkout> <new output folder>
set -euo pipefail
src=$1 platform=$2 out=$3
[ -e "$out" ] && { echo "$out already exists"; exit 1; }
put() { mkdir -p "$3"; git -C "$1" archive "$2" | tar -x -C "$3"; }
build() { # name, ilmx-features-app commit, tutor-contrib-ilmx commit
  put "$src/ilmx-features-app" "$2" "$out/$1/ilmx-features-app"
  put "$src/tutor-contrib-ilmx" "$3" "$out/$1/tutor-contrib-ilmx"
  put "$src/openedx-org-membership" HEAD "$out/$1/openedx-org-membership"
  put "$src/frontend-app-ilmx-admin" HEAD "$out/$1/frontend-app-ilmx-admin"
  put "$platform" release/verawood.2 "$out/$1/openedx-platform"
}
build space  1b76b5d1f3e964b1c36fca9ace0bc517d90517fa 885524b9bff7c6de1765fab42784d5ed6eaeb348 &
a=$!
build studio 9fe401b8c2441f5b81e730e1df9aa1e1b152224e 885524b9bff7c6de1765fab42784d5ed6eaeb348 &
b=$!
wait $a; wait $b
