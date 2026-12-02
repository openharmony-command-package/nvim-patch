# Validation Report

English | [简体中文](VALIDATION.zh-CN.md)

## Pinned baseline

- **Neovim**: `0.12.7` (tag `v0.12.7`, commit `96097f57c767ade032da024a1be55686e8c4badd`)
- **Neovim patch**: [patches/neovim-ohos-0.12.7.patch](../patches/neovim-ohos-0.12.7.patch) (`sha256: 540a3831ec1efcb97be064f39c122c0249a873cf762e50c14840cd78ac0fa900`)
- **libuv patch (`1.52.1`)**: [patches/libuv-ohos-1.52.1.patch](../patches/libuv-ohos-1.52.1.patch) (`sha256: 98d3cdfee83565ef0a0c0678a004fa3176019bddb1d31b5c71c3890eec450a9a`)
- **OpenHarmony Native SDK**: `26.0.0.105` / API 26 (`metadata_sha256: 3dbc4a06ffd3b1be6b45c3c346a7900ca42f8a81a5b0454dc7f5cc1e5a9509a8`)

## Verification matrix

| Architecture | Lua engine | Patch replay & source check | Static `llvm-readelf` (bin + 7 parsers) | Standalone emulator test (`127.0.0.1:5555`, API 26) | OCP Cellar e2e test (`core/nvim`, `127.0.0.1:5555`) |
| --- | --- | --- | --- | --- | --- |
| `arm64` (`arm64-v8a`) | `luajit` (`JIT=off`) | [Passed](test-results/patch-application.json) | [Passed](test-results/verification.json) | [Passed](test-results/arm64-emulator.json) ([log](test-results/arm64-emulator.log)) | Passed |
| `armv7a` (`armeabi-v7a`) | `lua51` (`Lua 5.1.5`) | [Passed](test-results/patch-application.json) | [Passed](test-results/verification.json) | Not run on device (bin + `.so` ELF/archive verified) | Bottle built & verified (not executed on device) |
| `x86_64` (`x86_64`) | `luajit` (`JIT=off`) | [Passed](test-results/patch-application.json) | [Passed](test-results/verification.json) | Not run on device (bin + `.so` ELF/archive verified) | Bottle built & verified (not executed on device) |

## Verified artifact checksums

Recorded in [verification.json](test-results/verification.json):

| Arch | Lua engine | `libexec/nvim.bin` SHA-256 | Release Archive SHA-256 |
| --- | --- | --- | --- |
| `arm64` | `luajit` | `c2d2be2c46d35ab31f514f38295b0d590e0a98011b13d2a3d1aa7a5ae482066c` | `2a0c5778a8210a18455b47a7764d864c26210ef7e9d58243df18a07c6e8760b2` |
| `armv7a` | `lua51` | `47d483ca05e3cb926aca482d5ccd47b193078225577f48537f2b3318d779e79f` | `abada7acb06c6b8fefe95c4285e312130da01ca0e79b956d465dcd0abffd92a7` |
| `x86_64` | `luajit` | `b2b34f32fcb8ab5fa93b0ff1889253b2d09d0602dee3d141f347a7cb925cd00b` | `a9b6ff1118dcac4a816d1a65c4ab9a3beadb2ccc1f999c65ccd7e7f7a904a8d0` |

## Runtime scope and device boundaries

- **DevEco ARM64 API 26 Emulator (`127.0.0.1:5555`)**:
  - **Standalone archive (`arm64-emulator.log`)**: Under unwritable `HOME=/root` and unset `SHELL`, verified `NVIM v0.12.7`, `LuaJIT 2.1.1774638290` with `jit.status() == false`, `vim.o.shell == "/system/bin/sh"`, `vim.uv` `os_homedir()`/`os_tmpdir()`/`new_timer()` without `io_uring` crashes, `vim.fn.system()`, `vim.str_utfindex()` (`utf8proc`), `vim.lpeg.match()`, UTF-8 file editing/writing (`鸿蒙NVIM`), and `dlopen()` + parsing across all 7 self-signed tree-sitter parsers (`c`, `lua`, `vim`, `vimdoc`, `query`, `markdown`, `markdown_inline`).
  - **OCP Cellar e2e (`core/nvim`)**: Verified `ocp install core/nvim`, automatic `ocp-sign` `.codesign` signing across all 8 ELF64 files (`libexec/nvim.bin` + 7 `lib/nvim/parser/*.so` verified individually via `ocp-sign --check`), zero-config launch under `eval "$(ocp shellenv)"`, full Lua + `libuv` + `lpeg` + 7 tree-sitter parser checks, and clean `ocp uninstall core/nvim`.
- **Commercial 2in1 real device (`3QC0124B25000500`, `HAD-W32`, HarmonyOS `7.0.0.130` / API 26)**:
  - `hdc shell` runs in `u:r:sh:s0` and blocks executing self-signed ELF64 binaries in `/data/local/tmp` (`Permission denied`, `rc=126`). No `nvim` binaries or `.so` parsers were executed on `HAD-W32`; commercial-device execution requires an authorized OCP or terminal host application domain.
