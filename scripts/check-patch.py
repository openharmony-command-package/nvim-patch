#!/usr/bin/env python3
"""Verify that neovim and libuv patches apply cleanly to pinned upstream sources."""
import json
import subprocess
import tempfile
from pathlib import Path
import manage

manage.source_check()
with tempfile.TemporaryDirectory(
    prefix="patch-check-", dir=manage.ROOT / ".work"
) as tmp:
    tmp_path = Path(tmp)
    worktree = tmp_path / "neovim"
    subprocess.run(
        [
            "git",
            "-C",
            manage.SOURCE,
            "worktree",
            "add",
            "--detach",
            worktree,
            manage.LOCK["upstream"]["commit"],
        ],
        check=True,
    )
    try:
        subprocess.run(["git", "-C", worktree, "apply", "--check", manage.PATCH], check=True)
        subprocess.run(["git", "-C", worktree, "apply", manage.PATCH], check=True)
        assert (
            subprocess.check_output(["git", "-C", worktree, "diff", "--binary"])
            == manage.PATCH.read_bytes()
        )

        # Also validate libuv patch on a fresh extraction of the pinned tarball
        uv_tar = manage.download_dep("libuv")
        uv_dir = manage.extract_single_root(uv_tar, tmp_path / "libuv")
        subprocess.run(["git", "-C", uv_dir, "init", "-q"], check=True)
        subprocess.run(["git", "-C", uv_dir, "add", "-A"], check=True)
        subprocess.run(
            [
                "git",
                "-C",
                uv_dir,
                "-c",
                "commit.gpgsign=false",
                "-c",
                "user.name=check",
                "-c",
                "user.email=check@local",
                "commit",
                "-q",
                "-m",
                "base",
            ],
            check=True,
        )
        subprocess.run(["git", "-C", uv_dir, "apply", "--check", manage.LIBUV_PATCH], check=True)
        subprocess.run(["git", "-C", uv_dir, "apply", manage.LIBUV_PATCH], check=True)
        assert (
            subprocess.check_output(["git", "-C", uv_dir, "diff", "--binary"])
            == manage.LIBUV_PATCH.read_bytes()
        )

        # Also validate LuaJIT patch on a fresh extraction of the pinned tarball
        lj_tar = manage.download_dep("luajit")
        lj_dir = manage.extract_single_root(lj_tar, tmp_path / "luajit")
        subprocess.run(["git", "-C", lj_dir, "init", "-q"], check=True)
        subprocess.run(["git", "-C", lj_dir, "add", "-A"], check=True)
        subprocess.run(
            [
                "git",
                "-C",
                lj_dir,
                "-c",
                "commit.gpgsign=false",
                "-c",
                "user.name=check",
                "-c",
                "user.email=check@local",
                "commit",
                "-q",
                "-m",
                "base",
            ],
            check=True,
        )
        subprocess.run(["git", "-C", lj_dir, "apply", "--check", manage.LUAJIT_PATCH], check=True)
        subprocess.run(["git", "-C", lj_dir, "apply", manage.LUAJIT_PATCH], check=True)
        assert (
            subprocess.check_output(["git", "-C", lj_dir, "diff", "--binary"])
            == manage.LUAJIT_PATCH.read_bytes()
        )

        report = dict(
            status="passed",
            upstream=manage.LOCK["upstream"],
            patch_sha256=manage.digest(manage.PATCH),
            libuv_patch_sha256=manage.digest(manage.LIBUV_PATCH),
            luajit_patch_sha256=manage.digest(manage.LUAJIT_PATCH),
            scope="clean detached neovim checkout, fresh libuv tarball, and fresh luajit tarball; git apply --check and exact applied diff",
        )
        (manage.ROOT / "docs/test-results/patch-application.json").write_text(
            json.dumps(report, indent=2) + "\n"
        )
        print(json.dumps(report, indent=2))
    finally:
        subprocess.run(
            ["git", "-C", manage.SOURCE, "worktree", "remove", "--force", worktree],
            check=True,
        )
manage.source_check()
