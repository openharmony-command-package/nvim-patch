# 验证报告

[English](VALIDATION.md) | 简体中文

## 固定基线信息

- **Neovim**：`0.12.7`（标签 `v0.12.7`，提交 `96097f57c767ade032da024a1be55686e8c4badd`）
- **Neovim 补丁**：[patches/neovim-ohos-0.12.7.patch](../patches/neovim-ohos-0.12.7.patch)（`sha256: 540a3831ec1efcb97be064f39c122c0249a873cf762e50c14840cd78ac0fa900`）
- **libuv 补丁（`1.52.1`）**：[patches/libuv-ohos-1.52.1.patch](../patches/libuv-ohos-1.52.1.patch)（`sha256: 98d3cdfee83565ef0a0c0678a004fa3176019bddb1d31b5c71c3890eec450a9a`）
- **OpenHarmony Native SDK**：`26.0.0.105` / API 26（`metadata_sha256: 3dbc4a06ffd3b1be6b45c3c346a7900ca42f8a81a5b0454dc7f5cc1e5a9509a8`）

## 验证矩阵

| 目标架构 | Lua 引擎 | 干净补丁重放 | 静态 ELF 校验（主程序 + 7 解析器） | 独立包模拟器实测（`127.0.0.1:5555`，API 26） | OCP Cellar 端到端测试（`core/nvim`） |
| --- | --- | --- | --- | --- | --- |
| `arm64`（`arm64-v8a`） | `luajit`（JIT 禁用） | [通过](test-results/patch-application.json) | [通过](test-results/verification.json) | [通过](test-results/arm64-emulator.json)（[日志](test-results/arm64-emulator.log)） | 通过 |
| `armv7a`（`armeabi-v7a`） | `lua51`（`Lua 5.1.5`） | [通过](test-results/patch-application.json) | [通过](test-results/verification.json) | 未上机执行（仅验证 ELF 与归档） | Bottle 已构建校验（未上机执行） |
| `x86_64`（`x86_64`） | `luajit`（JIT 禁用） | [通过](test-results/patch-application.json) | [通过](test-results/verification.json) | 未上机执行（仅验证 ELF 与归档） | Bottle 已构建校验（未上机执行） |

## 产物校验值

详见 [verification.json](test-results/verification.json)：

| 架构 | Lua 引擎 | `libexec/nvim.bin` SHA-256 | 发布归档 SHA-256 |
| --- | --- | --- | --- |
| `arm64` | `luajit` | `c2d2be2c46d35ab31f514f38295b0d590e0a98011b13d2a3d1aa7a5ae482066c` | `2a0c5778a8210a18455b47a7764d864c26210ef7e9d58243df18a07c6e8760b2` |
| `armv7a` | `lua51` | `47d483ca05e3cb926aca482d5ccd47b193078225577f48537f2b3318d779e79f` | `abada7acb06c6b8fefe95c4285e312130da01ca0e79b956d465dcd0abffd92a7` |
| `x86_64` | `luajit` | `b2b34f32fcb8ab5fa93b0ff1889253b2d09d0602dee3d141f347a7cb925cd00b` | `a9b6ff1118dcac4a816d1a65c4ab9a3beadb2ccc1f999c65ccd7e7f7a904a8d0` |

## 运行覆盖与真机边界说明

- **DevEco ARM64 API 26 模拟器（`127.0.0.1:5555`）**：
  - **独立包验证（`arm64-emulator.log`）**：在不可写 `HOME=/root` 与未设置 `SHELL` 条件下，验证了 `NVIM v0.12.7`、`LuaJIT 2.1.1774638290`（`jit.status() == false`）、`vim.o.shell == "/system/bin/sh"`、`vim.uv` 的 `os_homedir()`/`os_tmpdir()`/`new_timer()`（无 `io_uring` 崩溃）、`vim.fn.system()`、`vim.str_utfindex()`（`utf8proc`）、`vim.lpeg.match()`、UTF-8 文本编辑写入（`鸿蒙NVIM`），以及全部 7 个自签名 tree-sitter `.so` 解析器（`c`、`lua`、`vim`、`vimdoc`、`query`、`markdown`、`markdown_inline`）的 `dlopen()` 加载与解析。
  - **OCP Cellar 端到端验证（`core/nvim`）**：验证了 `ocp install core/nvim`、`ocp-sign` 对全部 8 个 ELF64 文件（`libexec/nvim.bin` 与 7 个 `.so` 解析器）的递归自签名与 `ocp-sign --check`、仅靠 `eval "$(ocp shellenv)"` 在精简环境零配置运行上述全部 Lua / `libuv` / tree-sitter 校验，以及干净 `ocp uninstall core/nvim`。
- **商用 2in1 真机（`3QC0124B25000500`、`HAD-W32`、HarmonyOS `7.0.0.130` / API 26）**：
  - 真机 `hdc shell` 处于 `u:r:sh:s0` 域，阻止直接执行 `/data/local/tmp` 下的自签名 ELF64 文件（`Permission denied`，`rc=126`）。本次未在 `HAD-W32` 真机直接运行 Neovim 或加载其 `.so` 解析器，商用真机需在已授权的 OCP 或终端宿主应用运行域中使用。
