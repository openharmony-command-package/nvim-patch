# Build and Package Neovim for OpenHarmony

English | [简体中文](BUILD.zh-CN.md) | [Usage](../README.md)

## Prerequisites

- **OpenHarmony Native SDK (`26.0.0.105` / API 26)**: Verified against `sdk.metadata_sha256` (`3dbc4a06ffd3b1be6b45c3c346a7900ca42f8a81a5b0454dc7f5cc1e5a9509a8`) in [manifest.json](../manifest.json). Set `OHOS_NDK_HOME` if DevEco Studio is installed elsewhere.
- **Host Neovim & LuaJIT tools**: Host `nvim` (`/opt/homebrew/bin/nvim`, used via `NVIM_HOST_PRG` to generate helptags), host `luajit` (`/opt/homebrew/bin/luajit`, used via `LUA_PRG` / `LUA_GEN_PRG`), and `pkg-config --cflags luajit` for building host `nlua0.so`.
- **Host LLVM & build tools**: CMake, Ninja, LLVM (`llvm-ar`, `llvm-ranlib`, `llvm-readelf`, defaulting to `/opt/homebrew/opt/llvm`), Python 3.11+, Git, `make`, and `/usr/bin/diff`.
- **Network access**: Needed on the first run to clone `neovim` and download the 16 pinned source tarballs listed in [manifest.json](../manifest.json).

## Build and packaging steps

```sh
python3 scripts/manage.py prepare
python3 scripts/manage.py build --arch all
python3 scripts/manage.py package --arch all
```

To refresh only the ABI-keyed directories consumed by sibling `ocp-repo` (`../nvim-patch/.work/ocp-stage/{arm64-v8a,armeabi-v7a,x86_64}`):

```sh
python3 scripts/manage.py stage-ocp --arch all
```

`package` also populates `.work/ocp-stage/<abi>` automatically after dereferencing any symlinks and writing `dist/nvim-0.12.7-openharmony-<arch>.tar.gz`.

## Cross-compilation design notes

- **Standard host `PATH` before DevEco toolchains**: `clean_host_path()` prepends `/opt/homebrew/bin:/usr/bin:/bin` ahead of DevEco Studio's `toolchains/diff` so host Autotools (`ncurses` for host `tic`/terminfo) and CMake generators behave predictably.
- **Host code generators (`nlua0.so`, `NVIM_HOST_PRG`, `tic`)**:
  - `ensure_host_nlua0()` compiles host `.work/host-tools/lib/nlua0.so` with `-DNVIM_NLUA0` so `src/nvim/macros_defs.h` skips target `"auto/config.h"` during host generation.
  - `ensure_host_terminfo()` builds host `tic` from `ncurses-6.5` and compiles the 18 bundled `share/terminfo` terminal entries.
  - Neovim configures with `-DCOMPILE_LUA=OFF`, `-DLUA_GEN_PRG=/opt/homebrew/bin/luajit`, `-DNLUA0_HOST_PRG=...`, and `-DNVIM_HOST_PRG=/opt/homebrew/bin/nvim`.
- **Static C libraries & `-fPIC` / `iconv`**:
  - All CMake dependencies build with `-DCMAKE_POSITION_INDEPENDENT_CODE=ON` and `lpeg` adds `-fPIC` so `liblpeg.a` links cleanly into both `nvim.bin` and shared module targets.
  - The CMake toolchain adds `${sdk}/sysroot/usr` to `CMAKE_FIND_ROOT_PATH` alongside `-DICONV_INCLUDE_DIR=${sdk}/sysroot/usr/include` so `FindIconv.cmake` picks up OHOS musl `<iconv.h>`.
- **Lua engine selection per target ABI**:
  - `arm64` and `x86_64`: Applies [patches/luajit-ohos-fbb36bb.patch](../patches/luajit-ohos-fbb36bb.patch) and cross-compiles static LuaJIT with `TARGET_CC=cc-<arch>` and `-DPREFER_LUA=OFF` (no `-DLUAJIT_DISABLE_JIT`; uses `PRCTL_SET_JITFORT` `0x6a6974` with automatic startup W^X probe fallback).
  - `armv7a`: Cross-compiles static Lua `5.1.5` (`liblua.a`) and sets `-DPREFER_LUA=ON`.
- **Static bundled tree-sitter parsers (zero `.so` files)**: Compiles `c`, `lua`, `vim`, `vimdoc`, `query`, `markdown`, and `markdown_inline` sources with `-fPIC -c`, performs a per-parser relocatable merge via NDK `ld.lld -r`, localizes internal globals with `llvm-objcopy --keep-global-symbol=tree_sitter_<lang>`, archives all 7 objects into `libtreesitter-parsers.a`, and links them statically into `libexec/nvim.bin` via `-DTREESITTER_PARSERS_LIBRARY=...` (`NVIM_STATIC_TS_PARSERS`). No `.so` parser files are emitted or packaged.

## Verification commands

```sh
python3 scripts/manage.py check
python3 scripts/check-patch.py
python3 scripts/test-device.py --target 127.0.0.1:5555 --arch arm64
python3 scripts/verify-release.py --require-tests
```
