# 验证报告

[English](VALIDATION.md) | 简体中文

## 固定基线信息

- **Neovim**：`0.12.7`（标签 `v0.12.7`，提交 `96097f57c767ade032da024a1be55686e8c4badd`）
- **Neovim 补丁**：[patches/neovim-ohos-0.12.7.patch](../patches/neovim-ohos-0.12.7.patch)（`sha256: 3b4c8ae21b9a8c3d6f80307f7c278f9fadca5c951890e958ee459104c27bae11`）
- **libuv 补丁（`1.52.1`）**：[patches/libuv-ohos-1.52.1.patch](../patches/libuv-ohos-1.52.1.patch)（`sha256: 98d3cdfee83565ef0a0c0678a004fa3176019bddb1d31b5c71c3890eec450a9a`）
- **LuaJIT 补丁（`fbb36bb`）**：[patches/luajit-ohos-fbb36bb.patch](../patches/luajit-ohos-fbb36bb.patch)（`sha256: b203ba5c69fec3d89dff49dace038aa17484ad6c35b116cae83a4fbc8f3345d3`）
- **OpenHarmony Native SDK**：`26.0.0.105` / API 26（`metadata_sha256: 3dbc4a06ffd3b1be6b45c3c346a7900ca42f8a81a5b0454dc7f5cc1e5a9509a8`）

## 验证矩阵

| 目标架构 | Lua 引擎 | 干净补丁重放 | 静态 ELF 与零 `.so` 校验 | 独立包模拟器实测（`127.0.0.1:5555`，API 26） | 商用真机（`HAD-W32`，HNP 宿主） |
| --- | --- | --- | --- | --- | --- |
| `arm64`（`arm64-v8a`） | `luajit`（`JIT=auto`） | [通过](test-results/patch-application.json) | [通过](test-results/verification.json) | [通过](test-results/arm64-emulator.json)（[日志](test-results/arm64-emulator.log)） | 通过（`jit=true`，trace 展开与 7 个静态解析器） |
| `armv7a`（`armeabi-v7a`） | `lua51`（`Lua 5.1.5`） | [通过](test-results/patch-application.json) | [通过](test-results/verification.json) | 未上机执行（已校验主程序与零 `.so` 归档） | 未上机执行 |
| `x86_64`（`x86_64`） | `luajit`（`JIT=auto`） | [通过](test-results/patch-application.json) | [通过](test-results/verification.json) | 未上机执行（已校验主程序与零 `.so` 归档） | 未上机执行 |

## 产物校验值

详见 [verification.json](test-results/verification.json)：

| 架构 | Lua 引擎 | `libexec/nvim.bin` SHA-256 | 发布归档 SHA-256 |
| --- | --- | --- | --- |
| `arm64` | `luajit` | `f4408e2232abd7ccd7c05a2ca7627cf6de773c2aebd712e221dfe43daae95497` | `477b9975e648b73b5d2f14cb4b4a5d0d2214c72f5702ecb11f4d92c7ca53c177` |
| `armv7a` | `lua51` | `74deb1e2fc508b94caa2941d3021e718e0910d481cb397933c68a250db88f813` | `17427463e9ecf64611afcd41e7f6ba1f6a5d1114699ba162abada684d050a384` |
| `x86_64` | `luajit` | `dbfd7a754188f3f65191324065d3e86ee5f501ed63e70579bd000d86732e7614` | `e46055e89583f08c9e2e1c9b307117f2dc6a996a85af2e8a00b3d69e6f84e497` |

## 运行覆盖与真机边界说明

- **DevEco ARM64 API 26 模拟器（`127.0.0.1:5555`）**：
  - **独立包验证（`arm64-emulator.log`）**：包内零 `.so` 文件。在不可写 `HOME=/root` 与未设置 `SHELL` 条件下，验证了 `NVIM v0.12.7`、`LuaJIT 2.1.1774638290` 在 `u:r:sh:s0` 中平滑退回解释器模式（`jit.status() == false`，无崩溃）、`vim.o.shell == "/system/bin/sh"`、`vim.uv` 的 `os_homedir()`/`os_tmpdir()`/`new_timer()`（无 `io_uring` 崩溃）、`vim.fn.system()`、`vim.str_utfindex()`（`utf8proc`）、`vim.lpeg.match()`、UTF-8 文本编辑写入（`鸿蒙NVIM`），以及通过 `vim._ts_builtin_languages()` 与 `vim.treesitter.get_string_parser()` 调用全部 7 个静态内置 tree-sitter 解析器（`c`、`lua`、`vim`、`vimdoc`、`query`、`markdown`、`markdown_inline`）。
- **商用 2in1 真机（`3QC0124B25000500`、`HAD-W32`、`HarmonyOS 7.0.0.130`、`HongMeng Kernel 1.13.0` / API 26）**：
  - **已签名 HNP 宿主执行（`com.richerfu.ocp`，`u:r:debug_hap:s0`）**：打包进已签名 HAP 的 HNP 目录（`/data/service/hnp/...`，零 `.so` 文件）后，实测直接启动 `libexec/nvim.bin`（`nvim_bin_rc=0`）与通过 `/system/bin/sh bin/nvim` 包装脚本启动（`nvim_sh_rc=0`）均通过：`NVIM_REAL_DEVICE_OK jit=true sum=5000050000 trace=true pcall_err=ok ts=7`、`NVIM_SH_WRAPPER jit=true`，确认 JIT 编译执行与 trace 内 `pcall(error, ...)` 栈展开正常（无 `libunwind` CIE 告警），且 `vim.uv`、`utf8proc`、`lpeg` 及全部 7 个静态 tree-sitter 解析器全部正常工作。
  - **Cellar 与调试 shell 边界**：出厂默认关闭非应用市场扩展程序开关时（`binarySourceControlStatus: 1`），`code_protect/BSS` 仍会拦截 `files/` 目录下带 `FLAG_SELF_SIGN` 自签名标签的 Cellar 独立二进制执行（`Operation not permitted`，`os error 1`）；`hdc shell` 运行在 `u:r:sh:s0`（`Permission denied`，`rc=126`）。`armv7a` 与 `x86_64` 已完成 ELF 与零 `.so` 归档静态校验，未在真机硬件执行。
