# 验证报告

[English](VALIDATION.md) | 简体中文

## 固定基线信息

- **Neovim**：`0.12.7`（标签 `v0.12.7`，提交 `96097f57c767ade032da024a1be55686e8c4badd`）
- **Neovim 补丁**：[patches/neovim-ohos-0.12.7.patch](../patches/neovim-ohos-0.12.7.patch)（`sha256: 540a3831ec1efcb97be064f39c122c0249a873cf762e50c14840cd78ac0fa900`）
- **libuv 补丁（`1.52.1`）**：[patches/libuv-ohos-1.52.1.patch](../patches/libuv-ohos-1.52.1.patch)（`sha256: 98d3cdfee83565ef0a0c0678a004fa3176019bddb1d31b5c71c3890eec450a9a`）
- **LuaJIT 补丁（`fbb36bb`）**：[patches/luajit-ohos-fbb36bb.patch](../patches/luajit-ohos-fbb36bb.patch)（`sha256: b203ba5c69fec3d89dff49dace038aa17484ad6c35b116cae83a4fbc8f3345d3`）
- **OpenHarmony Native SDK**：`26.0.0.105` / API 26（`metadata_sha256: 3dbc4a06ffd3b1be6b45c3c346a7900ca42f8a81a5b0454dc7f5cc1e5a9509a8`）

## 验证矩阵

| 目标架构 | Lua 引擎 | 干净补丁重放 | 静态 ELF 与 7 个解析器 `.so` 校验 | 独立包模拟器实测（`127.0.0.1:5555`，API 26） | 商用真机（`HAD-W32`，HNP 宿主） |
| --- | --- | --- | --- | --- | --- |
| `arm64`（`arm64-v8a`） | `luajit`（`JIT=auto`） | [通过](test-results/patch-application.json) | [通过](test-results/verification.json) | [通过](test-results/arm64-emulator.json)（[日志](test-results/arm64-emulator.log)） | 通过（`jit=true`，trace 展开与 7 个 `.so` 解析器） |
| `armv7a`（`armeabi-v7a`） | `lua51`（`Lua 5.1.5`） | [通过](test-results/patch-application.json) | [通过](test-results/verification.json) | 未上机执行（已校验主程序与 7 个 `.so` 归档） | 未上机执行 |
| `x86_64`（`x86_64`） | `luajit`（`JIT=auto`） | [通过](test-results/patch-application.json) | [通过](test-results/verification.json) | 未上机执行（已校验主程序与 7 个 `.so` 归档） | 未上机执行 |

## 产物校验值

详见 [verification.json](test-results/verification.json)：

| 架构 | Lua 引擎 | `libexec/nvim.bin` SHA-256 | 发布归档 SHA-256 |
| --- | --- | --- | --- |
| `arm64` | `luajit` | `1478933d89da90faf03c03425e4ed2218b4fc1697ac8853464639987f0a418e7` | `c9cc9b623a215f4bcf8c160d632bf0fd4087a73f415e13d61d7a1eeabef75878` |
| `armv7a` | `lua51` | `0e145721e83688bda635cf19688b68cad2d25b99a8de452bc0c8a8d927368182` | `3d4c7f68c1ee6ddc99f00812d48fbe902eb221d9d0d4c19faa545b8a762e424c` |
| `x86_64` | `luajit` | `e549f8afb09e503ded26c00c5dca61a70d6dcf8232318ab61eccb82690a2183c` | `336b1a6e75871db292ae1462f0bf8c3ce08b0e6b3cb3dc20a64f9d7e90f25845` |

## 运行覆盖与真机边界说明

- **DevEco ARM64 API 26 模拟器（`127.0.0.1:5555`）**：
  - **独立包验证（`arm64-emulator.log`）**：包含自签名 `libexec/nvim.bin` 与 7 个 `lib/nvim/parser/*.so`（`c`、`lua`、`vim`、`vimdoc`、`query`、`markdown`、`markdown_inline`）。在不可写 `HOME=/root` 与未设置 `SHELL` 条件下，验证了 `NVIM v0.12.7`、`LuaJIT 2.1.1774638290` 在 `u:r:sh:s0` 中平滑退回解释器模式（`jit.status() == false`，无崩溃）、`vim.o.shell == "/system/bin/sh"`、`vim.uv` 的 `os_homedir()`/`os_tmpdir()`/`new_timer()`（无 `io_uring` 崩溃）、`vim.fn.system()`、`vim.str_utfindex()`（`utf8proc`）、`vim.lpeg.match()`、UTF-8 文本编辑写入（`鸿蒙NVIM`），以及通过 `vim.api.nvim_get_runtime_file('parser/*.so', true)` 与 `vim.treesitter.get_string_parser()` 调用全部 7 个动态 `.so` tree-sitter 解析器。
- **商用 2in1 真机（`3QC0124B25000500`、`HAD-W32`、`HarmonyOS 7.0.0.130`、`HongMeng Kernel 1.13.0` / API 26）**：
  - **已签名 HNP 宿主执行（`com.richerfu.ocp`，`u:r:debug_hap:s0`）**：将对齐上游的 `libexec/nvim.bin` 与 7 个 `lib/nvim/parser/*.so` 打包进已签名 HAP 的 HNP 目录（`/data/service/hnp/...`，由 `hap-sign-tool` 统一签名）后，实测通过：`NVIM_OK jit=true sum=5000050000 trace=true pcall_err=ok found=7 ts=7`（`CASE_E_nvim_rc=0`），确认 LuaJIT JIT 编译执行、trace 内 `pcall(error, ...)` 栈展开（无 `libunwind` CIE 告警）、`uv_dlopen()` 加载全部 7 个 HAP 签名 `lib/nvim/parser/*.so` 解析器、`vim.uv`、`utf8proc` 与 `lpeg` 全部正常工作。
  - **可写目录 `dlopen()` 与 Cellar/调试 shell 边界**：商用真机 `u:r:debug_hap:s0` 出厂默认配置下，从应用可写目录 `cache/`（未签名或板端 `binary-sign-tool -selfSign 1`）或 `files/`（板端 `binary-sign-tool -selfSign 1`）加载 `.so` 时，`dlopen()` / `uv_dlopen()` 均返回 `Permission denied`（`dyn_ok=false`），仅随 HAP 签名的 HNP 内置 `.so` 可成功 `dlopen()`（`dlopen_OK`）；此外在非应用市场扩展开关关闭时（`binarySourceControlStatus: 1`），`code_protect/BSS` 仍会拦截 `files/` 目录下带 `FLAG_SELF_SIGN` 的 Cellar 独立二进制执行（`Operation not permitted`，`os error 1`），`hdc shell` 运行在 `u:r:sh:s0`（`Permission denied`，`rc=126`）。`armv7a` 与 `x86_64` 已完成 ELF 与 7 个 `.so` 归档静态校验，未在真机硬件执行。
