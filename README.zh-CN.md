# Neovim OpenHarmony 适配仓库

[English](README.md) | 简体中文

用于将 **Neovim 0.12.7** 开箱即用移植到 OpenHarmony（`arm64`、`armv7a`、`x86_64`）的补丁、跨平台构建脚本、自适应包装入口与验证证据仓库。上游提交、全部 16 个依赖包校验值及 OpenHarmony SDK 基线均固定在 [manifest.json](manifest.json)。

## 适配内容概览

- **Neovim OpenHarmony 补丁（`patches/neovim-ohos-0.12.7.patch`）**：
  - `src/nvim/option.c`：在 `__OHOS__` 下未设置 `$SHELL` 时默认使用 `/system/bin/sh`，并将 `/data/local/tmp` 加入默认 `'backupskip'`。
  - `src/nvim/os/unix_defs.h`：在 `TEMP_DIR_NAMES` 中紧随 `$TMPDIR` 加入 `/data/local/tmp`。
- **LuaJIT OpenHarmony JITFORT 补丁（`patches/luajit-ohos-fbb36bb.patch`）**：
  - `src/lj_mcode.c`：在 `__OHOS__` 下使用 `PRCTL_SET_JITFORT`（`0x6a6974`）包裹可执行内存的 `mmap`/`mprotect` 转换。
  - `src/lj_err.c`：在 `__OHOS__` 下令 `ERR_FRAME_JIT_OFS_REGISTER = ERR_FRAME_JIT_OFS_FDE`，使 LLVM `libunwind` 正确注册 JIT FDE 表，消除 CIE 告警并支持 trace 内 `pcall(error, ...)` 栈展开。
  - `src/lib_jit.c`：`jit_init()` 启动时执行 `lj_ohos_jit_supported()` 自检，在允许 JITFORT 的应用与终端子进程域中自动开启 JIT，在受限 shell（如 `u:r:sh:s0`）自动退回纯解释器模式而不崩溃。
- **libuv OpenHarmony 补丁（`patches/libuv-ohos-1.52.1.patch`）**：
  - `src/unix/linux.c`：在 `__OHOS__` 下禁用 `io_uring`（`uv__use_io_uring()` 返回 `0`），防止鸿蒙 seccomp 策略拦截 syscall 425（`io_uring_setup`）导致崩溃。
  - `src/unix/core.c`：在 `uv__getpwuid_r()` 中防护 `NULL` `pw_*` 指针；在 `pw_dir` 为空时使 `uv_os_homedir()` 回退到 `/data/local/tmp`；设置 `uv_os_tmpdir()` 默认回退目录为 `/data/local/tmp`。
- **三架构 Lua 引擎策略**：
  - `arm64` 与 `x86_64`：基于 `luajit-ohos-fbb36bb.patch` 编译静态 LuaJIT（`JIT=auto`，允许 JITFORT 的环境自动开启 JIT，受限环境自动退回解释器），配合 `-DCOMPILE_LUA=OFF`。
  - `armv7a`：使用 Lua `5.1.5`（`-DPREFER_LUA=ON`）与内置 `bit` 模块。
- **对齐上游的 tree-sitter `.so` 解析器与开箱即用封装**：
  - 与上游 Neovim 保持一致，将 7 个内置 tree-sitter 语法解析器（`c`、`lua`、`vim`、`vimdoc`、`query`、`markdown`、`markdown_inline`）编译打包为 `lib/nvim/parser/*.so`，并附带 `share/terminfo` 与完整 `share/nvim/runtime`。
  - 入口包装脚本 `bin/nvim` 基于 `/system/bin/sh` 与 `readlink -f` 自动配置可写 `HOME`、`TMPDIR`、`VIMRUNTIME`、`TERMINFO`、`TERM` 以及 `XDG_{CONFIG,DATA,STATE,CACHE}_HOME`。

| 目标架构 | 编译器三元组 | OCP ABI | Lua 引擎 | OpenHarmony 动态链接器 |
| --- | --- | --- | --- | --- |
| `arm64` | `aarch64-linux-ohos` | `arm64-v8a` | `luajit`（`JIT=auto`） | `/lib/ld-musl-aarch64.so.1` |
| `armv7a` | `arm-linux-ohos` | `armeabi-v7a` | `lua51`（`Lua 5.1.5`） | `/lib/ld-musl-arm.so.1` |
| `x86_64` | `x86_64-linux-ohos` | `x86_64` | `luajit`（`JIT=auto`） | `/lib/ld-musl-x86_64.so.1` |

本地构建缓存 `.work/` 与输出包 `dist/` 由 `.gitignore` 忽略。

## 在 OpenHarmony 上快速使用

### 通过 OCP 安装

`ocp` 将 Bottle 解包到 Cellar 后会自动为 `libexec/nvim.bin` 与打包内置的 `lib/nvim/parser/*.so` 添加自签名（打包进 HAP 的 HNP 目录则由 `hap-sign-tool` 统一签名）：

```sh
eval "$(/data/service/hnp/bin/ocp shellenv)"
ocp install core/nvim
nvim
```

### 独立解压运行

解压 `nvim-0.12.7-openharmony-<arch>.tar.gz` 后通过 `install-ohos.sh` 启动（在检测到 `BINARY_SIGN_TOOL` 或 `binary-sign-tool` 时会对主程序 `libexec/nvim.bin` 与 `lib/nvim/parser/*.so` 自动自签名）：

```sh
sh nvim-0.12.7-openharmony-arm64/install-ohos.sh --version
```

## 构建、验证与说明文档

- **构建与打包指南**：[docs/BUILD.zh-CN.md](docs/BUILD.zh-CN.md)
- **验证报告**：[docs/VALIDATION.zh-CN.md](docs/VALIDATION.zh-CN.md) 及 [docs/test-results/verification.json](docs/test-results/verification.json)
- **维护与贡献**：[CONTRIBUTING.zh-CN.md](CONTRIBUTING.zh-CN.md)
- **第三方许可说明**：[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md)
