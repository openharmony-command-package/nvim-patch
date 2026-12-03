#!/usr/bin/env python3
"""Deploy and run end-to-end validation of packaged Neovim on an OHOS target."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import manage


def selfsign_local(binary_path):
    """Self-sign an ELF64 binary or shared object on host."""
    sdk = manage.sdk_root()
    jar = sdk.parent / "toolchains/lib/binary-sign-tool.jar"
    if not jar.is_file():
        jar = Path(
            "/Applications/DevEco-Studio.app/Contents/sdk/default/openharmony/toolchains/lib/binary-sign-tool.jar"
        )
    if jar.is_file() and shutil.which("java"):
        subprocess.run(
            [
                "java",
                "-jar",
                str(jar),
                "sign",
                "-inFile",
                str(binary_path),
                "-outFile",
                str(binary_path),
                "-selfSign",
                "1",
            ],
            check=True,
        )
        return "binary-sign-tool.jar"
    selfsign_py = Path(
        os.environ.get("OCP_SELFSIGN_PY", str(manage.ROOT.parent / "ocp/scripts/selfsign.py"))
    )
    if selfsign_py.is_file():
        subprocess.run(["python3", str(selfsign_py), "--force", str(binary_path)], check=True)
        return "selfsign.py"
    raise SystemExit("No OHOS ELF self-signing tool found")


def hdc(target, *args, check=True):
    """Run hdc against target and return CompletedProcess."""
    return subprocess.run(
        ["hdc", "-t", target, *args],
        text=True,
        capture_output=True,
        check=check,
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--target", default="127.0.0.1:5555")
    p.add_argument("--arch", default="arm64")
    p.add_argument("--device-dir", default="/data/local/tmp/ocp-nvim-test")
    args = p.parse_args()

    name = f"nvim-{manage.VERSION}-openharmony-{args.arch}"
    product_dir = manage.ROOT / ".work/products" / name
    archive = manage.ROOT / "dist" / f"{name}.tar.gz"
    binary = product_dir / "libexec/nvim.bin"
    if not archive.is_file() or not binary.is_file():
        raise SystemExit(f"Missing packaged output for {args.arch}")

    device_root = args.device_dir
    remote_tar = f"/data/local/tmp/{name}-test.tar.gz"

    with tempfile.TemporaryDirectory(prefix="nvim-devtest-", dir=manage.ROOT / ".work") as tmp:
        tmp_path = Path(tmp)
        staged = tmp_path / name
        shutil.copytree(product_dir, staged)
        assert list(staged.rglob("*.so")) == [], "unexpected .so files in staged package"
        signer_used = selfsign_local(staged / "libexec/nvim.bin")
        signed_tar = tmp_path / f"{name}.tar.gz"
        subprocess.run(
            ["tar", "-czf", str(signed_tar), "-C", str(tmp_path), name],
            check=True,
        )

        hdc(args.target, "shell", f"rm -rf {device_root} {remote_tar}")
        hdc(args.target, "file", "send", str(signed_tar), remote_tar)

        lua_check = """
local ok, err = xpcall(function()
  -- 1. LuaJIT safe fallback in u:r:sh:s0 shell when JITFORT mprotect RX fails
  assert(jit ~= nil, "expected LuaJIT on arm64")
  assert(select(1, jit.status()) == false, "expected JIT compiler disabled in sh domain")

  -- 2. libuv timer, homedir, tmpdir without io_uring crash
  local uv = vim.uv
  assert(type(uv.os_homedir()) == "string" and #uv.os_homedir() > 0)
  assert(type(uv.os_tmpdir()) == "string" and #uv.os_tmpdir() > 0)
  local fired = false
  local t = uv.new_timer()
  t:start(10, 0, function() fired = true; t:close() end)
  vim.wait(1000, function() return fired end)
  assert(fired, "libuv timer did not fire")

  -- 3. Default shell & system command
  assert(vim.o.shell == "/system/bin/sh", "unexpected shell: " .. vim.o.shell)
  local sysout = vim.fn.trim(vim.fn.system("echo NVIM_SHELL_OK"))
  assert(sysout == "NVIM_SHELL_OK", "unexpected system output: " .. sysout)

  -- 4. utf8proc + lpeg
  assert(vim.str_utfindex("鸿蒙OHOS", "utf-16") == 6)
  assert(vim.lpeg.match(vim.lpeg.P("ohos"), "ohos") == 5)

  -- 5. Static builtin Tree-sitter parsers across all 7 bundled grammars (zero .so files)
  local builtins = vim._ts_builtin_languages()
  assert(#builtins == 7, "expected 7 static builtin parsers, got " .. tostring(#builtins))
  local builtin_set = {}
  for _, name in ipairs(builtins) do builtin_set[name] = true end
  local samples = {
    c = "int main(void) { return 0; }",
    lua = "local x = 1 + 2; return x",
    vim = "let g:x = 42",
    vimdoc = "*tag* hello",
    query = "(identifier) @var",
    markdown = "# Title\\n\\nParagraph *italic*",
    markdown_inline = "Hello *world* `code`",
  }
  for lang, code in pairs(samples) do
    assert(builtin_set[lang], "missing builtin parser: " .. lang)
    local parser = vim.treesitter.get_string_parser(code, lang)
    local tree = parser:parse()[1]
    assert(tree ~= nil and tree:root():type() ~= "", "parser failed: " .. lang)
  end

  print("LUA_CHECKS_OK jit_status=" .. tostring(jit.status()) .. " shell=" .. vim.o.shell .. " home=" .. uv.os_homedir())
end, debug.traceback)
if not ok then
  io.stderr:write(err .. "\\n")
  os.exit(21)
end
"""

        test_script = f"""
set -eu
rm -rf {device_root}
mkdir -p {device_root}
tar -xzf {remote_tar} -C {device_root}
P="{device_root}/{name}"
export OCP_STATE_DIR="{device_root}/state"
export HOME=/root
unset SHELL

echo "=== 1. version ==="
"$P/bin/nvim" --version | head -n 6

echo "=== 2. lua, libuv, shell, utf8proc, lpeg, treesitter (static builtin, no .so) ==="
cat <<'EOF' > "{device_root}/check.lua"
{lua_check}
EOF
"$P/bin/nvim" --headless -u NONE -c "luafile {device_root}/check.lua" -c "qa!"

echo "=== 3. edit, utf8, write file ==="
printf 'alpha\\nbeta\\n' > "{device_root}/sample.txt"
"$P/bin/nvim" --headless -u NONE "{device_root}/sample.txt" -c '%s/beta/鸿蒙NVIM/g' -c 'wq'
cat "{device_root}/sample.txt"
grep -q "鸿蒙NVIM" "{device_root}/sample.txt"
echo "ALL_NVIM_TESTS_PASSED"
"""
        try:
            res = hdc(args.target, "shell", test_script, check=False)
            log_text = (
                f"# target: {args.target}\n"
                f"# signer: {signer_used}\n"
                f"# exit_code: {res.returncode}\n"
                f"--- STDOUT ---\n{res.stdout}\n"
                f"--- STDERR ---\n{res.stderr}\n"
            )
            log_path = manage.ROOT / f"docs/test-results/{args.arch}-emulator.log"
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text(log_text)
            if res.returncode != 0 or "ALL_NVIM_TESTS_PASSED" not in res.stdout:
                print(log_text)
                raise SystemExit(
                    f"Device tests failed (rc={res.returncode}, sentinel_present={'ALL_NVIM_TESTS_PASSED' in res.stdout})"
                )

            sysinfo = hdc(args.target, "shell", "uname -a; param get const.product.model; param get const.ohos.apiversion").stdout.strip()
            report = dict(
                status="passed",
                target=args.target,
                arch=args.arch,
                device_info=sysinfo.splitlines(),
                signer=signer_used,
                upstream=manage.LOCK["upstream"],
                patch_sha256=manage.digest(manage.PATCH),
                libuv_patch_sha256=manage.digest(manage.LIBUV_PATCH),
                luajit_patch_sha256=manage.digest(manage.LUAJIT_PATCH),
                binary_sha256=manage.digest(binary),
                archive_sha256=manage.digest(archive),
                log_sha256=manage.digest(log_path),
                tested_at=datetime.now(timezone.utc).isoformat(),
            )
            report_path = manage.ROOT / f"docs/test-results/{args.arch}-emulator.json"
            report_path.write_text(json.dumps(report, indent=2) + "\n")
            print(json.dumps(report, indent=2))
        finally:
            hdc(args.target, "shell", f"rm -rf {device_root} {remote_tar}", check=False)


if __name__ == "__main__":
    main()
