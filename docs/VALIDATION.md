# Validation Report

English | [简体中文](VALIDATION.zh-CN.md)

## Pinned baseline

- **Neovim**: `0.12.7` (tag `v0.12.7`, commit `96097f57c767ade032da024a1be55686e8c4badd`)
- **Neovim patch**: [patches/neovim-ohos-0.12.7.patch](../patches/neovim-ohos-0.12.7.patch) (`sha256: 540a3831ec1efcb97be064f39c122c0249a873cf762e50c14840cd78ac0fa900`)
- **libuv patch (`1.52.1`)**: [patches/libuv-ohos-1.52.1.patch](../patches/libuv-ohos-1.52.1.patch) (`sha256: 98d3cdfee83565ef0a0c0678a004fa3176019bddb1d31b5c71c3890eec450a9a`)
- **LuaJIT patch (`fbb36bb`)**: [patches/luajit-ohos-fbb36bb.patch](../patches/luajit-ohos-fbb36bb.patch) (`sha256: b203ba5c69fec3d89dff49dace038aa17484ad6c35b116cae83a4fbc8f3345d3`)
- **OpenHarmony Native SDK**: `26.0.0.105` / API 26 (`metadata_sha256: 3dbc4a06ffd3b1be6b45c3c346a7900ca42f8a81a5b0454dc7f5cc1e5a9509a8`)

## Verification matrix

| Architecture | Lua engine | Patch replay & source check | Static ELF & 7 parser `.so` check | Standalone emulator test (`127.0.0.1:5555`, API 26) | Real device (`HAD-W32`, HNP host) |
| --- | --- | --- | --- | --- | --- |
| `arm64` (`arm64-v8a`) | `luajit` (`JIT=auto`) | [Passed](test-results/patch-application.json) | [Passed](test-results/verification.json) | [Passed](test-results/arm64-emulator.json) ([log](test-results/arm64-emulator.log)) | Passed (`jit=true`, trace+unwind+7 `.so` parsers) |
| `armv7a` (`armeabi-v7a`) | `lua51` (`Lua 5.1.5`) | [Passed](test-results/patch-application.json) | [Passed](test-results/verification.json) | Not run on device (bin & 7 `.so` archive verified) | Not run on device |
| `x86_64` (`x86_64`) | `luajit` (`JIT=auto`) | [Passed](test-results/patch-application.json) | [Passed](test-results/verification.json) | Not run on device (bin & 7 `.so` archive verified) | Not run on device |

## Verified artifact checksums

Recorded in [verification.json](test-results/verification.json):

| Arch | Lua engine | `libexec/nvim.bin` SHA-256 | Release Archive SHA-256 |
| --- | --- | --- | --- |
| `arm64` | `luajit` | `1478933d89da90faf03c03425e4ed2218b4fc1697ac8853464639987f0a418e7` | `c9cc9b623a215f4bcf8c160d632bf0fd4087a73f415e13d61d7a1eeabef75878` |
| `armv7a` | `lua51` | `0e145721e83688bda635cf19688b68cad2d25b99a8de452bc0c8a8d927368182` | `3d4c7f68c1ee6ddc99f00812d48fbe902eb221d9d0d4c19faa545b8a762e424c` |
| `x86_64` | `luajit` | `e549f8afb09e503ded26c00c5dca61a70d6dcf8232318ab61eccb82690a2183c` | `336b1a6e75871db292ae1462f0bf8c3ce08b0e6b3cb3dc20a64f9d7e90f25845` |

## Runtime scope and device boundaries

- **DevEco ARM64 API 26 Emulator (`127.0.0.1:5555`)**:
  - **Standalone archive (`arm64-emulator.log`)**: Includes `libexec/nvim.bin` and 7 `lib/nvim/parser/*.so` shared libraries (`c`, `lua`, `vim`, `vimdoc`, `query`, `markdown`, `markdown_inline`) self-signed for execution. Under unwritable `HOME=/root` and unset `SHELL`, verified `NVIM v0.12.7`, `LuaJIT 2.1.1774638290` falling back cleanly to `jit.status() == false` in `u:r:sh:s0` without crashing, `vim.o.shell == "/system/bin/sh"`, `vim.uv` `os_homedir()`/`os_tmpdir()`/`new_timer()` without `io_uring` crashes, `vim.fn.system()`, `vim.str_utfindex()` (`utf8proc`), `vim.lpeg.match()`, UTF-8 file editing/writing (`鸿蒙NVIM`), and all 7 tree-sitter `.so` parsers discovered via `vim.api.nvim_get_runtime_file('parser/*.so', true)` and executed via `vim.treesitter.get_string_parser()`.
- **Commercial 2in1 real device (`3QC0124B25000500`, `HAD-W32`, `HarmonyOS 7.0.0.130`, `HongMeng Kernel 1.13.0` / API 26)**:
  - **Authorized HNP host execution (`com.richerfu.ocp`, `u:r:debug_hap:s0`)**: When bundled inside the signed HAP's HNP directory (`/data/service/hnp/...`, signed alongside the HAP by `hap-sign-tool`), verified upstream-aligned `libexec/nvim.bin` + 7 `lib/nvim/parser/*.so` (`CASE_E_nvim_rc=0`): `NVIM_OK jit=true sum=5000050000 trace=true pcall_err=ok found=7 ts=7`, confirming LuaJIT JIT execution, `pcall(error, ...)` unwinding inside traces without `libunwind` CIE warnings, `uv_dlopen()` loading all 7 HAP-signed `lib/nvim/parser/*.so` grammars, `vim.uv`, `utf8proc`, and `lpeg`.
  - **Writable-dir `dlopen()` & unbundled Cellar/shell boundaries**: On commercial `HAD-W32` (`u:r:debug_hap:s0`, stock settings), loading `.so` files from app writable `cache/` (unsigned or on-device `binary-sign-tool -selfSign 1`) or `files/` (on-device `binary-sign-tool -selfSign 1`) fails `dlopen()` / `uv_dlopen()` with `Permission denied` (`dyn_ok=false`), whereas HNP-bundled HAP-signed `.so` libraries load cleanly (`dlopen_OK`). Stock commercial settings (`binarySourceControlStatus: 1`, non-AppGallery extension toggle off) also block executing adhoc `FLAG_SELF_SIGN` Cellar ELF64 binaries inside app `files/` (`Operation not permitted`, `os error 1`), and `hdc shell` runs in `u:r:sh:s0` (`Permission denied`, `rc=126`). `armv7a` and `x86_64` packages passed static ELF and 7-parser-`.so` verification but were not executed on hardware.
