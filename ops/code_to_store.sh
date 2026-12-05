#!/bin/bash
# Put the box-side code of one commit into the HF store as code/<sha40>.tar.gz, for boxes whose GitHub clone fails
# (the read-only box PAT was set to expire around 2026-11-30); ops/box/onstart.sh falls back to it. Only the folders a
# box runs are included: ops/, pipeline/, spoon/, the grasp-vision box scripts.
# Usage: ops/code_to_store.sh [commit]   (needs huggingface_hub in $PY; auth from HF_TOKEN or the session's proxy)
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); . "$HERE/config.env"
C=$(git -C "$HERE/.." rev-parse --verify "${1:-HEAD}^{commit}")
[ -n "$(git -C "$HERE/.." branch -r --contains "$C" 2> /dev/null)" ] || { echo "commit ${C:0:7} is not pushed"; exit 1; }
D=$(mktemp -d); trap 'rm -rf "$D"' EXIT
git -C "$HERE/.." archive -o "$D/code.tar" "$C" ops pipeline spoon docs/research/grasp-vision-2026-12-03/scripts
echo "$C" > "$D/COMMIT"; tar -rf "$D/code.tar" -C "$D" COMMIT; gzip -9 "$D/code.tar"
echo "code/$C.tar.gz: $(du -h "$D/code.tar.gz" | cut -f1)"
${PY:-python3} - "$D/code.tar.gz" "$C" "$HF_STORE" <<'PYEOF'
import sys
from huggingface_hub import HfApi
f, c, repo = sys.argv[1:]
HfApi().upload_file(path_or_fileobj=f, path_in_repo=f'code/{c}.tar.gz', repo_id=repo, repo_type='dataset',
                    commit_message=f'code tarball {c[:7]} (box fallback when the GitHub clone fails)')
print('uploaded')
PYEOF
