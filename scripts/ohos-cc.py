#!/usr/bin/env python3
"""OpenHarmony cross-compiler driver wrapper for C and C++ builds."""
import os
from pathlib import Path
import sys

TARGETS = {
    "arm64": "aarch64-linux-ohos",
    "armv7a": "arm-linux-ohos",
    "x86_64": "x86_64-linux-ohos",
}

ARCH_FLAGS = {
    "arm64": [],
    "armv7a": ["-march=armv7-a", "-mfloat-abi=softfp", "-mfpu=vfpv3", "-mthumb"],
    "x86_64": [],
}


def resolve_sdk():
    """Locate the OpenHarmony native SDK root."""
    sdk = Path(
        os.environ.get(
            "OHOS_NDK_HOME",
            "/Applications/DevEco-Studio.app/Contents/sdk/default/openharmony/native",
        )
    )
    if (sdk / "native").is_dir():
        sdk /= "native"
    return sdk


def is_compile_or_query_only(args):
    """Return True if compiler invocation will not invoke the linker."""
    compile_only_flags = {
        "-c",
        "-E",
        "-S",
        "-M",
        "-MM",
        "--version",
        "-v",
        "-dumpversion",
        "-dumpmachine",
        "-print-prog-name",
    }
    if any(arg in compile_only_flags or arg.startswith("-print-") for arg in args):
        return "-shared" not in args and "-o" in args and "-c" in args or any(
            arg in {"-c", "-E", "-S", "-M", "-MM", "--version", "-dumpversion", "-dumpmachine"}
            or arg.startswith("-print-")
            for arg in args
        )
    return not args or (len(args) == 1 and args[0] == "-v")


def filter_args(args):
    """Filter incompatible GNU linker flags when cross-compiling for OHOS/musl."""
    filtered = []
    for arg in args:
        if arg in ("-latomic", "-ldl", "-lrt", "-lpthread"):
            continue
        filtered.append(arg)
    return filtered


def main():
    mode = sys.argv[1]
    arch, is_cxx = (mode[:-4], True) if mode.endswith("-cxx") else (mode, False)
    if arch not in TARGETS:
        raise SystemExit(f"Unsupported architecture mode: {mode}")

    sdk = resolve_sdk()
    host_llvm = Path(os.environ.get("OHOS_HOST_LLVM", "/opt/homebrew/opt/llvm"))
    triple = TARGETS[arch]
    sysroot = sdk / "sysroot"
    compiler = host_llvm / "bin" / ("clang++" if is_cxx else "clang")
    user_args = sys.argv[2:]

    compile_only = is_compile_or_query_only(user_args)

    flags = [
        "--target=" + triple,
        "--sysroot=" + str(sysroot),
        "-D__OHOS__",
        "-D__MUSL__",
        "-Qunused-arguments",
        *ARCH_FLAGS[arch],
    ]

    if is_cxx:
        flags += [
            "-nostdinc++",
            "-isystem",
            str(sdk / "llvm/include/libcxx-ohos/include/c++/v1"),
        ]

    flags += filter_args(user_args)

    if not compile_only:
        clang_res_root = sdk / "llvm/lib/clang"
        res_dirs = sorted(p for p in clang_res_root.iterdir() if p.is_dir())
        resource_dir = res_dirs[-1]
        flags += [
            "--ld-path=" + str(sdk / "llvm/bin/ld.lld"),
            "-resource-dir=" + str(resource_dir),
            "-B",
            str(sdk / "llvm/bin"),
            "-L",
            str(sdk / "llvm/lib" / triple),
            "-L",
            str(sysroot / "usr/lib" / triple),
            "--rtlib=compiler-rt",
            "-Wl,-rpath,$ORIGIN/../lib",
        ]
        if is_cxx:
            flags += [
                "-lc++",
                "-lc++abi",
                str(sdk / "llvm/lib" / triple / "libunwind.a"),
            ]

    os.execv(compiler, [str(compiler), *flags])


if __name__ == "__main__":
    main()
