"""Run the preview helpers and the real Rex keymap in a private test session."""

import json
import os
from pathlib import Path
import re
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
    bad = repo / "broken.csv"
    bad.write_text("a,b\nmissing\n")
    assert "missing" in preview(bad)
    code = repo / "notes.txt"
    code.write_text("example\n" * 35000 + "end-of-file\n")
    assert "example" in preview(code) and "end-of-file" not in preview(code)
    assert "unavailable" in preview(repo / "missing")
    missing = subprocess.run([LIB / "files"], env={"PATH": "/nonexistent"},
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
        rex("send", "-b", files, "touch")
        eventually(lambda: "SparklingQuartz" in capture(files), "no Markdown preview")
        close(files, "enter")
        selected = tmp / "selected"
        assert selected.read_text() == str(next(repo.glob("*.MD")))
        assert not (repo / "BAD").exists()

        files = launch("alt+f")
        eventually(lambda: "Files ›" in capture(files), "fzf did not reopen")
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
