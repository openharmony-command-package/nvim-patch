#!/system/bin/sh
set -eu
prefix=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
signer=${BINARY_SIGN_TOOL:-binary-sign-tool}
chmod 755 "$prefix/libexec/nvim.bin" "$prefix/bin/nvim"
if command -v "$signer" >/dev/null 2>&1; then
    "$signer" sign -inFile "$prefix/libexec/nvim.bin" -outFile "$prefix/libexec/nvim.bin" -selfSign 1
fi
exec "$prefix/bin/nvim" "$@"
