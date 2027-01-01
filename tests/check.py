"""Run the preview helpers and the real Rex keymap in a private test session."""

import json
import os
from pathlib import Path
from urllib.parse import quote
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


def check_palette(output, extended=False):
    # Check the emitted colors, including in cached data, independently of how
    # readable they happen to look with a particular client's extended palette.
    assert not re.search(r"(?:38|48);2;", output), "fixed RGB in finder preview"
    indices = [int(c) for c in re.findall(r"(?:38|48);5;(\d+)", output)]
    accents = {111, 231, 233, 236, 238, 240, 247} if extended else set()
    assert not {c for c in indices if c >= 16 and c not in accents}, sorted(set(indices))


def check_preview(repo):
    def preview(path):
        raw = output(LIB / "preview", path)
        check_palette(raw)
        return re.sub(r"\033\[[0-9;]*m", "", raw)

    markdown = repo / "A's $(touch BAD) 文档.MD"
    markdown.write_text("# SparklingQuartz\n\nText and `inline`\n\n```rust\nfn prism() {}\n```\n")
    assert "SparklingQuartz" in preview(markdown)
    assert "fn prism" in preview(markdown)
    assert "# SparklingQuartz" not in preview(markdown)
    for suffix, sep in [("csv", ","), ("TSV", "\t")]:
        table = repo / f"-report.{suffix}"
        table.write_text(f"name{sep}score\n" + "".join(f"row{i}{sep}{i}\n" for i in range(125)))
        rendered = preview(table)
        assert "│" in rendered and "row1" in rendered and "row124" not in rendered
        grid = output(LIB / "preview", table, env=dict(os.environ, REX_PLUGIN_EXTENDED="1"))
        check_palette(grid, extended=True)
        assert "\033[38;5;238m" in grid and re.search(r"\033\[34m +1\033", grid)
    wide = repo / "fields.csv"
    wide.write_text("first,name,product,value,more,last\n1,2,MiddleField,4,5,6\n")
    narrow = output(LIB / "preview", wide, env=dict(os.environ, FZF_PREVIEW_COLUMNS="22"))
    check_palette(narrow)
    assert "MiddleField" in narrow and "product" in narrow and "last" in narrow
    src = repo / "src"
    (src / "inner folder").mkdir(parents=True)
    code = src / "inner folder" / "nested.rs"
    code.write_text("fn sample() {}\n")
    rust = output(LIB / "preview", code)
    assert "\x1b[" in rust and preview(code).strip() == "1 fn sample() {}"
    (src / "scroll.txt").write_text("".join(f"Line-{n:03}\n" for n in range(1, 201)))
    (src / "long.txt").write_text("Start" + "x" * 135 + "TailToken\n")
    bad = repo / "broken.csv"
    bad.write_text("a,b\nmissing\n")
    assert "missing" in preview(bad)
    code = repo / "notes.txt"
    code.write_text("example\n" * 35000 + "end-of-file\n")
    assert "example" in preview(code) and "end-of-file" not in preview(code)
    with tempfile.TemporaryDirectory(dir=repo.parent) as scratch:
        cache_env = dict(os.environ, REX_PLUGIN_CACHE=scratch)
        # Neither view may let --ansi strip a path into another file's name.
        state = Path(scratch) / "tree"
        state.touch()
        (Path(scratch) / "odd\033[31mname").touch()
        for mode in ("list", "search"):
            records = output("perl", LIB / "tree", mode, cwd=scratch,
                             env=dict(os.environ, REX_PLUGIN_TREE=str(state)))
            assert "odd" not in records and "tree" in records
        (Path(scratch) / "branch").mkdir()
        (Path(scratch) / "branch/leaf").touch()
        (Path(scratch) / "file-link").symlink_to("branch/leaf")
        (Path(scratch) / "loop").symlink_to("branch")
        (Path(scratch) / "missing").symlink_to("absent")
        state.write_bytes(b"branch\0")
        records = output("perl", LIB / "tree", "list", cwd=scratch,
                         env=dict(os.environ, REX_PLUGIN_TREE=str(state)))
        assert [r.split("\t", 1)[1] for r in records.split("\0") if r] == [
            "branch", "branch/leaf", "file-link", "tree"]
        large = Path(scratch) / "sample.py"
        for i in range(6):
            # Keep the same name and size to catch stale cache entries after editing.
            large.write_text(f"# Version{i}\n" + "value = 1\n" * 2000)
            result = output(LIB / "preview", large, env=cache_env)
            check_palette(result)
            assert f"Version{i}" in result
            assert output(LIB / "preview", large, env=cache_env) == result
            assert len(list(Path(scratch).glob("*.ansi"))) <= 4
        assert not (Path(scratch) / "input").exists()
        # On hosts with the optional cache, the last four distinct previews
        # should survive sequential browsing, independent of hash order.
        entries = list(Path(scratch).glob("*.ansi"))
        if entries:
            contents = [entry.read_text() for entry in entries]
            assert all(any(f"Version{i}" in text for text in contents) for i in range(2, 6))
    assert "unavailable" in preview(repo / "missing")
    # Test missing dependencies without using an installed formula's tool links.
    launcher = repo.parent / "files"
    shutil.copy(LIB / "files", launcher)
    missing = subprocess.run([launcher], env={"PATH": "/nonexistent"},
                             capture_output=True, text=True, timeout=3)
    assert missing.returncode and "Missing fzf" in missing.stderr
    print("PASS: Markdown, CSV/TSV, text, limits, malformed and missing files, missing dependency")


def check_remote_assets(tmp):
    # Use the helpers as shipped to the peer, without any Formula assets.
    root = tmp / "remote cache test"
    root.mkdir()
    shutil.copy(LIB / "preview", root)
    shutil.copytree(LIB / "themes", root / "themes")
    src = root / "sample.rs"
    src.write_text("fn private_contents() {}\n")
    builds = root / "builds"
    bat = root / "bat"
    bat.write_text('#!/bin/sh\nif [ "$1" = --version ]; then echo "bat $TEST_VERSION"; exit; fi\n'
                   'if [ "$1" = cache ]; then echo build >> "$HOME/builds"; fi\n'
                   'exec "$REAL_BAT" "$@"\n')
    bat.chmod(0o755)
    shared = root / "shared"

    def render(name, version="0.27.0"):
        cache = root / name
        cache.mkdir()
        env = dict(os.environ, HOME=str(root), XDG_CACHE_HOME=str(shared), REAL_BAT=shutil.which("bat"),
                   PATH=f"{root}:{os.environ['PATH']}", REX_PLUGIN_SSH="peer", REX_PLUGIN_CACHE=str(cache),
                   TEST_VERSION=version)
        env.pop("REX_PLUGIN_DIR", None)
        return subprocess.Popen([root / "preview", src], env=env, stdout=subprocess.PIPE)

    def result(proc):
        data = proc.communicate(timeout=10)[0]
        assert proc.returncode == 0
        assert b"\x1b[35mprivate_contents" in data
        return data

    first, second = render("first"), render("second")
    assert result(first) == result(second) == result(render("next"))
    assert builds.read_text().splitlines() == ["build"]
    asset = next((shared / "rex-plugin").glob("bat-*"))
    assert not any(b"private_contents" in f.read_bytes() for f in asset.iterdir())
    (asset / "themes.bin").unlink()
    result(render("recover"))
    assert len(builds.read_text().splitlines()) == 2
    with (root / "themes/Merino.tmTheme").open("a") as theme:
        theme.write("\n")
    result(render("changed"))
    assert len(builds.read_text().splitlines()) == 3
    result(render("upgrade", "0.28.0"))
    assert len(builds.read_text().splitlines()) == 4
    shared = src  # A file cannot be used as a cache directory.
    result(render("fallback"))
    assert (root / "fallback/bat/metadata.yaml").is_file()
    print("PASS: shared bat assets, concurrent builds, invalidation and private fallback")


def check_rex(tmp, repo):
    config = tmp / "init.lua"
    cli = ROOT / "bin" / "rex-plugin"
    sock = tmp / "server.sock"
    endpoint = "unix://" + str(sock)
    tools = tmp / "test tools"
    tools.mkdir()
    editor = tools / "zed"
    editor.write_text('#!/bin/sh\nprintf "%s\\0" "$@" > "$HOME/selected"\n')
    editor.chmod(0o755)
    for name in ("open", "winc"):
        stub = tools / name
        stub.write_text(editor.read_text().replace("/selected", "/" + name + "-args"))
        stub.chmod(0o755)
    env = dict(os.environ, PATH=f"{tools}:{os.environ['PATH']}", TMPDIR=str(tmp), XDG_CACHE_HOME=str(tmp / "cache"),
               VISUAL="false", EDITOR="false", HOME=str(tmp), XDG_CONFIG_HOME=str(tmp / "config"),
               XDG_STATE_HOME=str(tmp / "state"))
    for key in ("REX_BLOCK", "REX_SERVER", "REX_CLIENT", "REX_CONFIG", "NO_COLOR"):
        env.pop(key, None)

    env.update(REX_SERVER=endpoint, REX_CONFIG=str(config))

    def plugin(*args):
        return output(cli, *args, env=env)

    def rex(*args):
        return output("rex", "-S", endpoint, "--autostart=false", *args, env=env)

    def query(*args):
        return json.loads(rex(*args))

    peer = None
    server = subprocess.Popen(["rex", "server", "run", "--listen", endpoint,
                               "--state-dir", tmp / "rex", "--config", config,
                               "--restore=false", "--log-level", "warn"], env=env)
    try:
        eventually(sock.exists, "test Rex server did not start")
        plugin("setup")
        managed = config.read_bytes()
        # A user may add lines on either side of the original plugin section.
        for newline in (b"\n", b"\r\n"):
            before = b"-- user settings" + newline
            after = b'rex.bind("alt+x", "pane.zoom")' + newline
            config.write_bytes(before + managed.replace(b"\n", newline) + after)
            rex("config", "reload")
            plugin("setup")
            assert config.read_bytes().startswith(before) and config.read_bytes().endswith(after)
            assert ["alt+x"] in [x["keys"] for x in query("keymap", "--json")["bindings"]]
            plugin("unset")
            assert config.read_bytes() == before + after, "setup/unset modified unrelated lines"
        config.write_bytes(managed)
        plugin("unset")
        assert not config.exists()
        # Older releases inserted one LF when appending to an existing config.
        for original in (b"", b"-- old", b"-- old\n", b"-- old\r\n"):
            legacy = managed.replace(b"rex-plugin new >>>", b"rex-plugin append >>>")
            config.write_bytes(original + (b"\n" if original else b"") + legacy)
            plugin("setup")
            plugin("unset")
            assert config.read_bytes() == original
            config.unlink()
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
        for flags in [("--editor",), ("--editor", "vim"), ("--editor=winc", "--editor", "zed")]:
            failed = subprocess.run([cli, "setup", *flags], env=env, capture_output=True, timeout=5)
            assert failed.returncode and config.read_text() == installed
        plugin("setup")
        assert config.read_text() == installed
        plugin("unset")
        assert config.read_text() == original
        plugin("setup", "--editor", "zed")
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

        def launch(key, directory=repo):
            # A client resolves the binding first, then submits the named action.
            action = next(b["action"] for b in keymap["bindings"] if b["keys"] == [key])
            request = dict(action=action, block_id=pane, origin="key")
            result = query("api", "call", "-s", sid, "client.action", json.dumps(request))["result"]
            block = result["block_ids"][0]
            view = window()
            layer = next(l for l in view["layers"] if l["layer_id"] == result["layer_id"])
            assert layer["kind"] == "floating" and view["focused_block_id"] == block
            assert layer["blocks"][0]["flavor"] == "com.superlogical.terminal.shell"
            eventually(lambda: cwd(block) == directory, "wrong popup directory")
            assert layer["blocks"][0]["host_id"] == view["layers"][0]["blocks"][0]["host_id"]
            return block

        def capture(block):
            return rex("capture", "-b", block, "--trim")

        def set_theme(block, scheme, extended=False):
            light = scheme == "light"
            colors = dict(scheme=scheme, foreground="#242122" if light else "#f6fffa",
                          background="#fff8f1" if light else "#141820",
                          palette=["4=#2057bb" if light else "4=#85baff"])
            if extended:
                colors["palette"] += (["231=#202328", "233=#ebebec"] if light else
                                      ["231=#e7edf3", "233=#1d2025"])
            rex("block", "call", "-b", block, "set_theme", json.dumps(colors))

        def vt(block):
            return rex("capture", "-b", block, "--format=vt", "--trim")

        def check_finder_theme(block, marker, extended=True):
            # Change Rex's palette only, with the same process and selection.
            for scheme, blue in (("light", "20/57/bb"), ("dark", "85/ba/ff")):
                set_theme(block, scheme, extended)
                frame = query("block", "call", "-b", block, "format",
                              '{"format":"vt","extra_palette":true,"trim":true}')["content"]
                assert f"]4;4;rgb:{blue}" in frame
                assert marker in capture(block)
                check_palette(frame, extended)
                row = next(line for line in frame.splitlines() if "▌" in line)
                assert "\033[7m" not in row.split("│")[0], "selection should not invert the terminal"
                assert "38;5;4m" in frame, "missing Rex blue"
                if extended:
                    shade = "eb/eb/ec" if scheme == "light" else "1d/20/25"
                    assert f"]4;233;rgb:{shade}" in frame and "48;5;233m" in frame

        def check_git_theme(block):
            # Both Merino selection tints must appear without restarting LazyGit.
            for scheme in ("light", "dark", "light"):
                code = "48;2;230;239;252m" if scheme == "light" else "48;2;20;33;52m"
                set_theme(block, scheme)
                eventually(lambda: code in vt(block), f"LazyGit missed the {scheme} theme change")

        def close(block, key):
            rex("send-key", "-b", block, key)
            eventually(lambda: len(window()["layers"]) == 1, "popup did not close")
            assert window()["focused_block_id"] == pane

        # Change directory after opening the pane, before triggering either shortcut.
        rex("send", "-b", pane, "cd \"sample repo\"")
        rex("send-key", "-b", pane, "enter")
        eventually(lambda: cwd(pane) == repo, "test pane did not change directory")
        set_theme(pane, "light", extended=True)
        files = launch("alt+f")
        eventually(lambda: "Files ›" in capture(files), "fzf did not start")
        eventually(lambda: "▸ src/" in capture(files), "missing root folder")
        check_finder_theme(files, "▸ src/")
        rex("send-key", "-b", files, "right")
        eventually(lambda: "▸ inner folder/" in capture(files), "folder did not expand")
        rex("send-key", "-b", files, "down", "enter")
        eventually(lambda: "▾ inner folder/" in capture(files), "Enter did not expand folder")
        rex("send-key", "-b", files, "left")
        eventually(lambda: "▸ inner folder/" in capture(files), "folder did not collapse")
        rex("send", "-b", files, "nested.rsX")
        rex("send-key", "-b", files, "backspace")
        eventually(lambda: "fn sample" in capture(files), "recursive search missed hidden subtree")
        check_finder_theme(files, "fn sample")
        frame = vt(files)
        assert "38;5;1mfn" in frame and "38;5;5msample" in frame, "bat theme missing"
        assert "\033[4m\033[38;5;111m" in frame, "search match missing its underline and accent"
        rex("send-key", "-b", files, "ctrl+u")
        eventually(lambda: "▾ src/" in capture(files), "tree state was lost after search")
        rex("send", "-b", files, "long.txt")
        eventually(lambda: "TailToken" in capture(files), "long line was clipped")
        rex("send-key", "-b", files, "ctrl+r")
        eventually(lambda: "│" in capture(files).splitlines()[0] and "TailToken" in capture(files),
                   "side-by-side layout or wrapping failed")
        def press(*keys):
            rex("send-key", "-b", files, *keys)

        def visible(text):
            eventually(lambda: text in capture(files), f"expected {text!r} in finder")

        def first_line():
            top = capture(files).splitlines()
            match = top and re.search(r"Line-(\d+)", top[0])
            return int(match.group(1)) if match else 0

        press("tab")
        visible("Esc/Tab back")
        visible("TailToken")
        assert "Search ›" not in capture(files)
        press("esc")
        visible("Search › long.txt")
        visible("TailToken")

        press("ctrl+u")
        visible("▾ src/")
        rex("send", "-b", files, "scroll.txt")
        visible("Line-001")
        press("shift+down")
        eventually(lambda: "Line-002" in capture(files) and "Line-001" not in capture(files),
                   "native fzf preview scrolling failed")
        press("tab")
        visible("Esc/Tab back")
        eventually(lambda: first_line() == 1, "reader did not start at the top")
        press("down")
        eventually(lambda: first_line() == 2, "reader did not scroll one line")
        press("k")
        eventually(lambda: first_line() == 1, "reader did not scroll back")
        press("pagedown")
        eventually(lambda: first_line() > 10, "reader did not page down")
        page = first_line()
        press("pageup")
        eventually(lambda: first_line() == 1, "reader did not page up")
        press("d")
        eventually(lambda: 1 < first_line() < page, "half-page down failed")
        press("u")
        eventually(lambda: first_line() == 1, "half-page up failed")
        press("end")
        visible("Line-200")
        press("home")
        eventually(lambda: first_line() == 1, "home failed")
        press("g")
        visible("Go to line")
        rex("send", "-b", files, "771")
        visible("Go to line › 771")
        press("backspace")
        eventually(lambda: "Go to line › 77" in capture(files) and "771" not in capture(files),
                   "Backspace did not edit the line prompt")
        press("enter")
        eventually(lambda: first_line() == 77, "line number jump failed")
        press("g")
        visible("Go to line")
        press("esc")
        eventually(lambda: "Go to line" not in capture(files) and first_line() == 77,
                   "Escape must cancel the line prompt first")
        press("tab")
        visible("Search › scroll.txt")
        visible("Line-002")
        press("backspace")
        eventually(lambda: "scroll.tx " in capture(files), "Backspace after Tab did not edit the query")
        press("ctrl+u")
        visible("▾ src/")
        print("PASS: tree, search, wrapping, Tab, Escape, scrolling, paging and line jumps")
        rex("send", "-b", files, "touch")
        eventually(lambda: "SparklingQuartz" in capture(files), "no Markdown preview")
        press("tab")
        visible("Esc/Tab back")
        visible("SparklingQuartz")
        check_finder_theme(files, "SparklingQuartz")
        assert "38;5;4m" in vt(files), "heading must reference the terminal palette"
        press("esc")
        visible("Search › touch")
        press("tab")
        visible("Esc/Tab back")
        visible("SparklingQuartz")
        close(files, "enter")
        selected = tmp / "selected"
        assert selected.read_bytes().split(b"\0") == [b"--", bytes(repo), bytes(next(repo.glob("*.MD"))), b""]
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
        press("tab")
        visible("Esc/Tab back")
        visible("row1")
        check_finder_theme(files, "row1")
        assert "Search ›" not in capture(files)
        press("esc")
        visible("Search › report.csv")
        eventually(lambda: divider() == 61, "Escape did not restore the resized layout")
        def resize(cols):
            rex("block", "call", "-b", files, "resize", json.dumps({"columns": cols, "rows": 30}))
        resize(180)
        eventually(lambda: divider() > 35, "wide finder did not use side-by-side panes")
        press("tab")
        visible("Esc/Tab back")
        resize(65)
        press("esc")
        visible("Search › report.csv")
        eventually(lambda: divider() == 0, "narrow finder should stack the preview below the list")
        resize(180)
        eventually(lambda: divider() > 35, "wider finder did not restore the side preview")
        press("tab")
        visible("Esc/Tab back")
        press("esc")
        visible("Search › report.csv")
        resize(65)
        eventually(lambda: divider() == 0, "resize after returning retained a fixed width")
        close(files, "esc")
        assert selected.read_bytes().split(b"\0") == [b"--", bytes(repo), bytes(next(repo.glob("*.MD"))), b""]
        # Rapid moves must not let an older, slower highlighter replace the selection.
        for stem in ("a", "b"):
            (repo / f"large-{stem}.py").write_text(
                f"# Start{stem}Selected\n" + "def fn(x): return x + 1\n" * 6000 + f"# Tail{stem}Selected\n")
        files = launch("alt+f")
        visible("Files ›")
        rex("send", "-b", files, "large-a")
        visible("StartaSelected")
        press("tab")
        visible("Esc/Tab back")
        press("pagedown")
        def top_number():
            match = re.match(r"\s*(\d+) ", capture(files).splitlines()[0])
            return int(match.group(1)) if match else 0
        eventually(lambda: top_number() > 1, "could not scroll during render")
        anchor = top_number()
        visible("/6002")
        assert top_number() == anchor, "completing the preview reset the scroll position"
        check_finder_theme(files, "/6002")
        assert top_number() == anchor, "theme change reset the reading position"
        press("esc")
        visible("Search › large-a")
        press("backspace")
        visible("Search › large- ")
        visible("large-b.py")
        visible(f"{anchor}/6002")
        press("down", "up", "down")
        visible("StartbSelected")
        press("tab")
        visible("Esc/Tab back")
        visible("StartbSelected")
        press("down", "down", "down")
        eventually(lambda: top_number() == 4, "early line scroll failed")
        visible("/6002")
        assert top_number() == 4, "line scroll changed when the rest of the file arrived"
        press("end")
        visible("TailbSelected")
        assert "TailaSelected" not in capture(files)
        press("g")
        visible("Go to line")
        rex("send", "-b", files, "1500")
        press("enter")
        eventually(lambda: "1500 " in capture(files).splitlines()[0], "jump in full preview failed")
        assert window()["focused_block_id"] == files
        assert not selected.read_bytes().endswith(b"large-b.py\0")
        close(files, "enter")
        assert selected.read_bytes().split(b"\0") == [b"--", bytes(repo), bytes(repo / "large-b.py"), b""]
        eventually(lambda: not list(tmp.glob("rex-plugin*")), "preview data survived opening Zed")
        files = launch("alt+f")
        visible("Files ›")
        rex("send", "-b", files, "nested.rs")
        visible("fn sample")
        close(files, "enter")
        assert selected.read_bytes().split(b"\0")[2] == bytes(repo / "src" / "inner folder" / "nested.rs")
        print("PASS: rapid selection, completed large preview, jump and Enter from both layouts")

        # Explicit editor selection is replaced by the system opener on plain setup.
        for args, name in [(("--editor=winc",), "winc"), ((), "open")]:
            plugin("setup", *args)
            files = launch("alt+f")
            visible("Files ›")
            rex("send", "-b", files, "touch")
            visible("SparklingQuartz")
            if name == "winc":
                press("tab")
                visible("Esc/Tab back")
            close(files, "enter")
            prefix = [b"--", bytes(repo)] if name == "winc" else []
            assert (tmp / (name + "-args")).read_bytes().split(b"\0") == [
                *prefix, bytes(next(repo.glob("*.MD"))), b""]
        print("PASS: Winc project and file, reset to system opener")

        git = launch("alt+g")
        eventually(lambda: "sample repo" in capture(git), "wrong LazyGit repository")
        check_git_theme(git)
        print("PASS: live Rex theme changes in finder, previews and LazyGit")
        close(git, "esc")
        print("PASS: local Zed project/file arguments, focus and LazyGit Escape")

        def forced_close(block, temp_root):
            # Observe only this isolated PTY and its descendants. Never kill by name.
            pid = query("block", "call", "-b", block, "process")["child"]["pid"]

            def processes():
                return [tuple(map(int, line.split())) for line in
                        output("ps", "-axo", "pid=,ppid=,pgid=").splitlines() if line.strip()]

            tracked = {pid}
            snapshot = processes()
            while True:
                children = {p for p, parent, group in snapshot if parent in tracked or group == pid}
                if children <= tracked:
                    break
                tracked.update(children)
            if "Esc/Tab back" in capture(block):
                names = output("ps", "-axo", "pid=,comm=").splitlines()
                instances = [line for line in names if int(line.split()[0]) in tracked
                             and Path(line.split(maxsplit=1)[1]).name == "fzf"]
                assert len(instances) == 1, instances
            rex("block", "close", block)
            eventually(lambda: not any(p in tracked or group == pid for p, _, group in processes()),
                       "child process survived closing its block")
            eventually(lambda: not list(temp_root.glob("rex-plugin*")), "temporary files survived close")
            eventually(lambda: len(window()["layers"]) == 1, "floating layer survived close")
            assert window()["focused_block_id"] == pane

        files = launch("alt+f")
        visible("Files ›")
        press("tab")
        visible("Esc/Tab back")
        forced_close(files, tmp)
        print("PASS: forced close of single-process fzf, child processes and temporary files")

        # Switch Homebrew's opt link underneath the running server. Record
        # actual Lua loads separately from each invocation of the shortcut.
        prefix = tmp / "brew prefix"
        opt = prefix / "opt/rex-plugin"
        opt.parent.mkdir(parents=True)
        cli = prefix / "bin/rex-plugin"
        cli.parent.mkdir()
        loads = prefix / "loads"

        def upgrade(version):
            package = prefix / "Cellar/rex-plugin" / version
            shutil.copytree(ROOT / "bin", package / "bin")
            shutil.copytree(LIB, package / "libexec", symlinks=True)
            lua = package / "libexec/launch.lua"
            lua.write_text(f'local log = assert(io.open("{loads}", "a"))\n'
                           f'log:write("{version} ")\nlog:close()\n' + lua.read_text())
            for path, target in [(opt, package), (cli, package / "bin/rex-plugin")]:
                link = prefix / "new"
                link.symlink_to(target)
                link.replace(path)

        upgrade("1")
        output(opt / "bin/rex-plugin", "setup", "--fzf-only", env=env)
        saved = config.read_bytes()
        assert bytes(opt / "libexec/init.lua") in saved
        # A pre-0.8 callback launches files directly without REX_PLUGIN_LIVE.
        generation = query("keymap", "--json")["config"]["generation"]
        legacy = query("new", "Legacy", "-c", str(repo), "--json", "--", str(opt / "libexec/files"))
        old = legacy["initial_windows"][0]["block_ids"][0]
        eventually(lambda: "Files ›" in capture(old), "legacy finder did not open")
        assert query("keymap", "--json")["config"]["generation"] == generation + 1
        assert config.read_bytes() == saved
        rex("kill", legacy["session_id"])

        for option, key, text, version in [("--fzf-only", "alt+f", "Files ›", "2"),
                                           ("--lazygit-only", "alt+g", "sample repo", "3")]:
            flags = ["--editor", "winc"] if key == "alt+f" else []
            plugin("setup", option, *flags)
            saved = config.read_bytes()
            assert bytes(opt / "libexec/init.lua") in saved
            previous = query("keymap", "--json")
            assert [b["keys"] for b in previous["bindings"]] == [[key]]
            loads.write_text("")
            upgrade(version)
            for attempt in range(2):
                block = launch(key)
                eventually(lambda: text in capture(block), "failed to open after upgrade")
                if flags and attempt == 1:
                    rex("send", "-b", block, "nested.rs")
                    eventually(lambda: "fn sample" in capture(block), "no code after upgrade")
                    close(block, "enter")
                    assert (tmp / "winc-args").read_bytes().split(b"\0")[2].endswith(b"/nested.rs")
                else:
                    close(block, "esc")
            assert loads.read_text().split() == [version], "must load once per upgrade"
            assert config.read_bytes() == saved and query("keymap", "--json") == previous
        plugin("setup")
        installed = config.read_text()
        print("PASS: live Homebrew upgrades, single-tool choices and unchanged Rex configuration")

        # Use two real host IDs. Never call a user's remote server or their Zed.
        remote = tmp / "peer"
        remote.mkdir()
        workspace = remote / "remote work #1"
        output("git", "init", "-q", "-b", "main", workspace)
        target = workspace / "A's 中文 100% #?.md"
        target.write_text("# RemoteQuartz\n")
        (workspace / "z-arrival.txt").write_text("Delayed match\n")
        peer_sock = remote / "peer.sock"
        peer_uri = "unix://" + str(peer_sock)
        peer_env = dict(env, HOME=str(remote), TMPDIR=str(remote), REX_SERVER=peer_uri, XDG_CACHE_HOME=str(remote / "cache"),
                        XDG_CONFIG_HOME=str(remote / "config"), XDG_STATE_HOME=str(remote / "state"),
                        REX_CONFIG=str(remote / "empty.lua"))
        # Simulate a peer with a different Perl location from Homebrew on the Mac.
        remote_bin = remote / "target tools"
        remote_bin.mkdir()
        interpreter = remote_bin / "perl"
        interpreter.write_text('#!/bin/sh\necho "$1" >> "$HOME/perl-argv"\nexec "' +
                               shutil.which("perl") + '" "$@"\n')
        interpreter.chmod(0o755)
        # Hold the recursive scan until the test has sent Tab on an empty list.
        gate = remote / "hold-scan"
        scanner = remote_bin / "fd"
        scanner.write_text(
            '#!/bin/sh\nif [ "$1" = -0 ]; then\n'
            '  while [ -f "$HOME/hold-scan" ]; do sleep 0.02; done\n'
            'fi\nexec "$REAL_FD" "$@"\n'
        )
        scanner.chmod(0o755)
        peer_env["REAL_FD"] = shutil.which("fd")
        peer_env["PATH"] = str(remote_bin) + ":" + peer_env["PATH"]
        peer = subprocess.Popen(["rex", "server", "run", "--listen", peer_uri,
                                 "--config", peer_env["REX_CONFIG"], "--state-dir", remote / "rex",
                                 "--restore=false", "--log-level", "warn"], env=peer_env)
        eventually(peer_sock.exists, "second Rex server did not start")
        identity = json.loads(output("rex", "-S", peer_uri, "--autostart=false",
                                     "whoami", "--json", env=peer_env))["host_id"]
        assert identity != query("whoami", "--json")["host_id"]
        host = dict(label="Work Host", endpoints=[peer_uri], host_id=identity)
        host_id = query("api", "call", "hosts.put", json.dumps({"host": host}))["host"]["id"]
        config.write_text('rex_plugin_ssh = { ["Work Host"] = "dev@my-alias:2222" }\n' + installed)
        rex("config", "reload")
        session = query("new", "Peer", "--host", host_id, "-c", str(workspace),
                        "--json", "--", "/bin/sh")
        sid = session["session_id"]
        pane = session["initial_windows"][0]["block_ids"][0]
        assert query("block", "inspect", pane, "--json")["block"]["host_id"] == identity
        previous = query("keymap", "--json")
        loads.write_text("")
        upgrade("4")
        files = launch("alt+f", workspace)
        visible("RemoteQuartz")
        assert loads.read_text().split() == ["4"]
        check_finder_theme(files, "RemoteQuartz", extended=False)
        assert "# RemoteQuartz" not in capture(files), "remote Markdown fell back to plain text"
        assert any(line.endswith("/tree") for line in (remote / "perl-argv").read_text().splitlines())
        def early_tab(query_text):
            gate.touch()
            rex("send", "-b", files, query_text)
            visible(f"Search › {query_text}")
            eventually(lambda: "0/" in capture(files).splitlines()[0], "search did not start empty")
            press("tab")

        early_tab("arrival")
        time.sleep(0.1)  # Keep the scanner paused until fzf has processed the keystroke.
        gate.unlink()
        visible("Esc/Tab back")
        visible("Delayed match")
        press("esc")
        visible("Search › arrival")
        press("ctrl+u")
        visible("Files ›")
        # A deferred request belongs to the query that received Tab.
        early_tab("arri")
        rex("send", "-b", files, "val")
        visible("Search › arrival")
        gate.unlink()
        visible("Delayed match")
        visible("Search › arrival")
        # A completed query with no matches must not open the next query.
        rex("send", "-b", files, "X")
        visible("0/2")
        press("tab")
        press("backspace")
        visible("Delayed match")
        visible("Search › arrival")
        press("ctrl+u")
        visible("Files ›")
        early_tab("arrival")
        close(files, "esc")
        gate.unlink()
        assert not (remote / "selected").exists()
        print("PASS: early Tab, changed query, no matches and Escape during the scan")

        set_theme(pane, "light", extended=True)
        (workspace / "theme.rs").write_text("fn remote_color() {}\n")
        files = launch("alt+f", workspace)
        visible("RemoteQuartz")
        rex("send", "-b", files, "theme.rs")
        visible("fn remote_color")
        check_finder_theme(files, "fn remote_color")
        assert "38;5;5mremote_color" in vt(files), "remote bat theme missing"
        press("tab")
        visible("Esc/Tab back")
        forced_close(files, remote)
        git = launch("alt+g", workspace)
        eventually(lambda: "remote work" in capture(git), "remote LazyGit failed")
        check_git_theme(git)
        close(git, "esc")
        git = launch("alt+g", workspace)
        eventually(lambda: "remote work" in capture(git), "remote LazyGit failed to reopen")
        forced_close(git, remote)
        assert loads.read_text().split() == ["4"] and query("keymap", "--json") == previous

        # Stand in for the Rex App's URL handler. Verify both paths, in order.
        relay = remote / "bin"
        relay.mkdir()
        stub = relay / "rex"
        stub.write_text(editor.read_text())
        stub.chmod(0o755)
        args_env = dict(peer_env, PATH=f"{relay}:{peer_env['PATH']}", REX_PLUGIN_SSH="dev@my-alias:2222",
                        REX_PLUGIN_EDITOR="zed")
        output(LIB / "edit", target.name, env=args_env, cwd=workspace)
        urls = ["zed://ssh/dev@my-alias:2222" + quote(str(path)) for path in (workspace, target)]
        assert (remote / "selected").read_bytes().decode().split("\0") == [
            "--autostart=false", "open", *urls, ""]
        output(LIB / "edit", target.name, env=dict(args_env, REX_PLUGIN_EDITOR="default"), cwd=workspace)
        assert (remote / "selected").read_bytes().decode().split("\0") == [
            "--autostart=false", "open", str(target), ""]
        plugin("setup", "--fzf-only", "--editor", "winc")
        local_result = tmp / "winc-args"
        local_result.unlink()
        files = launch("alt+f", workspace)
        visible("RemoteQuartz")
        close(files, "esc")
        assert not local_result.exists()
        files = launch("alt+f", workspace)
        visible("RemoteQuartz")
        press("tab")
        visible("Esc/Tab back")
        close(files, "enter")
        eventually(local_result.exists, "Winc did not open on the configuration host")
        assert local_result.read_bytes().decode().split("\0") == [
            "ssh://dev@my-alias:2222" + quote(str(workspace)),
            "ssh://dev@my-alias:2222" + quote(str(target)) + ":1", ""]
        # A multi-line selection record must survive a narrow Rex split.
        deep = workspace / ("a" * 190) / ("b" * 190) / ("c" * 190) / "deep.txt"
        deep.parent.mkdir(parents=True)
        deep.write_text("DeepQuartz\n")
        local_result.unlink()
        files = launch("alt+f", workspace)
        visible("Files ›")
        rex("send", "-b", files, "deep.txt")
        visible("DeepQuartz")
        close(files, "enter")
        eventually(local_result.exists, "long Winc path was truncated")
        assert local_result.read_bytes().decode().split("\0")[1] == "ssh://dev@my-alias:2222" + quote(str(deep)) + ":1"
        print("PASS: Rex remote default, Zed and Winc, including full preview and long SSH paths")
        rex("kill", sid)
        print("PASS: second Rex host, host routing, Zed SSH URLs, remote Esc and forced close")
    finally:
        server.terminate()
        server.wait(timeout=8)
        if peer is not None:
            peer.terminate()
            peer.wait(timeout=8)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="rex-plugin-", dir="/tmp") as directory:
        tmp = Path(directory).resolve()
        repo = tmp / "sample repo"
        output("git", "init", "-q", "-b", "main", repo)
        check_preview(repo)
        check_remote_assets(tmp)
        check_rex(tmp, repo)
