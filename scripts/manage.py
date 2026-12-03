#!/usr/bin/env python3
"""Manage upstream preparation, dependency builds, cross-compilation, and packaging for nvim-patch."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
LOCK = json.loads((ROOT / "manifest.json").read_text())
VERSION = LOCK["upstream"]["version"]
SOURCE = ROOT / ".work/upstream/neovim"
PATCH = ROOT / f"patches/neovim-ohos-{VERSION}.patch"
LIBUV_VERSION = LOCK["dependencies"]["libuv"]["version"]
LIBUV_PATCH = ROOT / f"patches/libuv-ohos-{LIBUV_VERSION}.patch"
LUAJIT_VERSION = LOCK["dependencies"]["luajit"]["version"]
LUAJIT_PATCH = ROOT / f"patches/luajit-ohos-{LUAJIT_VERSION}.patch"
STATIC_PARSERS = ("c", "lua", "markdown", "markdown_inline", "query", "vim", "vimdoc")
TARGETS = {x["name"]: x["triple"] for x in LOCK["targets"]}
ABIS = {x["name"]: x["abi"] for x in LOCK["targets"]}
LUA_ENGINES = {x["name"]: x["lua_engine"] for x in LOCK["targets"]}
CMAKE_PROCS = {
    "arm64": "aarch64",
    "armv7a": "armv7-a",
    "x86_64": "x86_64",
}

TERMINFO_NAMES = (
    "ansi",
    "dumb",
    "linux",
    "rxvt",
    "rxvt-unicode",
    "rxvt-unicode-256color",
    "screen",
    "screen-256color",
    "tmux",
    "tmux-256color",
    "vt100",
    "vt102",
    "vt220",
    "xterm",
    "xterm-color",
    "xterm-256color",
    "alacritty",
    "xterm-kitty",
)


def digest(path):
    """Compute SHA-256 hex digest of a file."""
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def clean_host_path(extra_front=()):
    """Ensure standard POSIX/Homebrew tools precede DevEco toolchains."""
    parts = [str(p) for p in extra_front] + ["/opt/homebrew/bin", "/usr/bin", "/bin", "/usr/sbin", "/sbin"]
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        if entry and entry not in parts:
            parts.append(entry)
    return os.pathsep.join(parts)


def ensure_clean_checkout(repo, url, commit, tag=None):
    """Clone or verify a pinned git checkout."""
    if not (repo / ".git").exists():
        repo.parent.mkdir(parents=True, exist_ok=True)
        cmd = ["git", "clone", "--depth", "1"]
        if tag:
            cmd += ["--branch", tag]
        cmd += [url, str(repo)]
        subprocess.run(cmd, check=True)
    head = subprocess.check_output(
        ["git", "-C", repo, "rev-parse", "HEAD"], text=True
    ).strip()
    if head != commit:
        subprocess.run(["git", "-C", repo, "fetch", "--depth", "1", "origin", commit], check=True)
        subprocess.run(["git", "-C", repo, "checkout", "--force", commit], check=True)


def source_check():
    """Assert upstream checkout and applied patch match manifest.json."""
    commit = subprocess.check_output(
        ["git", "-C", SOURCE, "rev-parse", "HEAD"], text=True
    ).strip()
    if commit != LOCK["upstream"]["commit"]:
        raise SystemExit(f"upstream neovim commit mismatch: {commit}")
    diff = subprocess.check_output(["git", "-C", SOURCE, "diff", "--binary"])
    if diff != PATCH.read_bytes():
        raise SystemExit("neovim source differs from the pinned patch")
    if subprocess.check_output(["git", "-C", SOURCE, "diff", "--cached", "--binary"]):
        raise SystemExit("neovim source has staged changes")
    if subprocess.check_output(
        ["git", "-C", SOURCE, "ls-files", "--others", "--exclude-standard"]
    ):
        raise SystemExit("neovim source has untracked files")
    if not LIBUV_PATCH.is_file():
        raise SystemExit(f"missing libuv patch: {LIBUV_PATCH}")
    if not LUAJIT_PATCH.is_file():
        raise SystemExit(f"missing luajit patch: {LUAJIT_PATCH}")


def sdk_root():
    """Locate and verify the pinned OpenHarmony NDK root."""
    sdk = Path(
        os.environ.get(
            "OHOS_NDK_HOME",
            "/Applications/DevEco-Studio.app/Contents/sdk/default/openharmony/native",
        )
    )
    if (sdk / "native").is_dir():
        sdk /= "native"
    if digest(sdk / "oh-uni-package.json") != LOCK["sdk"]["metadata_sha256"]:
        raise SystemExit("SDK metadata checksum mismatch")
    return sdk


def download_dep(name):
    """Ensure a pinned dependency tarball exists and matches SHA-256."""
    dep = LOCK["dependencies"][name]
    downloads = ROOT / ".work/downloads"
    downloads.mkdir(parents=True, exist_ok=True)
    tarball = downloads / dep["file"]
    if not tarball.exists():
        urllib.request.urlretrieve(dep["url"], tarball)
    if digest(tarball) != dep["sha256"]:
        raise SystemExit(f"{name} checksum mismatch: {digest(tarball)}")
    return tarball


def download_all_deps():
    """Verify or download every pinned dependency tarball."""
    for name in LOCK["dependencies"]:
        download_dep(name)


def prepare():
    """Prepare upstream checkout, verify/download deps, apply patch, verify state."""
    ensure_clean_checkout(
        SOURCE,
        LOCK["upstream"]["repository"],
        LOCK["upstream"]["commit"],
        LOCK["upstream"].get("tag"),
    )
    download_all_deps()
    if PATCH.exists() and not subprocess.check_output(["git", "-C", SOURCE, "diff", "--binary"]):
        subprocess.run(["git", "-C", SOURCE, "apply", "--check", PATCH], check=True)
        subprocess.run(["git", "-C", SOURCE, "apply", PATCH], check=True)
    source_check()
    print("prepare: ok")


def extract_single_root(tarball, dest):
    """Extract tarball into dest and return its single top-level directory."""
    dest = Path(dest)
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(tarball, "r:gz") as tf:
        tf.extractall(dest, filter="tar")
    entries = [p for p in dest.iterdir() if p.is_dir()]
    if len(entries) != 1:
        raise SystemExit(f"Unexpected archive layout in {tarball}: {entries}")
    return entries[0]


def ensure_host_terminfo(log_file):
    """Build host tic and compile portable terminfo database once."""
    host_prefix = ROOT / ".work/host-tools"
    terminfo_dir = host_prefix / "terminfo"
    if (terminfo_dir / "x/xterm-256color").is_file():
        return terminfo_dir

    tarball = download_dep("ncurses")
    src = extract_single_root(tarball, ROOT / ".work/build/host-ncurses-src")
    tic_bin = host_prefix / "bin/tic"
    if not tic_bin.is_file():
        bld = ROOT / ".work/build/host-ncurses-bld"
        shutil.rmtree(bld, ignore_errors=True)
        bld.mkdir(parents=True, exist_ok=True)
        env = dict(os.environ)
        env["PATH"] = clean_host_path()
        env["CC"] = "/usr/bin/clang"
        env["CXX"] = "/usr/bin/clang++"
        env["CPPFLAGS"] = "-P"
        subprocess.run(
            [
                str(src / "configure"),
                f"--prefix={host_prefix}",
                "--without-shared",
                "--with-normal",
                "--without-debug",
                "--without-ada",
                "--without-cxx-binding",
                "--without-manpages",
                "--without-tests",
                "--enable-widec",
            ],
            cwd=bld,
            env=env,
            stdout=log_file,
            stderr=subprocess.STDOUT,
            check=True,
        )
        subprocess.run(["make", "-j4", "-C", "include"], cwd=bld, env=env, stdout=log_file, stderr=subprocess.STDOUT, check=True)
        subprocess.run(["make", "-j4", "-C", "ncurses"], cwd=bld, env=env, stdout=log_file, stderr=subprocess.STDOUT, check=True)
        subprocess.run(["make", "-j4", "-C", "progs", "tic"], cwd=bld, env=env, stdout=log_file, stderr=subprocess.STDOUT, check=True)
        tic_bin.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(bld / "progs/tic", tic_bin)

    raw_ti = ROOT / ".work/build/host-terminfo-all"
    shutil.rmtree(raw_ti, ignore_errors=True)
    raw_ti.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [str(tic_bin), "-x", "-o", str(raw_ti), str(src / "misc/terminfo.src")],
        stdout=log_file,
        stderr=subprocess.STDOUT,
        check=True,
    )
    shutil.rmtree(terminfo_dir, ignore_errors=True)
    terminfo_dir.mkdir(parents=True, exist_ok=True)
    for term_name in TERMINFO_NAMES:
        bucket = term_name[0]
        src_entry = raw_ti / bucket / term_name
        if not src_entry.exists():
            hex_bucket = f"{ord(bucket):02x}"
            src_entry = raw_ti / hex_bucket / term_name
        if src_entry.exists():
            dst_entry = terminfo_dir / bucket / term_name
            dst_entry.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src_entry, dst_entry)
    return terminfo_dir


def ensure_host_nlua0(log_file):
    """Build host nlua0.so module for cross-compiling Neovim code generators."""
    out = ROOT / ".work/host-tools/lib/nlua0.so"
    if out.is_file():
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    lpeg_src = extract_single_root(download_dep("lpeg"), ROOT / ".work/build/host-lpeg")
    luajit_cflags = subprocess.check_output(
        ["pkg-config", "--cflags", "luajit"], text=True
    ).split()
    c_files = (
        [str(SOURCE / "src/nlua0.c")]
        + sorted(str(p) for p in (SOURCE / "src/mpack").glob("*.c"))
        + sorted(str(p) for p in lpeg_src.glob("*.c"))
    )
    cmd = [
        "/usr/bin/clang",
        "-O2",
        "-fPIC",
        "-shared",
        "-undefined",
        "dynamic_lookup",
        "-w",
        "-DNVIM_NLUA0",
        *luajit_cflags,
        f"-I{SOURCE / 'src'}",
        *c_files,
        "-o",
        str(out),
    ]
    subprocess.run(cmd, stdout=log_file, stderr=subprocess.STDOUT, check=True)
    return out


def write_toolchain_file(arch, sdk, dep_prefix):
    """Generate a CMake cross-compilation toolchain file for arch."""
    host_llvm = Path(os.environ.get("OHOS_HOST_LLVM", "/opt/homebrew/opt/llvm"))
    tc = ROOT / ".work/build" / arch / "ohos.toolchain.cmake"
    tc.parent.mkdir(parents=True, exist_ok=True)
    tc.write_text(
        f"""set(CMAKE_SYSTEM_NAME Linux)
set(CMAKE_SYSTEM_PROCESSOR {CMAKE_PROCS[arch]})
set(CMAKE_C_COMPILER "{ROOT / f'scripts/cc-{arch}'}")
set(CMAKE_CXX_COMPILER "{ROOT / f'scripts/cc-{arch}-cxx'}")
set(CMAKE_AR "{host_llvm / 'bin/llvm-ar'}" CACHE FILEPATH "")
set(CMAKE_RANLIB "{host_llvm / 'bin/llvm-ranlib'}" CACHE FILEPATH "")
set(CMAKE_STRIP "{sdk / 'llvm/bin/llvm-strip'}" CACHE FILEPATH "")
set(CMAKE_FIND_ROOT_PATH "{dep_prefix}" "{sdk / 'sysroot/usr'}")
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_PACKAGE ONLY)
"""
    )
    return tc


def cmake_build_install(src, bld, tc, dep_prefix, extra_args, env, jobs, log_file):
    """Configure, build, and install a CMake project using Ninja."""
    shutil.rmtree(bld, ignore_errors=True)
    bld.mkdir(parents=True, exist_ok=True)
    cfg = [
        "cmake",
        "-G",
        "Ninja",
        "-S",
        str(src),
        "-B",
        str(bld),
        f"-DCMAKE_TOOLCHAIN_FILE={tc}",
        "-DCMAKE_BUILD_TYPE=Release",
        "-DCMAKE_POSITION_INDEPENDENT_CODE=ON",
        f"-DCMAKE_INSTALL_PREFIX={dep_prefix}",
        "-DCMAKE_INSTALL_LIBDIR=lib",
        *extra_args,
    ]
    subprocess.run(cfg, env=env, stdout=log_file, stderr=subprocess.STDOUT, check=True)
    subprocess.run(["cmake", "--build", str(bld), f"-j{jobs}"], env=env, stdout=log_file, stderr=subprocess.STDOUT, check=True)
    subprocess.run(["cmake", "--install", str(bld)], env=env, stdout=log_file, stderr=subprocess.STDOUT, check=True)


def build_deps(arch, sdk, jobs, log_file):
    """Cross-compile all Neovim static libraries and tree-sitter parsers for arch."""
    dep_prefix = ROOT / ".work/deps" / arch
    marker = dep_prefix / ".deps-ready"
    tc = write_toolchain_file(arch, sdk, dep_prefix)
    if marker.is_file():
        return dep_prefix, tc

    shutil.rmtree(dep_prefix, ignore_errors=True)
    (dep_prefix / "lib").mkdir(parents=True, exist_ok=True)
    (dep_prefix / "include").mkdir(parents=True, exist_ok=True)
    tc = write_toolchain_file(arch, sdk, dep_prefix)

    host_llvm = Path(os.environ.get("OHOS_HOST_LLVM", "/opt/homebrew/opt/llvm"))
    cc = str(ROOT / f"scripts/cc-{arch}")
    env = dict(os.environ)
    env["PATH"] = clean_host_path()

    # 1. libuv (with OHOS no-io_uring + homedir/tmpdir patch)
    uv_src = extract_single_root(download_dep("libuv"), ROOT / ".work/build" / arch / "libuv-src")
    subprocess.run(["patch", "-p1", "-i", str(LIBUV_PATCH)], cwd=uv_src, env=env, stdout=log_file, stderr=subprocess.STDOUT, check=True)
    cmake_build_install(
        uv_src,
        ROOT / ".work/build" / arch / "libuv-bld",
        tc,
        dep_prefix,
        ["-DBUILD_TESTING=OFF", "-DLIBUV_BUILD_SHARED=OFF", "-DUV_LINT_W4=OFF"],
        env,
        jobs,
        log_file,
    )

    # 2. LuaJIT (arm64/x86_64 with OHOS JITFORT patch & safe fallback) or Lua 5.1.5 (armv7a)
    if LUA_ENGINES[arch] == "luajit":
        lj_src = extract_single_root(download_dep("luajit"), ROOT / ".work/build" / arch / "luajit-src")
        subprocess.run(["patch", "-p1", "-i", str(LUAJIT_PATCH)], cwd=lj_src, env=env, stdout=log_file, stderr=subprocess.STDOUT, check=True)
        lj_args = [
            "make",
            f"-j{jobs}",
            "BUILDMODE=static",
            "HOST_CC=/usr/bin/clang",
            f"TARGET_CC={cc}",
            f"STATIC_CC={cc} -fPIC",
            f"DYNAMIC_CC={cc} -fPIC",
            f"TARGET_LD={cc}",
            f"TARGET_AR={host_llvm / 'bin/llvm-ar'} rcus",
            f"TARGET_STRIP={sdk / 'llvm/bin/llvm-strip'}",
            "TARGET_SYS=Linux",
            f"PREFIX={dep_prefix}",
        ]
        subprocess.run([*lj_args, "amalg"], cwd=lj_src, env=env, stdout=log_file, stderr=subprocess.STDOUT, check=True)
        subprocess.run([*lj_args, "install"], cwd=lj_src, env=env, stdout=log_file, stderr=subprocess.STDOUT, check=True)
        lua_inc = dep_prefix / "include/luajit-2.1"
        lua_lib = dep_prefix / "lib/libluajit-5.1.a"
        luv_engine = "LuaJIT"
    else:
        lua_src = extract_single_root(download_dep("lua"), ROOT / ".work/build" / arch / "lua-src")
        subprocess.run(
            [
                "make",
                f"-j{jobs}",
                "-C",
                "src",
                f"CC={cc}",
                f"AR={host_llvm / 'bin/llvm-ar'} rcu",
                f"RANLIB={host_llvm / 'bin/llvm-ranlib'}",
                "MYCFLAGS=-O2 -fPIC -DLUA_USE_LINUX",
                "MYLIBS=",
                "liblua.a",
            ],
            cwd=lua_src,
            env=env,
            stdout=log_file,
            stderr=subprocess.STDOUT,
            check=True,
        )
        shutil.copy2(lua_src / "src/liblua.a", dep_prefix / "lib/liblua.a")
        for hdr in ("src/lua.h", "src/luaconf.h", "src/lualib.h", "src/lauxlib.h", "etc/lua.hpp"):
            shutil.copy2(lua_src / hdr, dep_prefix / "include" / Path(hdr).name)
        lua_inc = dep_prefix / "include"
        lua_lib = dep_prefix / "lib/liblua.a"
        luv_engine = "Lua"

    # 3. unibilium
    unib_src = extract_single_root(download_dep("unibilium"), ROOT / ".work/build" / arch / "unibilium-src")
    cmake_build_install(
        unib_src,
        ROOT / ".work/build" / arch / "unibilium-bld",
        tc,
        dep_prefix,
        ["-DBUILD_SHARED_LIBS=OFF"],
        env,
        jobs,
        log_file,
    )

    # 4. utf8proc
    u8_src = extract_single_root(download_dep("utf8proc"), ROOT / ".work/build" / arch / "utf8proc-src")
    cmake_build_install(
        u8_src,
        ROOT / ".work/build" / arch / "utf8proc-bld",
        tc,
        dep_prefix,
        ["-DBUILD_SHARED_LIBS=OFF", "-DUTF8PROC_INSTALL=ON"],
        env,
        jobs,
        log_file,
    )

    # 5. tree-sitter core
    ts_src = extract_single_root(download_dep("treesitter"), ROOT / ".work/build" / arch / "ts-src")
    cmake_build_install(
        ts_src,
        ROOT / ".work/build" / arch / "ts-bld",
        tc,
        dep_prefix,
        ["-DBUILD_SHARED_LIBS=OFF"],
        env,
        jobs,
        log_file,
    )

    # 6. lpeg
    lpeg_src = extract_single_root(download_dep("lpeg"), ROOT / ".work/build" / arch / "lpeg-src")
    shutil.copy2(SOURCE / "cmake.deps/cmake/LpegCMakeLists.txt", lpeg_src / "CMakeLists.txt")
    cmake_build_install(
        lpeg_src,
        ROOT / ".work/build" / arch / "lpeg-bld",
        tc,
        dep_prefix,
        ["-DBUILD_SHARED_LIBS=OFF", f"-DCMAKE_C_FLAGS=-fPIC -I{lua_inc}"],
        env,
        jobs,
        log_file,
    )

    # 7. luv (+ lua-compat-5.3)
    compat_src = extract_single_root(download_dep("lua_compat53"), ROOT / ".work/build" / arch / "lua-compat53-src")
    luv_src = extract_single_root(download_dep("luv"), ROOT / ".work/build" / arch / "luv-src")
    cmake_build_install(
        luv_src,
        ROOT / ".work/build" / arch / "luv-bld",
        tc,
        dep_prefix,
        [
            "-DLUA_BUILD_TYPE=System",
            f"-DLUA_COMPAT53_DIR={compat_src}",
            "-DWITH_SHARED_LIBUV=ON",
            "-DBUILD_STATIC_LIBS=ON",
            "-DBUILD_MODULE=OFF",
            f"-DWITH_LUA_ENGINE={luv_engine}",
            f"-DCMAKE_PREFIX_PATH={dep_prefix}",
            f"-DLIBUV_INCLUDE_DIR={dep_prefix / 'include'}",
            f"-DLIBUV_LIBRARIES={dep_prefix / 'lib/libuv.a'}",
            f"-DLUA_INCLUDE_DIR={lua_inc}",
            f"-DLUA_LIBRARIES={lua_lib}",
            f"-DCMAKE_C_FLAGS=-I{lua_inc} -I{dep_prefix / 'include'} -w",
        ],
        env,
        jobs,
        log_file,
    )

    # 8. Bundled tree-sitter parsers (statically archived, localized except entry point)
    parser_bld = ROOT / ".work/build" / arch / "ts-parsers-bld"
    shutil.rmtree(parser_bld, ignore_errors=True)
    parser_bld.mkdir(parents=True, exist_ok=True)
    parser_jobs = []
    for dep_key, lang in (
        ("treesitter_c", "c"),
        ("treesitter_lua", "lua"),
        ("treesitter_vim", "vim"),
        ("treesitter_vimdoc", "vimdoc"),
        ("treesitter_query", "query"),
    ):
        psrc = extract_single_root(download_dep(dep_key), ROOT / ".work/build" / arch / f"ts-{lang}")
        parser_jobs.append((psrc / "src", lang))

    md_src = extract_single_root(download_dep("treesitter_markdown"), ROOT / ".work/build" / arch / "ts-markdown")
    for sub, lang in (("tree-sitter-markdown", "markdown"), ("tree-sitter-markdown-inline", "markdown_inline")):
        parser_jobs.append((md_src / sub / "src", lang))

    ld_lld = str(sdk / "llvm/bin/ld.lld")
    llvm_objcopy = str(sdk / "llvm/bin/llvm-objcopy")
    merged_objs = []
    for sdir, lang in parser_jobs:
        obj_dir = parser_bld / lang
        obj_dir.mkdir(parents=True, exist_ok=True)
        c_files = sorted(sdir.glob("*.c"))
        obj_files = []
        for c_file in c_files:
            obj_file = obj_dir / f"{c_file.stem}.o"
            subprocess.run(
                [cc, "-O2", "-fPIC", "-w", f"-I{sdir}", "-c", str(c_file), "-o", str(obj_file)],
                env=env,
                stdout=log_file,
                stderr=subprocess.STDOUT,
                check=True,
            )
            obj_files.append(str(obj_file))
        merged_obj = parser_bld / f"ts_{lang}.o"
        subprocess.run(
            [ld_lld, "-r", *obj_files, "-o", str(merged_obj)],
            stdout=log_file,
            stderr=subprocess.STDOUT,
            check=True,
        )
        subprocess.run(
            [llvm_objcopy, f"--keep-global-symbol=tree_sitter_{lang}", str(merged_obj)],
            stdout=log_file,
            stderr=subprocess.STDOUT,
            check=True,
        )
        merged_objs.append(str(merged_obj))

    parsers_lib = dep_prefix / "lib/libtreesitter-parsers.a"
    parsers_lib.unlink(missing_ok=True)
    subprocess.run(
        [str(host_llvm / "bin/llvm-ar"), "rcs", str(parsers_lib), *merged_objs],
        stdout=log_file,
        stderr=subprocess.STDOUT,
        check=True,
    )

    marker.write_text("ok\n")
    return dep_prefix, tc


def copy_tree_no_symlinks(src, dst, exclude=()):
    """Copy a directory tree, dereferencing symlinks into regular files."""
    src = Path(src)
    dst = Path(dst)
    for root_str, dirs, files in os.walk(src, followlinks=False):
        rel = Path(root_str).relative_to(src)
        dirs[:] = sorted(d for d in dirs if d not in exclude)
        out_dir = dst / rel
        out_dir.mkdir(parents=True, exist_ok=True)
        for d in list(dirs):
            p = Path(root_str) / d
            if p.is_symlink():
                target = p.resolve()
                if target.is_dir():
                    copy_tree_no_symlinks(target, out_dir / d, exclude=exclude)
                dirs.remove(d)
        for f in sorted(files):
            if f in exclude:
                continue
            p = Path(root_str) / f
            if p.is_symlink():
                target = p.resolve()
                if not target.is_file():
                    continue
                shutil.copy2(target, out_dir / f)
            else:
                shutil.copy2(p, out_dir / f)


def build(arch, jobs):
    """Cross-compile Neovim and stage build outputs for one architecture."""
    source_check()
    patch_hash = digest(PATCH)
    libuv_patch_hash = digest(LIBUV_PATCH)
    luajit_patch_hash = digest(LUAJIT_PATCH)
    triple = TARGETS[arch]
    sdk = sdk_root()
    log = ROOT / f".work/build-{arch}.log"
    with log.open("w") as output:
        ensure_host_terminfo(output)
        nlua0_so = ensure_host_nlua0(output)
        dep_prefix, tc = build_deps(arch, sdk, jobs, output)

        bld = ROOT / ".work/build" / arch / "nvim-bld"
        stage_dir = ROOT / ".work/build" / arch / "nvim-install"
        out_dir = ROOT / ".work/build" / arch / "out"
        shutil.rmtree(bld, ignore_errors=True)
        shutil.rmtree(stage_dir, ignore_errors=True)
        shutil.rmtree(out_dir, ignore_errors=True)
        bld.mkdir(parents=True, exist_ok=True)

        env = dict(os.environ)
        env["PATH"] = clean_host_path()

        cfg_cmd = [
            "cmake",
            "-G",
            "Ninja",
            "-S",
            str(SOURCE),
            "-B",
            str(bld),
            f"-DCMAKE_TOOLCHAIN_FILE={tc}",
            "-DCMAKE_BUILD_TYPE=Release",
            "-DCMAKE_INSTALL_PREFIX=/opt/ocp/nvim",
            "-DCMAKE_INSTALL_LIBDIR=lib",
            f"-DDEPS_PREFIX={dep_prefix}",
            f"-DCMAKE_PREFIX_PATH={dep_prefix}",
            "-DUSE_BUNDLED=OFF",
            "-DENABLE_LTO=OFF",
            "-DENABLE_TRANSLATIONS=OFF",
            "-DENABLE_LIBINTL=OFF",
            "-DENABLE_WASMTIME=OFF",
            "-DCOMPILE_LUA=OFF",
            "-DLUA_PRG=/opt/homebrew/bin/luajit",
            "-DLUA_GEN_PRG=/opt/homebrew/bin/luajit",
            f"-DNLUA0_HOST_PRG={nlua0_so}",
            "-DNVIM_HOST_PRG=/opt/homebrew/bin/nvim",
            f"-DICONV_INCLUDE_DIR={sdk / 'sysroot/usr/include'}",
            f"-DLIBUV_INCLUDE_DIR={dep_prefix / 'include'}",
            f"-DLIBUV_LIBRARY={dep_prefix / 'lib/libuv.a'}",
            f"-DLUV_INCLUDE_DIR={dep_prefix / 'include'}",
            f"-DLUV_LIBRARY={dep_prefix / 'lib/libluv.a'}",
            f"-DLPEG_LIBRARY={dep_prefix / 'lib/liblpeg.a'}",
            f"-DUNIBILIUM_INCLUDE_DIR={dep_prefix / 'include'}",
            f"-DUNIBILIUM_LIBRARY={dep_prefix / 'lib/libunibilium.a'}",
            f"-DUTF8PROC_INCLUDE_DIR={dep_prefix / 'include'}",
            f"-DUTF8PROC_LIBRARY={dep_prefix / 'lib/libutf8proc.a'}",
            f"-DTREESITTER_INCLUDE_DIR={dep_prefix / 'include'}",
            f"-DTREESITTER_LIBRARY={dep_prefix / 'lib/libtree-sitter.a'}",
            f"-DTREESITTER_PARSERS_LIBRARY={dep_prefix / 'lib/libtreesitter-parsers.a'}",
        ]
        if LUA_ENGINES[arch] == "luajit":
            cfg_cmd += [
                "-DPREFER_LUA=OFF",
                f"-DLUAJIT_INCLUDE_DIR={dep_prefix / 'include/luajit-2.1'}",
                f"-DLUAJIT_LIBRARY={dep_prefix / 'lib/libluajit-5.1.a'}",
            ]
        else:
            cfg_cmd += [
                "-DPREFER_LUA=ON",
                f"-DLUA_INCLUDE_DIR={dep_prefix / 'include'}",
                f"-DLUA_LIBRARIES={dep_prefix / 'lib/liblua.a'}",
            ]

        subprocess.run(cfg_cmd, env=env, stdout=output, stderr=subprocess.STDOUT, check=True)
        subprocess.run(["cmake", "--build", str(bld), f"-j{jobs}"], env=env, stdout=output, stderr=subprocess.STDOUT, check=True)
        install_env = dict(env)
        install_env["DESTDIR"] = str(stage_dir)
        subprocess.run(["cmake", "--install", str(bld)], env=install_env, stdout=output, stderr=subprocess.STDOUT, check=True)

        (out_dir / "libexec").mkdir(parents=True, exist_ok=True)
        raw_bin = stage_dir / "opt/ocp/nvim/bin/nvim"
        stripped_bin = out_dir / "libexec/nvim.bin"
        shutil.copy2(raw_bin, stripped_bin)
        subprocess.run(
            [str(sdk / "llvm/bin/llvm-strip"), "--strip-unneeded", str(stripped_bin)],
            stdout=output,
            stderr=subprocess.STDOUT,
            check=True,
        )
        stripped_bin.chmod(0o755)

        copy_tree_no_symlinks(stage_dir / "opt/ocp/nvim/share/nvim", out_dir / "share/nvim")

    source_check()
    if digest(PATCH) != patch_hash or digest(LIBUV_PATCH) != libuv_patch_hash or digest(LUAJIT_PATCH) != luajit_patch_hash:
        raise SystemExit("patch changed during the build")

    clang_ver = subprocess.check_output(
        [str(ROOT / f"scripts/cc-{arch}"), "--version"], text=True
    ).strip()
    record = dict(
        arch=arch,
        triple=triple,
        abi=ABIS[arch],
        lua_engine=LUA_ENGINES[arch],
        upstream=LOCK["upstream"],
        dependencies=LOCK["dependencies"],
        patch_sha256=digest(PATCH),
        libuv_patch_sha256=digest(LIBUV_PATCH),
        luajit_patch_sha256=digest(LUAJIT_PATCH),
        binary_sha256=digest(stripped_bin),
        static_parsers=list(STATIC_PARSERS),
        shared_parser_files=[],
        command=cfg_cmd,
        sdk=LOCK["sdk"],
        compiler=clang_ver,
        built_at=datetime.now(timezone.utc).isoformat(),
        build_log_sha256=digest(log),
    )
    (ROOT / f".work/build-{arch}.json").write_text(json.dumps(record, indent=2) + "\n")
    print(f'{arch}: built {record["binary_sha256"]}', flush=True)


def assert_no_symlinks(path):
    """Fail if any symlink exists under path."""
    for p in Path(path).rglob("*"):
        if p.is_symlink():
            raise SystemExit(f"forbidden symlink in staged package: {p}")


def package(arch):
    """Assemble relocatable, symlink-free tarball for one architecture."""
    source_check()
    record = json.loads((ROOT / f".work/build-{arch}.json").read_text())
    out_dir = ROOT / ".work/build" / arch / "out"
    binary = out_dir / "libexec/nvim.bin"
    if (
        record["binary_sha256"] != digest(binary)
        or record["patch_sha256"] != digest(PATCH)
        or record["libuv_patch_sha256"] != digest(LIBUV_PATCH)
        or record.get("luajit_patch_sha256") != digest(LUAJIT_PATCH)
    ):
        raise SystemExit("stale build")

    name = f"nvim-{VERSION}-openharmony-{arch}"
    prefix = ROOT / ".work/products" / name
    shutil.rmtree(prefix, ignore_errors=True)
    (prefix / "bin").mkdir(parents=True, exist_ok=True)
    (prefix / "libexec").mkdir(parents=True, exist_ok=True)

    shutil.copy2(binary, prefix / "libexec/nvim.bin")
    (prefix / "libexec/nvim.bin").chmod(0o755)

    wrapper = prefix / "bin/nvim"
    shutil.copy2(ROOT / "runtime/nvim", wrapper)
    wrapper.chmod(0o755)

    copy_tree_no_symlinks(out_dir / "share/nvim", prefix / "share/nvim")
    copy_tree_no_symlinks(ROOT / ".work/host-tools/terminfo", prefix / "share/terminfo")

    shutil.copy2(SOURCE / "LICENSE.txt", prefix / "LICENSE-NEOVIM")
    install_sh = prefix / "install-ohos.sh"
    shutil.copy2(ROOT / "runtime/install-ohos.sh", install_sh)
    install_sh.chmod(0o755)
    (prefix / "BUILD-INFO.json").write_text(json.dumps(record, indent=2) + "\n")

    assert_no_symlinks(prefix)
    so_files = sorted(str(p) for p in prefix.rglob("*.so"))
    if so_files:
        raise SystemExit(f"forbidden .so files in staged package: {so_files}")
    stage_ocp(arch, prefix)

    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    archive = dist / f"{name}.tar.gz"
    with tarfile.open(archive, "w:gz", compresslevel=6) as tf:
        tf.add(prefix, arcname=name)
    (dist / (archive.name + ".sha256")).write_text(
        digest(archive) + "  " + archive.name + "\n"
    )
    print(archive)


def stage_ocp(arch, prefix=None):
    """Mirror staged product into ABI-keyed directory for OCP source_dir assembly."""
    if prefix is None:
        prefix = ROOT / ".work/products" / f"nvim-{VERSION}-openharmony-{arch}"
    if not prefix.is_dir():
        raise SystemExit(f"missing staged product directory: {prefix}")
    ocp_stage = ROOT / ".work/ocp-stage" / ABIS[arch]
    shutil.rmtree(ocp_stage, ignore_errors=True)
    copy_tree_no_symlinks(prefix, ocp_stage)
    assert_no_symlinks(ocp_stage)
    print(ocp_stage)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=["prepare", "build", "package", "stage-ocp", "check"])
    p.add_argument("--arch", choices=[*TARGETS, "all"], default="all")
    p.add_argument("-j", "--jobs", type=int, default=os.cpu_count() or 4)
    args = p.parse_args()

    arches = list(TARGETS) if args.arch == "all" else [args.arch]
    if args.command == "prepare":
        prepare()
    elif args.command == "check":
        source_check()
        print("check: ok")
    elif args.command == "build":
        for arch in arches:
            build(arch, args.jobs)
    elif args.command == "package":
        for arch in arches:
            package(arch)
    elif args.command == "stage-ocp":
        for arch in arches:
            stage_ocp(arch)


if __name__ == "__main__":
    main()
