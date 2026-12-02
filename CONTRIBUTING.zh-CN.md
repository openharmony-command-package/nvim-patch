# 贡献与维护说明

[English](CONTRIBUTING.md) | 简体中文

使用说明见 [README.zh-CN.md](README.zh-CN.md)，源码准备、依赖编译、交叉编译、OCP 暂存与验证流程见 [构建指南](docs/BUILD.zh-CN.md)。

## 仓库目录结构

| 路径 | 内容 |
| --- | --- |
| `manifest.json` | 固定的上游 Neovim 标签/提交、16 个依赖归档 URL/SHA-256 与 OHOS SDK 校验值 |
| `patches/` | 可重放补丁 `neovim-ohos-0.12.7.patch`、`libuv-ohos-1.52.1.patch` 及各自 `.sha256` 文件 |
| `runtime/` | `/system/bin/sh` 包装入口（`nvim`、`install-ohos.sh`） |
| `scripts/` | `ohos-cc.py`、`cc-*` 包装器、`manage.py`、`check-patch.py`、`test-device.py`、`verify-release.py` |
| `docs/` | 中英文构建/验证文档以及 `docs/test-results/` 下的机器可读报告 |
| `.work/`、`dist/`、`artifacts/` | 本地依赖下载、编译缓存、OCP 暂存目录与发布包，已由 Git 忽略 |

## 更新补丁流程

1. 运行 `python3 scripts/manage.py prepare` 检查干净的上游 Neovim 检出、应用 [patches/neovim-ohos-0.12.7.patch](patches/neovim-ohos-0.12.7.patch) 并核验依赖源码包。
2. 如需调整 Neovim 补丁：
   - 在 `.work/upstream/neovim/` 中修改源码。
   - 重新导出补丁与 SHA-256 校验文件：
     ```sh
     git -C .work/upstream/neovim diff --binary > patches/neovim-ohos-0.12.7.patch
     (cd patches && shasum -a 256 neovim-ohos-0.12.7.patch > neovim-ohos-0.12.7.patch.sha256)
     ```
3. 如需调整 `libuv` 补丁，请基于干净解压的 `libuv-1.52.1` 重新导出 [patches/libuv-ohos-1.52.1.patch](patches/libuv-ohos-1.52.1.patch) 与 `.sha256`，并在重编前清理 `.work/deps/<arch>/.deps-ready`。
4. 执行干净重放检查、全架构重编、打包、模拟器测试与校验：
   ```sh
   python3 scripts/check-patch.py
   python3 scripts/manage.py build --arch all
   python3 scripts/manage.py package --arch all
   python3 scripts/test-device.py --target 127.0.0.1:5555 --arch arm64
   python3 scripts/verify-release.py --require-tests
   ```

## 规范要求

- 严禁将 `.work/`、`dist/`、`artifacts/` 提交到 Git。
- 保持所有架构发布包内零符号链接、零硬链接。
- 若修改构建行为、依赖版本或验证结果，请同步更新中英文文档。
