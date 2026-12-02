# Neovim OpenHarmony 适配仓库

[English](README.md) | 简体中文

用于将 **Neovim 0.12.7** 开箱即用移植到 OpenHarmony（`arm64`、`armv7a`、`x86_64`）的补丁、跨平台构建脚本、自适应包装入口与验证证据仓库。上游提交、全部 16 个依赖包校验值及 OpenHarmony SDK 基线均固定在 [manifest.json](manifest.json)。

## 适配内容概览

- **Neovim OpenHarmony 补丁（`patches/neovim-ohos-0.12.7.patch`）**：
  - `src/nvim/option.c`：在 `__OHOS__` 下未设置 `$SHELL` 时默认使用 `/system/bin/sh`，并将 `/data/local/tmp` 加入默认 `'backupskip'`。
  - `src/nvim/os/unix_defs.h`：在 `TEMP_DIR_NAMES` 中紧随 `$TMPDIR` 加入 `/data/local/tmp`。
- **libuv OpenHarmony 补丁（`patches/libuv-ohos-1.52.1.patch`）**：
  - `src/unix/linux.c`：在 `__OHOS__` 下禁用 `io_uring`（`uv__use_io_uring()` 返回 `0`），防止鸿蒙 seccomp 策略拦截 syscall 425（`io_uring_setup`）导致崩溃。
  - `src/unix/core.c`：在 `uv__getpwuid_r()` 中防护 `NULL` `pw_*` 指针；在 `pw_dir` 为空时使 `uv_os_homedir()` 回退到 `/data/local/tmp`；设置 `uv_os_tmpdir()` 默认回退目录为 `/data/local/tmp`。
- **三架构兼容 Lua 引擎策略**：
  - `arm64` 与 `x86_64`：使用关闭 JIT 编译器的 LuaJIT（`-DLUAJIT_DISABLE_JIT`，纯解释器模式避免 W^X 内存限制问题），并配合 `-DCOMPILE_LUA=OFF`。
  - `armv7a`：使用 Lua `5.1.5`（`-DPREFER_LUA=ON`）与内置 `bit` 模块。
- **内置 tree-sitter 解析器与开箱即用封装**：
  - 随包提供 7 个交叉编译的 tree-sitter 解析器动态库（`c.so`、`lua.so`、`vim.so`、`vimdoc.so`、`query.so`、`markdown.so`、`markdown_inline.so`）、编译好的 `share/terminfo` 及完整 `share/nvim/runtime`。
  - 入口包装脚本 `bin/nvim` 基于 `/system/bin/sh` 与 `readlink -f` 自动配置可写 `HOME`、`TMPDIR`、`VIMRUNTIME`、`TERMINFO`、`TERM` 以及 `XDG_{CONFIG,DATA,STATE,CACHE}_HOME`。

| 目标架构 | 编译器三元组 | OCP ABI | Lua 引擎 | OpenHarmony 动态链接器 |
| --- | --- | --- | --- | --- |
| `arm64` | `aarch64-linux-ohos` | `arm64-v8a` | `luajit`（关闭 JIT） | `/lib/ld-musl-aarch64.so.1` |
| `armv7a` | `arm-linux-ohos` | `armeabi-v7a` | `lua51`（`Lua 5.1.5`） | `/lib/ld-musl-arm.so.1` |
| `x86_64` | `x86_64-linux-ohos` | `x86_64` | `luajit`（关闭 JIT） | `/lib/ld-musl-x86_64.so.1` |

本地构建缓存 `.work/` 与输出包 `dist/` 由 `.gitignore` 忽略。

## 在 OpenHarmony 上快速使用

### 通过 OCP 安装

`ocp` 将 Bottle 解包到 Cellar 后会自动递归调用 `ocp-sign`，同时为 `libexec/nvim.bin` 及 `lib/nvim/parser/*.so` 全部 7 个动态库添加 `.codesign` 自签名：

```sh
eval "$(/data/service/hnp/bin/ocp shellenv)"
ocp install core/nvim
nvim
```

### 独立解压运行

解压 `nvim-0.12.7-openharmony-<arch>.tar.gz` 后通过 `install-ohos.sh` 启动（在检测到 `BINARY_SIGN_TOOL` 或 `binary-sign-tool` 时会对主程序与全部 `.so` 解析器自动自签名）：

```sh
sh nvim-0.12.7-openharmony-arm64/install-ohos.sh --version
```

## 构建、验证与说明文档

- **构建与打包指南**：[docs/BUILD.zh-CN.md](docs/BUILD.zh-CN.md)
- **验证报告**：[docs/VALIDATION.zh-CN.md](docs/VALIDATION.zh-CN.md) 及 [docs/test-results/verification.json](docs/test-results/verification.json)
- **维护与贡献**：[CONTRIBUTING.zh-CN.md](CONTRIBUTING.zh-CN.md)
- **第三方许可说明**：[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md)
