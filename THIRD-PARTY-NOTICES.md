# Third-Party Notices

This repository contains patches, build and packaging scripts, runtime wrappers, documentation, and validation evidence for running **Neovim 0.12.7** on OpenHarmony.

## Repository additions

- **Original adaptation scripts, patches, wrappers, and documentation**: Maintained under the MIT License ([LICENSE-MIT](LICENSE-MIT)).

## Bundled upstream components

All upstream versions, URLs, and SHA-256 digests are pinned in [manifest.json](manifest.json):

- **Neovim (`0.12.7`)**: Upstream repository <https://github.com/neovim/neovim.git>, tag `v0.12.7` (`commit: 96097f57c767ade032da024a1be55686e8c4badd`). Licensed under the Apache License 2.0, with portions originally contributed under the Vim License. Redistributed packages preserve `LICENSE-NEOVIM`.
- **libuv (`1.52.1`)**: MIT License, patched via [patches/libuv-ohos-1.52.1.patch](patches/libuv-ohos-1.52.1.patch).
- **LuaJIT (`fbb36bb`)** (`arm64` / `x86_64`) and **Lua (`5.1.5`)** (`armv7a`): MIT License.
- **unibilium (`2.1.2`)**: GNU Lesser General Public License v3 or later (`LGPL-3.0+`), statically linked into `libexec/nvim.bin`.
- **luv (`1.52.1-0`)**: Apache License 2.0.
- **lpeg (`1.1.0`)**: MIT License.
- **lua-compat-5.3 (`0.13`)**: MIT License.
- **utf8proc (`2.11.3`)**: MIT License plus Unicode data license.
- **tree-sitter (`0.26.13`)**: MIT License.
- **Bundled tree-sitter grammar shared libraries (`lib/nvim/parser/*.so`)**:
  - `tree-sitter-c` (`0.24.1`): MIT License
  - `tree-sitter-lua` (`0.5.0`): MIT License
  - `tree-sitter-vim` (`0.8.1`): MIT License
  - `tree-sitter-markdown` (`0.5.3`, providing `markdown.so` and `markdown_inline.so`): MIT License
  - `tree-sitter-query` (`0.8.0`): Apache License 2.0
  - `tree-sitter-vimdoc` (`4.1.0`): Apache License 2.0
- **GNU ncurses (`6.5`)**: Used on host to compile the bundled `share/terminfo` subset under the MIT/X11-style ncurses license.

## External build and validation tools (not redistributed)

- **OpenHarmony Native SDK (`26.0.0.105` / API 26)**: External cross-compilation SDK referenced via `OHOS_NDK_HOME` and pinned by `sdk.metadata_sha256` in [manifest.json](manifest.json). Not redistributed.
- **`binary-sign-tool` / `ocp-sign`**: OpenHarmony ELF64 self-signing tools used on-device (for both `libexec/nvim.bin` and `lib/nvim/parser/*.so`) and during emulator validation; not bundled inside `nvim` archives.

Local validation results do not imply endorsement by any upstream or third-party project listed above.
