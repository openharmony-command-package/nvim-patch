#!/usr/bin/env python3
"""Verify packaged release archives, ELF headers (nvim + parsers), and optional device test reports."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import manage


def find_llvm_readelf():
    """Locate llvm-readelf from env, Homebrew LLVM, PATH, or OHOS SDK."""
    host_llvm = os.environ.get("OHOS_HOST_LLVM")
    if host_llvm:
        candidate = Path(host_llvm) / "bin/llvm-readelf"
        if candidate.is_file():
            return candidate
    homebrew = Path("/opt/homebrew/opt/llvm/bin/llvm-readelf")
    if homebrew.is_file():
        return homebrew
    from_path = shutil.which("llvm-readelf")
    if from_path:
        return Path(from_path)
    return manage.sdk_root() / "llvm/bin/llvm-readelf"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--require-tests", action="store_true")
    args = p.parse_args()

    r = manage.ROOT
    manage.source_check()
    manage.sdk_root()
    llvm_readelf = find_llvm_readelf()

    expected = {
        "arm64": (2, 183, "/lib/ld-musl-aarch64.so.1"),
        "armv7a": (1, 40, "/lib/ld-musl-arm.so.1"),
        "x86_64": (2, 62, "/lib/ld-musl-x86_64.so.1"),
    }
    expected_parsers = {
        "c.so",
        "lua.so",
        "markdown.so",
        "markdown_inline.so",
        "query.so",
        "vim.so",
        "vimdoc.so",
    }

    results = []
    for arch in manage.TARGETS:
        name = f"nvim-{manage.VERSION}-openharmony-{arch}"
        prefix = r / ".work/products" / name
        archive = r / "dist" / f"{name}.tar.gz"
        record = json.loads((prefix / "BUILD-INFO.json").read_text())
        binary = prefix / "libexec/nvim.bin"

        assert record["upstream"] == manage.LOCK["upstream"]
        assert record["patch_sha256"] == manage.digest(manage.PATCH)
        assert record["libuv_patch_sha256"] == manage.digest(manage.LIBUV_PATCH)
        assert record["luajit_patch_sha256"] == manage.digest(manage.LUAJIT_PATCH)
        assert record["binary_sha256"] == manage.digest(binary)
        assert (
            (r / "dist" / (archive.name + ".sha256")).read_text().split()[0]
            == manage.digest(archive)
        )

        with tarfile.open(archive) as tf:
            for member in tf.getmembers():
                assert not member.issym(), f"symlink forbidden: {member.name}"
                assert not member.islnk(), f"hardlink forbidden: {member.name}"
                if member.isfile():
                    local = prefix / Path(member.name).relative_to(name)
                    assert (
                        hashlib.sha256(tf.extractfile(member).read()).hexdigest()
                        == manage.digest(local)
                    ), member.name

        assert (prefix / "bin/nvim").read_bytes().startswith(b"#!/system/bin/sh\n")

        cls, machine, loader = expected[arch]
        header = binary.read_bytes()[:64]
        assert header[:4] == b"\x7fELF" and header[4] == cls and header[5] == 1
        assert int.from_bytes(header[18:20], "little") == machine
        if arch == "armv7a":
            assert not (int.from_bytes(header[36:40], "little") & 0x400)

        elf = subprocess.check_output(
            [str(llvm_readelf), "-l", "-d", "--version-info", str(binary)],
            text=True,
        )
        assert loader in elf
        assert "Name: GLIBC_" not in elf
        for forbidden in ("libuv.so", "libluajit", "liblua.so", "libunibilium", "libutf8proc", "libtree-sitter", "libluv"):
            assert forbidden not in elf, f"unexpected dynamic dep {forbidden} in {arch}"

        parser_dir = prefix / "lib/nvim/parser"
        found_parsers = {p.name for p in parser_dir.glob("*.so")}
        assert found_parsers == expected_parsers, found_parsers
        for so in sorted(parser_dir.glob("*.so")):
            shdr = so.read_bytes()[:64]
            assert shdr[:4] == b"\x7fELF" and shdr[4] == cls and shdr[5] == 1
            assert int.from_bytes(shdr[18:20], "little") == machine
            assert record["parser_sha256"][so.name] == manage.digest(so)

        if args.require_tests and arch == "arm64":
            report_path = r / "docs/test-results/arm64-emulator.json"
            log_path = r / "docs/test-results/arm64-emulator.log"
            report = json.loads(report_path.read_text())
            assert report["status"] == "passed"
            assert report["archive_sha256"] == manage.digest(archive)
            assert report["patch_sha256"] == manage.digest(manage.PATCH)
            assert report["libuv_patch_sha256"] == manage.digest(manage.LIBUV_PATCH)
            assert report["luajit_patch_sha256"] == manage.digest(manage.LUAJIT_PATCH)
            assert report["binary_sha256"] == manage.digest(binary)
            assert report["log_sha256"] == manage.digest(log_path)

        results.append(
            dict(
                arch=arch,
                lua_engine=record["lua_engine"],
                status="passed",
                binary_sha256=manage.digest(binary),
                archive_sha256=manage.digest(archive),
            )
        )

    out = dict(
        status="passed",
        upstream=manage.LOCK["upstream"],
        patch_sha256=manage.digest(manage.PATCH),
        libuv_patch_sha256=manage.digest(manage.LIBUV_PATCH),
        luajit_patch_sha256=manage.digest(manage.LUAJIT_PATCH),
        targets=results,
        native_tests_required=args.require_tests,
    )
    (r / "docs/test-results/verification.json").write_text(
        json.dumps(out, indent=2) + "\n"
    )
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
