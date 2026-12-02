# Contributing

English | [简体中文](CONTRIBUTING.zh-CN.md)

Usage instructions are documented in [README.md](README.md). Source preparation, dependency builds, cross-compilation, OCP staging, and validation are documented in [docs/BUILD.md](docs/BUILD.md).

## Repository layout

| Path | Contents |
| --- | --- |
| `manifest.json` | Pinned upstream Neovim tag/commit, 16 dependency tarball URLs/SHA-256s, and OHOS SDK pins |
| `patches/` | Reusable `neovim-ohos-0.12.7.patch`, `libuv-ohos-1.52.1.patch`, and `.sha256` sidecars |
| `runtime/` | Relocatable `/system/bin/sh` wrappers (`nvim`, `install-ohos.sh`) |
| `scripts/` | `ohos-cc.py`, `cc-*` wrappers, `manage.py`, `check-patch.py`, `test-device.py`, `verify-release.py` |
| `docs/` | Build and validation guides alongside machine-readable reports under `docs/test-results/` |
| `.work/`, `dist/`, `artifacts/` | Local dependency tarballs, builds, OCP stages, and release archives; ignored by Git |

## Updating patches

1. Run `python3 scripts/manage.py prepare` to verify the clean upstream Neovim checkout, apply [patches/neovim-ohos-0.12.7.patch](patches/neovim-ohos-0.12.7.patch), and verify all dependency tarballs.
2. For Neovim changes:
   - Edit files in `.work/upstream/neovim/`.
   - Export the binary diff and checksum:
     ```sh
     git -C .work/upstream/neovim diff --binary > patches/neovim-ohos-0.12.7.patch
     (cd patches && shasum -a 256 neovim-ohos-0.12.7.patch > neovim-ohos-0.12.7.patch.sha256)
     ```
3. For `libuv` changes, regenerate [patches/libuv-ohos-1.52.1.patch](patches/libuv-ohos-1.52.1.patch) against a clean extracted `libuv-1.52.1` tree and update `patches/libuv-ohos-1.52.1.patch.sha256`, then remove `.work/deps/<arch>/.deps-ready` before rebuilding dependencies.
4. Run replay checks, rebuild all architectures, repackage, re-run emulator validation, and re-verify:
   ```sh
   python3 scripts/check-patch.py
   python3 scripts/manage.py build --arch all
   python3 scripts/manage.py package --arch all
   python3 scripts/test-device.py --target 127.0.0.1:5555 --arch arm64
   python3 scripts/verify-release.py --require-tests
   ```

## Integrity rules

- Do not commit `.work/`, `dist/`, or `artifacts/`.
- Preserve zero symlinks and zero hardlinks across packaged archives (`verify-release.py` enforces this for all `arm64`, `armv7a`, and `x86_64` tarballs).
- Keep English and Simplified Chinese documentation synchronized when behavior, dependency versions, or pinned checksums change.
