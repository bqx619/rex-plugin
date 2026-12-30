"""Run the preview helpers and the real Rex keymap in a private test session."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

ROOT = Path(os.environ.get("REX_PLUGIN_PREFIX", Path(__file__).resolve().parents[1]))
LIB = ROOT / "libexec"
KEYS = {"alt+f": "rex_plugin_fzf", "alt+g": "rex_plugin_lazygit"}


def output(*cmd, **kwargs):
    return subprocess.check_output(cmd, text=True, timeout=10, **kwargs)


def eventually(check, description):
    deadline = time.monotonic() + 6
    while time.monotonic() < deadline:
        if check():
            return
        time.sleep(0.08)
    raise AssertionError(description)


def check_preview(repo):
    def preview(path):
        raw = output(LIB / "preview", path)
        return re.sub(r"\033\[[0-9;]*m", "", raw)

    markdown = repo / "A's $(touch BAD) 文档.MD"
    markdown.write_text("# SparklingQuartz\n")
    assert "SparklingQuartz" in preview(markdown)
    assert "# SparklingQuartz" not in preview(markdown)
    for suffix, sep in [("csv", ","), ("TSV", "\t")]:
        table = repo / f"-report.{suffix}"
        table.write_text(f"name{sep}score\n" + "".join(f"row{i}{sep}{i}\n" for i in range(125)))
        rendered = preview(table)
        assert "│" in rendered and "row1" in rendered and "row124" not in rendered
    wide = repo / "fields.csv"
    wide.write_text("first,name,product,value,more,last\n1,2,MiddleField,4,5,6\n")
    narrow = output(LIB / "preview", wide, env=dict(os.environ, FZF_PREVIEW_COLUMNS="22"))
    assert "MiddleField" in narrow and "product" in narrow and "last" in narrow
    src = repo / "src"
    (src / "inner folder").mkdir(parents=True)
    code = src / "inner folder" / "nested.rs"
    code.write_text("fn sample() {}\n")
    assert output(LIB / "preview", code) == output("limn", code)
    assert "\x1b[38;2;" in output(LIB / "preview", code)
    (src / "long.txt").write_text("Start" + "x" * 135 + "TailToken\n")
    bad = repo / "broken.csv"
    bad.write_text("a,b\nmissing\n")
    assert "missing" in preview(bad)
    code = repo / "notes.txt"
    code.write_text("example\n" * 35000 + "end-of-file\n")
    assert "example" in preview(code) and "end-of-file" not in preview(code)
    assert "unavailable" in preview(repo / "missing")
    # Test missing dependencies without using an installed formula's tool links.
    launcher = repo.parent / "files"
    shutil.copy(LIB / "files", launcher)
    missing = subprocess.run([launcher], env={"PATH": "/nonexistent"},
                             capture_output=True, text=True, timeout=3)
    assert missing.returncode and "Missing fzf" in missing.stderr
    print("PASS: Markdown, CSV/TSV, text, limits, malformed and missing files, missing dependency")


def check_rex(tmp, repo):
    config = tmp / "init.lua"
    cli = ROOT / "bin" / "rex-plugin"
    sock = tmp / "server.sock"
    endpoint = "unix://" + str(sock)
    editor = tmp / "test editor"
    editor.write_text('#!/bin/sh\n[ "$#" -eq 1 ] || exit 1\nprintf "%s" "$1" > "$HOME/selected"\n')
    editor.chmod(0o755)
    env = dict(os.environ, VISUAL=str(editor), HOME=str(tmp), XDG_CONFIG_HOME=str(tmp / "config"),
               XDG_STATE_HOME=str(tmp / "state"))
    for key in ("REX_BLOCK", "REX_SERVER", "REX_CLIENT", "REX_CONFIG"):
        env.pop(key, None)

    env.update(REX_SERVER=endpoint, REX_CONFIG=str(config))

    def plugin(*args):
        return output(cli, *args, env=env)

    def rex(*args):
        return output("rex", "-S", endpoint, "--autostart=false", *args, env=env)

    def query(*args):
        return json.loads(rex(*args))

    server = subprocess.Popen(["rex", "server", "run", "--listen", endpoint,
                               "--state-dir", tmp / "rex", "--config", config,
                               "--restore=false", "--log-level", "warn"], env=env)
    try:
        eventually(sock.exists, "test Rex server did not start")
        plugin("setup")
        plugin("unset")
        assert not config.exists()
        plugin("unset")
        for option, key in [("--fzf-only", "alt+f"), ("--lazygit-only", "alt+g")]:
            plugin("setup", option)
            assert [b["keys"][0] for b in query("keymap", "--json")["bindings"]] == [key]
        plugin("unset")
        # Verify conflict detection both before reload and during rollback.
        conflict = 'rex.bind("opt+F", "pane.split")\n'
        config.write_text(conflict)
        for message in ["Restored", "already bound"]:
            failed = subprocess.run([cli, "setup"], env=env, capture_output=True,
                                    text=True, timeout=5)
            assert failed.returncode and message in failed.stderr, failed
            assert config.read_text() == conflict
        original = "-- Keep this comment with no trailing newline"
        config.write_text(original)
        rex("config", "reload")
        plugin("setup")
        installed = config.read_text()
        plugin("setup")
        assert config.read_text() == installed
        plugin("unset")
        assert config.read_text() == original
        plugin("setup")
        print("PASS: setup, unset, independent activation, conflicts, rollback, preservation")
        keymap = query("keymap", "--json")
        assert not keymap["diagnostics"]
        assert len(keymap["bindings"]) == 2
        assert {b["keys"][0]: b["action"] for b in keymap["bindings"]} == KEYS
        defaults = {k["key"].lower() for a in keymap["actions"] for k in a.get("keys", [])}
        assert not defaults.intersection(KEYS)
        session = query("new", "Test", "-c", str(tmp), "--json", "--", "/bin/sh")
        sid = session["session_id"]
        pane = session["initial_windows"][0]["block_ids"][0]

        def window():
            return query("session", "inspect", sid, "--json")["windows"][0]

        def cwd(block):
            data = query("block", "call", "-b", block, "list_dir", '{"limit":1,"files":true}')
            return Path(data["path"]).resolve()

        def launch(key):
            # A client resolves the binding first, then submits the named action.
            action = next(b["action"] for b in keymap["bindings"] if b["keys"] == [key])
            request = dict(action=action, block_id=pane, origin="key")
            result = query("api", "call", "-s", sid, "client.action", json.dumps(request))["result"]
            block = result["block_ids"][0]
            view = window()
            layer = next(l for l in view["layers"] if l["layer_id"] == result["layer_id"])
            assert layer["kind"] == "floating" and view["focused_block_id"] == block
            assert layer["blocks"][0]["flavor"] == "com.superlogical.terminal.shell"
            eventually(lambda: cwd(block) == repo, "wrong popup directory")
            return block

        def capture(block):
            return rex("capture", "-b", block, "--trim")

        def close(block, key):
            rex("send-key", "-b", block, key)
            eventually(lambda: len(window()["layers"]) == 1, "popup did not close")
            assert window()["focused_block_id"] == pane

        # Change directory after opening the pane, before triggering either shortcut.
        rex("send", "-b", pane, "cd \"sample repo\"")
        rex("send-key", "-b", pane, "enter")
        eventually(lambda: cwd(pane) == repo, "test pane did not change directory")
        files = launch("alt+f")
        eventually(lambda: "Files ›" in capture(files), "fzf did not start")
        eventually(lambda: "▸ src/" in capture(files), "missing root folder")
        rex("send-key", "-b", files, "right")
        eventually(lambda: "▸ inner folder/" in capture(files), "folder did not expand")
        rex("send-key", "-b", files, "down", "enter")
        eventually(lambda: "▾ inner folder/" in capture(files), "Enter did not expand folder")
        rex("send-key", "-b", files, "left")
        eventually(lambda: "▸ inner folder/" in capture(files), "folder did not collapse")
        rex("send", "-b", files, "nested.rs")
        eventually(lambda: "fn sample" in capture(files), "recursive search missed hidden subtree")
        rex("send-key", "-b", files, "ctrl+u")
        eventually(lambda: "▾ src/" in capture(files), "tree state was lost after search")
        rex("send", "-b", files, "long.txt")
        eventually(lambda: "TailToken" in capture(files), "long line was clipped")
        rex("send-key", "-b", files, "ctrl+r")
        eventually(lambda: "│" in capture(files).splitlines()[0] and "TailToken" in capture(files),
                   "side-by-side layout or wrapping failed")
        rex("send-key", "-b", files, "ctrl+o")
        eventually(lambda: "Search ›" not in capture(files) and "Start" in capture(files),
                   "wide pager did not open")
        rex("send-key", "-b", files, "right", "right")
        eventually(lambda: "TailToken" in capture(files), "pager could not scroll horizontally")
        rex("send-key", "-b", files, "q")
        eventually(lambda: "Search ›" in capture(files), "pager did not return")
        rex("send-key", "-b", files, "ctrl+u")
        eventually(lambda: "▾ src/" in capture(files), "missing tree after pager")
        print("PASS: folder navigation, recursive search, wrap, split change and horizontal scroll")
        rex("send", "-b", files, "touch")
        eventually(lambda: "SparklingQuartz" in capture(files), "no Markdown preview")
        close(files, "enter")
        selected = tmp / "selected"
        assert selected.read_text() == str(next(repo.glob("*.MD")))
        assert not (repo / "BAD").exists()

        files = launch("alt+f")
        eventually(lambda: "Files ›" in capture(files), "fzf did not reopen")
        # Simulate an SGR mouse drag in a 120-column terminal. With a 60%
        # preview the vertical divider starts at column 49 (one-based).
        rex("block", "call", "-b", files, "resize", '{"columns":120,"rows":30}')

        def divider():
            return capture(files).splitlines()[0].find("│") + 1

        eventually(lambda: divider() == 49, "default preview width")
        for event in ("0;49;9M", "32;61;9M", "0;61;9m"):
            rex("block", "call", "-b", files, "write", json.dumps({"data": "\x1b[<" + event}))
        eventually(lambda: divider() == 61, "preview divider did not move")
        rex("send", "-b", files, "report.csv")
        eventually(lambda: "row1" in capture(files), "no CSV preview")
        rex("send-key", "-b", files, "tab")
        eventually(lambda: "row1" not in capture(files), "preview did not hide")
        close(files, "esc")
        assert selected.read_text() == str(next(repo.glob("*.MD")))
        git = launch("alt+g")
        eventually(lambda: "sample repo" in capture(git), "wrong LazyGit repository")
        close(git, "q")
        print("PASS: Rex config, bindings, pane cwd, floating layers, previews, editor, cancellation and focus")
    finally:
        server.terminate()
        server.wait(timeout=8)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="rex-plugin-", dir="/tmp") as directory:
        tmp = Path(directory).resolve()
        repo = tmp / "sample repo"
        output("git", "init", "-q", "-b", "main", repo)
        check_preview(repo)
        check_rex(tmp, repo)
