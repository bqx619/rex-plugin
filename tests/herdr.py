"""Exercise the Herdr installer and remote editor relay in a private home."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from urllib.parse import quote

ROOT = Path(os.environ.get("REX_PLUGIN_PREFIX", Path(__file__).resolve().parents[1]))


def check(tmp):
    home = tmp / "Herdr desktop"
    home.mkdir()
    bin_dir = tmp / "bin"
    bin_dir.mkdir()
    env = dict(os.environ, HOME=str(tmp), HERDR_APP_HOME=str(home),
               PATH=f"{bin_dir}:{os.environ['PATH']}", HERDR_APP_NO_UPDATE="1")
    keys = home / "keys.json"
    mods = home / "mods"

    def cli(*args, ok=True):
        result = subprocess.run([ROOT / "bin/rex-plugin", *args, "--herdr"],
                                env=env, capture_output=True, text=True, timeout=15)
        assert (result.returncode == 0) == ok, result

    def stub(name, body):
        path = bin_dir / name
        path.write_text("#!/bin/sh\nset -eu\n" + body + "\n")
        path.chmod(0o755)

    # Use the app's real checker when available. A check must never run a terminal.
    if not shutil.which("herdr-app"):
        stub("herdr-app", 'test "$1" = check && test -f "$2/main.js"')
    stub("rex", 'touch "$HOME/rex-called"; exit 1')
    cli("setup", ok=False)
    original = b'{\n  "global": {"cmd-y":"tab.new"},\n  "terminal": {"cmd-f":"terminal.search"}\n}\n'
    keys.write_bytes(original)
    cli("setup")
    configured = keys.read_bytes()
    for tool, chord in (("fzf", "alt-f"), ("lazygit", "alt-g")):
        assert json.loads(configured)["terminal"][chord] == f"mod.open:rex-plugin-{tool}"
        assert (mods / f"rex-plugin-{tool}/main.js").samefile(ROOT / "libexec/herdr.js")
    cli("setup")
    assert keys.read_bytes() == configured
    settings = mods / "rex-plugin-fzf/plugin.js"
    initial = settings.read_bytes()
    cli("setup", "--editor", "winc")
    assert 'editor = "winc"' in settings.read_text()
    cli("setup", "--editor=zed")
    assert 'editor = "zed"' in settings.read_text()
    cli("setup", "--editor", "other", ok=False)
    assert 'editor = "zed"' in settings.read_text()
    cli("setup")
    assert settings.read_bytes() == initial and keys.read_bytes() == configured
    cli("setup", "--fzf-only")
    assert not (mods / "rex-plugin-lazygit").exists()
    cli("setup", "--lazygit-only")
    assert "alt-f" not in json.loads(keys.read_bytes())["terminal"]
    cli("unset")
    cli("unset")
    assert keys.read_bytes() == original and not list(mods.glob("rex-plugin-*"))
    for section in ("global", "terminal", "layout:main"):
        conflict = json.dumps({section: {"alt-f": "tab.next"}})
        keys.write_text(conflict)
        cli("setup", ok=False)
        assert keys.read_text() == conflict and not list(mods.iterdir())
    keys.write_text("{}")
    cli("setup")
    data = json.loads(keys.read_bytes())
    data["terminal"]["alt-f"] = "tab.new"
    keys.write_text(json.dumps(data))
    cli("unset")
    assert json.loads(keys.read_bytes()) == {"terminal": {"alt-f": "tab.new"}}
    assert not (tmp / "rex-called").exists()
    stub("herdr-app", "exit 1")
    keys.write_bytes(original)
    cli("setup", ok=False)
    assert keys.read_bytes() == original and not list(mods.iterdir())
    print("PASS: independent Herdr setup, conflicts, failed checks and cleanup")

    stub("zed", r'''printf '%s\0' "$@" > "$HOME/args"''')
    stub("winc", r'''printf '%s\0' "$@" > "$HOME/winc-args"''')
    stub("open", r'''printf '%s' "$1" > "$HOME/open-path"''')
    stub("hc", '''case "$1" in
      get) cat "$HOME/details" ;;
      machine) cat "$HOME/machines" ;;
      label) printf '%s' "$3" > "$HOME/label" ;;
      exec) test "$2" = --on && test "$3" = peer && test "$4" = --cwd
            test "$6" = -- && test "$7" = dd
            shift 7; cd "$HOME"; exec dd "$@" 2>/dev/null ;;
      rm) echo '{}' ;;
      *) exit 2 ;;
    esac''')
    cwd = "/work/test folder #1"
    name = "It's 100% 中文?.md"
    (tmp / name).touch()
    subprocess.run([ROOT / "libexec/edit", name], cwd=tmp, check=True,
                   env=dict(env, REX_PLUGIN_SSH="peer", REX_PLUGIN_HERDR="1", HC_TERMINAL_ID="t7"))
    assert (tmp / "label").read_text() == "rex-plugin.file=" + name
    host = dict(name="peer", target="dev@work.example:2222", via=False)
    labels = {"rex-plugin": "fzf", "rex-plugin.file": name}
    relay = [ROOT / "libexec/herdr-finish", "peer/t7"]
    for via in (False, True):
        host["via"] = via
        (tmp / "machines").write_text(json.dumps({"machines": [host]}))
        (tmp / "details").write_text(json.dumps(dict(cwd=cwd, state="finished", labels=labels)))
        subprocess.run([*relay, "zed"], env=env, check=True)
        base = "ssh://" + ("peer" if via else host["target"]) + quote(cwd)
        assert (tmp / "args").read_bytes().decode().split("\0") == ["--", base, base + "/" + quote(name), ""]
        subprocess.run([*relay, "winc"], env=env, check=True)
        assert (tmp / "winc-args").read_bytes().decode().split("\0") == [
            base, base + "/" + quote(name) + ":1", ""]
        (tmp / "args").unlink()
    binary = b"\x00\x01\xff\n" * (1024 * 1024) + b"second" * 800000 + b"end"
    (tmp / name).write_bytes(binary)
    subprocess.run(relay, env=env, check=True)
    copy = Path((tmp / "open-path").read_text())
    assert copy.name == name and copy.parent.parent == tmp / "Downloads"
    assert copy.read_bytes() == binary
    labels["rex-plugin.file"] = "../other"
    (tmp / "details").write_text(json.dumps(dict(cwd=cwd, state="finished", labels=labels)))
    assert subprocess.run(relay, env=env, capture_output=True).returncode != 0
    assert not (tmp / "args").exists()
    print("PASS: Herdr remote selection, SSH authority, quoted paths and traversal rejection")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="rex-herdr-test-", dir="/tmp") as directory:
        check(Path(directory))
