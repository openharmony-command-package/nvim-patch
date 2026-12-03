# Validation Report

English | [简体中文](VALIDATION.zh-CN.md)

## Pinned baseline

- **Neovim**: `0.12.7` (tag `v0.12.7`, commit `96097f57c767ade032da024a1be55686e8c4badd`)
- **Neovim patch**: [patches/neovim-ohos-0.12.7.patch](../patches/neovim-ohos-0.12.7.patch) (`sha256: 3b4c8ae21b9a8c3d6f80307f7c278f9fadca5c951890e958ee459104c27bae11`)
- **libuv patch (`1.52.1`)**: [patches/libuv-ohos-1.52.1.patch](../patches/libuv-ohos-1.52.1.patch) (`sha256: 98d3cdfee83565ef0a0c0678a004fa3176019bddb1d31b5c71c3890eec450a9a`)
- **LuaJIT patch (`fbb36bb`)**: [patches/luajit-ohos-fbb36bb.patch](../patches/luajit-ohos-fbb36bb.patch) (`sha256: b203ba5c69fec3d89dff49dace038aa17484ad6c35b116cae83a4fbc8f3345d3`)
- **OpenHarmony Native SDK**: `26.0.0.105` / API 26 (`metadata_sha256: 3dbc4a06ffd3b1be6b45c3c346a7900ca42f8a81a5b0454dc7f5cc1e5a9509a8`)

## Verification matrix

| Architecture | Lua engine | Patch replay & source check | Static ELF & zero-`.so` check | Standalone emulator test (`127.0.0.1:5555`, API 26) | Real device (`HAD-W32`, HNP host) |
| --- | --- | --- | --- | --- | --- |
| `arm64` (`arm64-v8a`) | `luajit` (`JIT=auto`) | [Passed](test-results/patch-application.json) | [Passed](test-results/verification.json) | [Passed](test-results/arm64-emulator.json) ([log](test-results/arm64-emulator.log)) | Passed (`jit=true`, trace+unwind+7 parsers) |
| `armv7a` (`armeabi-v7a`) | `lua51` (`Lua 5.1.5`) | [Passed](test-results/patch-application.json) | [Passed](test-results/verification.json) | Not run on device (bin & zero-`.so` archive verified) | Not run on device |
| `x86_64` (`x86_64`) | `luajit` (`JIT=auto`) | [Passed](test-results/patch-application.json) | [Passed](test-results/verification.json) | Not run on device (bin & zero-`.so` archive verified) | Not run on device |

## Verified artifact checksums

Recorded in [verification.json](test-results/verification.json):

| Arch | Lua engine | `libexec/nvim.bin` SHA-256 | Release Archive SHA-256 |
| --- | --- | --- | --- |
| `arm64` | `luajit` | `f4408e2232abd7ccd7c05a2ca7627cf6de773c2aebd712e221dfe43daae95497` | `477b9975e648b73b5d2f14cb4b4a5d0d2214c72f5702ecb11f4d92c7ca53c177` |
| `armv7a` | `lua51` | `74deb1e2fc508b94caa2941d3021e718e0910d481cb397933c68a250db88f813` | `17427463e9ecf64611afcd41e7f6ba1f6a5d1114699ba162abada684d050a384` |
| `x86_64` | `luajit` | `dbfd7a754188f3f65191324065d3e86ee5f501ed63e70579bd000d86732e7614` | `e46055e89583f08c9e2e1c9b307117f2dc6a996a85af2e8a00b3d69e6f84e497` |

## Runtime scope and device boundaries

- **DevEco ARM64 API 26 Emulator (`127.0.0.1:5555`)**:
  - **Standalone archive (`arm64-emulator.log`)**: Zero `.so` files in package. Under unwritable `HOME=/root` and unset `SHELL`, verified `NVIM v0.12.7`, `LuaJIT 2.1.1774638290` falling back cleanly to `jit.status() == false` in `u:r:sh:s0` without crashing, `vim.o.shell == "/system/bin/sh"`, `vim.uv` `os_homedir()`/`os_tmpdir()`/`new_timer()` without `io_uring` crashes, `vim.fn.system()`, `vim.str_utfindex()` (`utf8proc`), `vim.lpeg.match()`, UTF-8 file editing/writing (`鸿蒙NVIM`), and all 7 statically linked tree-sitter parsers via `vim._ts_builtin_languages()` + `vim.treesitter.get_string_parser()` (`c`, `lua`, `vim`, `vimdoc`, `query`, `markdown`, `markdown_inline`).
- **Commercial 2in1 real device (`3QC0124B25000500`, `HAD-W32`, `HarmonyOS 7.0.0.130`, `HongMeng Kernel 1.13.0` / API 26)**:
  - **Authorized HNP host execution (`com.richerfu.ocp`, `u:r:debug_hap:s0`)**: When bundled inside the signed HAP's HNP directory (`/data/service/hnp/...`, zero `.so` files), verified BOTH direct `libexec/nvim.bin` (`nvim_bin_rc=0`) and `/system/bin/sh bin/nvim` wrapper (`nvim_sh_rc=0`): `NVIM_REAL_DEVICE_OK jit=true sum=5000050000 trace=true pcall_err=ok ts=7`, `NVIM_SH_WRAPPER jit=true`, compiled trace execution, `pcall(error, ...)` unwinding inside a trace without `libunwind` CIE warnings, `vim.uv`, `utf8proc`, `lpeg`, and all 7 static tree-sitter parsers.
  - **Unbundled Cellar / shell boundaries**: On stock commercial settings (`binarySourceControlStatus: 1`, non-AppGallery extension toggle off), `code_protect/BSS` blocks executing adhoc `FLAG_SELF_SIGN` Cellar ELF64 binaries inside app `files/` (`Operation not permitted`, `os error 1`), and `hdc shell` runs in `u:r:sh:s0` (`Permission denied`, `rc=126`). `armv7a` and `x86_64` packages passed static ELF and zero-`.so` verification but were not executed on hardware.
