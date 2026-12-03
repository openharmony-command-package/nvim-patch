# Neovim OHOS Patch

English | [简体中文](README.zh-CN.md)

Reusable patches, build scripts, self-contained wrappers, and validation evidence for running **Neovim 0.12.7** out of the box on OpenHarmony (`arm64`, `armv7a`, and `x86_64`). Upstream commit, all 16 pinned dependency archives, and OpenHarmony SDK checksums are recorded in [manifest.json](manifest.json).

## What this repository adds

- **Neovim OpenHarmony patch (`patches/neovim-ohos-0.12.7.patch`)**:
  - `src/nvim/option.c`: Defaults `'shell'` to `/system/bin/sh` when `__OHOS__` is defined and `$SHELL` is unset, and includes `/data/local/tmp` in default `'backupskip'`.
  - `src/nvim/os/unix_defs.h`: Adds `/data/local/tmp` right after `$TMPDIR` in `TEMP_DIR_NAMES`.
  - `src/nvim/CMakeLists.txt`, `src/nvim/lua/treesitter.c`, `runtime/lua/vim/treesitter/{language,health}.lua`: Optionally links `libtreesitter-parsers.a` statically (`NVIM_STATIC_TS_PARSERS`), pre-registering all 7 builtin grammars and reporting `<builtin>` in `vim._ts_builtin_languages()` and `:checkhealth vim.treesitter`.
- **LuaJIT OpenHarmony JITFORT patch (`patches/luajit-ohos-fbb36bb.patch`)**:
  - `src/lj_mcode.c`: Brackets executable `mmap`/`mprotect` transitions with `PRCTL_SET_JITFORT` (`0x6a6974`) under `__OHOS__`.
  - `src/lj_err.c`: Sets `ERR_FRAME_JIT_OFS_REGISTER = ERR_FRAME_JIT_OFS_FDE` under `__OHOS__` so LLVM `libunwind` registers JIT FDE tables cleanly without CIE warnings and unwinds `pcall(error, ...)` inside traces.
  - `src/lib_jit.c`: Runs `lj_ohos_jit_supported()` in `jit_init()` to enable JIT automatically in permitted application/terminal contexts while falling back cleanly to interpreter mode in restricted shells (`u:r:sh:s0`).
- **libuv OpenHarmony patch (`patches/libuv-ohos-1.52.1.patch`)**:
  - `src/unix/linux.c`: Disables `io_uring` (`uv__use_io_uring() == 0`) under `__OHOS__` to prevent seccomp `SIGSYS` / `EPERM` crashes in HarmonyOS sandboxes (e.g., syscall 425).
  - `src/unix/core.c`: Guards against `NULL` `pw_name`/`pw_dir`/`pw_shell` pointers in `uv__getpwuid_r()`, falls back to `/data/local/tmp` when `uv_os_homedir()` encounters empty `pw_dir`, and sets `uv_os_tmpdir()` fallback to `/data/local/tmp` on `__OHOS__`.
- **Lua execution across all 3 ABIs**:
  - `arm64` and `x86_64`: Built with LuaJIT (`fbb36bb`) + `luajit-ohos-fbb36bb.patch` (`JIT=auto`: active via `PRCTL_SET_JITFORT` in permitted app/child contexts, interpreter fallback otherwise) and `-DCOMPILE_LUA=OFF`.
  - `armv7a`: Built with Lua `5.1.5` (`-DPREFER_LUA=ON`) and vendored `bit` module.
- **Static tree-sitter parsers & relocatable runtime (zero `.so` files)**:
  - Statically links all 7 bundled tree-sitter grammars (`c`, `lua`, `vim`, `vimdoc`, `query`, `markdown`, `markdown_inline`) into `libexec/nvim.bin` (zero `.so` files packaged, zero `dlopen()` required for bundled parsers), alongside compiled `share/terminfo` and complete `share/nvim/runtime`.
  - Relocatable `/system/bin/sh` wrapper (`bin/nvim`, using `readlink -f`) automatically configures writable `HOME`, `TMPDIR`, `VIMRUNTIME`, `TERMINFO`, `TERM`, and `XDG_{CONFIG,DATA,STATE,CACHE}_HOME`.

| Target | Toolchain triple | OCP ABI | Lua engine | OHOS dynamic linker |
| --- | --- | --- | --- | --- |
| `arm64` | `aarch64-linux-ohos` | `arm64-v8a` | `luajit` (`JIT=auto`) | `/lib/ld-musl-aarch64.so.1` |
| `armv7a` | `arm-linux-ohos` | `armeabi-v7a` | `lua51` (`Lua 5.1.5`) | `/lib/ld-musl-arm.so.1` |
| `x86_64` | `x86_64-linux-ohos` | `x86_64` | `luajit` (`JIT=auto`) | `/lib/ld-musl-x86_64.so.1` |

Generated `.work/` and `dist/` outputs are excluded from Git.

## Quick start on OpenHarmony

### With OCP

`ocp` unpacks the Bottle into the OCP Cellar and runs `ocp-sign` on `libexec/nvim.bin` automatically (no `.so` parser files to sign):

```sh
eval "$(/data/service/hnp/bin/ocp shellenv)"
ocp install core/nvim
nvim
```

### Standalone archive

Extract `nvim-0.12.7-openharmony-<arch>.tar.gz` and launch via `install-ohos.sh`, which self-signs `libexec/nvim.bin` when `BINARY_SIGN_TOOL` / `binary-sign-tool` is available:

```sh
sh nvim-0.12.7-openharmony-arm64/install-ohos.sh --version
```

## Build, documentation, and provenance

- **Build & packaging guide**: [docs/BUILD.md](docs/BUILD.md)
- **Validation report**: [docs/VALIDATION.md](docs/VALIDATION.md) and [docs/test-results/verification.json](docs/test-results/verification.json)
- **Contributing**: [CONTRIBUTING.md](CONTRIBUTING.md)
- **Third-party notices**: [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md)
