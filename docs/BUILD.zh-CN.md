# OpenHarmony 版 Neovim 构建与打包指南

[English](BUILD.md) | 简体中文 | [使用说明](../README.zh-CN.md)

## 环境准备

- **OpenHarmony Native SDK（`26.0.0.105` / API 26）**：按 [manifest.json](../manifest.json) 中 `sdk.metadata_sha256`（`3dbc4a06ffd3b1be6b45c3c346a7900ca42f8a81a5b0454dc7f5cc1e5a9509a8`）校验，可通过 `OHOS_NDK_HOME` 自定义路径。
- **宿主机 Neovim 与 LuaJIT 工具**：宿主机 `nvim`（`/opt/homebrew/bin/nvim`，供 `NVIM_HOST_PRG` 生成帮助索引）、宿主机 `luajit`（`/opt/homebrew/bin/luajit`，用于 `LUA_PRG` / `LUA_GEN_PRG`）以及 `pkg-config --cflags luajit`（用于编译宿主机 `nlua0.so`）。
- **宿主机 LLVM 与构建工具**：CMake、Ninja、Homebrew LLVM（`llvm-ar`、`llvm-ranlib`、`llvm-readelf`，默认 `/opt/homebrew/opt/llvm`）、Python 3.11+、Git、`make` 与 `/usr/bin/diff`。
- **网络访问**：首次 `prepare` 与 `build` 需克隆 `neovim` 并下载 [manifest.json](../manifest.json) 中锁定的 16 个依赖归档。

## 构建与打包步骤

```sh
python3 scripts/manage.py prepare
python3 scripts/manage.py build --arch all
python3 scripts/manage.py package --arch all
```

若仅需刷新供同级 `ocp-repo` 配方使用的 ABI 暂存目录（`.work/ocp-stage/{arm64-v8a,armeabi-v7a,x86_64}`）：

```sh
python3 scripts/manage.py stage-ocp --arch all
```

`package` 会自动展开符号链接、更新 `.work/ocp-stage/<abi>`，并输出 `dist/nvim-0.12.7-openharmony-<arch>.tar.gz` 与 `.sha256`。

## 交叉编译关键实现说明

- **宿主机 `PATH` 隔离**：`clean_host_path()` 将 `/opt/homebrew/bin:/usr/bin:/bin` 置于 DevEco 工具链之前，避免 `toolchains/diff` 影响宿主机 `ncurses` 配置。
- **宿主机代码生成工具（`nlua0.so`、`NVIM_HOST_PRG`、`tic`）**：
  - `ensure_host_nlua0()` 编译宿主机 `.work/host-tools/lib/nlua0.so` 时传入 `-DNVIM_NLUA0`，使 `src/nvim/macros_defs.h` 跳过目标端 `"auto/config.h"`。
  - `ensure_host_terminfo()` 编译宿主机 `tic` 并将 18 项常用 `share/terminfo` 定义编入产物。
  - CMake 传入 `-DCOMPILE_LUA=OFF`、`-DLUA_GEN_PRG=/opt/homebrew/bin/luajit`、`-DNLUA0_HOST_PRG=...` 与 `-DNVIM_HOST_PRG=/opt/homebrew/bin/nvim`。
- **静态库 `-fPIC` 与 `iconv`**：
  - CMake 依赖统一开启 `-DCMAKE_POSITION_INDEPENDENT_CODE=ON`，`lpeg` 额外指定 `-fPIC`，防止 `liblpeg.a` 重定位失败。
  - CMake 工具链将 `${sdk}/sysroot/usr` 加入 `CMAKE_FIND_ROOT_PATH` 并显式传入 `-DICONV_INCLUDE_DIR=${sdk}/sysroot/usr/include`，使 `FindIconv.cmake` 命中 OHOS musl `<iconv.h>`。
- **按架构选择 Lua 引擎**：
  - `arm64` 与 `x86_64`：打入 [patches/luajit-ohos-fbb36bb.patch](../patches/luajit-ohos-fbb36bb.patch)，使用 `TARGET_CC=cc-<arch>` 编译静态 LuaJIT 并在 Neovim 中设置 `-DPREFER_LUA=OFF`（不禁用 JIT，运行时基于 `PRCTL_SET_JITFORT` `0x6a6974` 自动探测并按需回退解释器）。
  - `armv7a`：编译静态 Lua `5.1.5`（`liblua.a`），并在 Neovim 中设置 `-DPREFER_LUA=ON`。
- **静态编译内置 tree-sitter 解析器（零 `.so` 文件）**：以 `-fPIC -c` 编译 `c`、`lua`、`vim`、`vimdoc`、`query`、`markdown`、`markdown_inline` 全部源文件，使用 NDK `ld.lld -r` 按语法合并目标文件后通过 `llvm-objcopy --keep-global-symbol=tree_sitter_<lang>` 本地化内部符号，归档为 `libtreesitter-parsers.a` 并经 `-DTREESITTER_PARSERS_LIBRARY=...`（`NVIM_STATIC_TS_PARSERS`）静态链接进 `libexec/nvim.bin`。发布产物中不包含任何 `.so` 文件。

## 校验与测试命令

```sh
python3 scripts/manage.py check
python3 scripts/check-patch.py
python3 scripts/test-device.py --target 127.0.0.1:5555 --arch arm64
python3 scripts/verify-release.py --require-tests
```
