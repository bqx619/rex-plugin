# Rex Plugin

Open a file finder or LazyGit in a floating [Rex](https://www.superlogical.com/rex) terminal without leaving the current tab. Both shortcuts use the foreground directory of the terminal pane that triggered them, including after a `cd`.

| Shortcut on Mac | Action | Controls |
| --- | --- | --- |
| **⌥ F** | Browse a directory tree with live previews | Type to search, Tab for a full preview, Enter for Zed, Esc to cancel |
| **⌥ G** | Open LazyGit in the current project | Esc backs out of a dialog and closes LazyGit at the top level. The q key also quits |

Each shortcut creates a native Rex terminal block in a floating layer of the source window. Tab expands the preview inside the same block. When the program exits, the block closes. LazyGit receives its own configuration overlay, leaving your normal LazyGit settings intact. Both actions are also available under **Rex Plugin** in the command palette.

## Install

Install on the Mac running Rex. The `rex` and `zed` commands must be on your PATH. Tested on macOS with Rex Server `1.1.0-preview.4`, fzf `0.77.0` and Homebrew 7. If your existing Zed installation already provides the CLI, skip the cask install.

```sh
brew install --cask zed
brew tap bqx619/tap
brew trust --formula bqx619/tap/rex-plugin
brew install bqx619/tap/rex-plugin
rex-plugin setup
```

On older Homebrew versions without `brew trust`, skip that line. The formula checks for the Zed CLI and installs fzf, fd, LazyGit, Glow, xan and bat.

### Configure or remove

`rex-plugin setup` adds a marked section to your Rex `init.lua`, checks the file, reloads Rex and verifies the bindings. Run it again after upgrades. To activate only one tool, use `rex-plugin setup --fzf-only` or `rex-plugin setup --lazygit-only`. A plain `setup` enables both again.

The defaults avoid the [Rex for Mac shortcuts](https://www.superlogical.com/rex/docs/reference/mac-actions). Setup checks the server keymap and block shortcuts for conflicts and restores the previous file if activation fails. Shortcuts recorded in an individual client can override the server configuration. See [Rex shortcut resolution](https://www.superlogical.com/rex/docs/customize/keyboard-shortcuts) if a client behaves differently.

To remove all Rex Plugin settings and refresh Rex, run the following command **before** uninstalling the formula. It preserves configuration outside the managed section.

```sh
rex-plugin unset
```

To remove the package too, run `brew uninstall rex-plugin`.

## File finder

With an empty query the left pane shows the current directory, folders first. Expand only the branches you need. Typing switches to recursive file search with `fd` and fzf, including files in collapsed folders. Clear the query to restore your expanded tree. Hidden files are included. Both views skip `.git`, `node_modules`, `target` and `.venv`.

| Control | Action |
| --- | --- |
| ↑ / ↓ | Select a file or folder |
| → / ← | Expand a folder or collapse it or its parent. While searching, move the text cursor |
| Enter or double-click | Toggle the selected folder or open the file in Zed |
| Tab | Fill the floating block with the selected preview |
| Drag the divider | Resize the list and preview within the floating block |
| Ctrl + R | Cycle through 75% right, 45% right, 65% below and the default 60% right. The default moves below in narrow terminals |
| Shift + ↑ / ↓ | Scroll the preview one line without moving the selection |
| Page Up / Page Down | Scroll the preview by one page |
| Esc | Close the finder |

### Full preview

Press **Tab** on a file or folder. The same fzf process expands the current preview without switching terminal screens. **Esc**, **Tab** or **q** returns to the same query, selection, expanded folders and split size.

| Control | Action |
| --- | --- |
| Enter | Open the selected file and its project in Zed. On a folder, return to the tree |
| ↑ / ↓ or k / j | Scroll one line |
| Page Up / Page Down or b / Space | Scroll one page |
| u / d | Scroll half a page up or down |
| Home / End | Jump to the top or bottom |
| g, then a line number and Enter | Go to a line in the rendered preview. Esc cancels the line prompt |

[The fzf manual](https://github.com/junegunn/fzf/blob/v0.77.0/man/man1/fzf.1) lists Shift + ↑ and Shift + ↓ as the default preview scroll keys. Rex Plugin binds the paging and navigation actions and adds the line prompt.

Both views wrap long lines and preview up to 256 KiB. Large code and text previews show the first 16 KiB immediately. After the cursor stays on one file for 160 ms, a background render fills in the remaining sample. Moving to another file cancels that work. Preview data lives in a private temporary directory that the finder removes when it exits. For code and plain text, the displayed line numbers correspond to the source. Markdown and tables use rendered lines. Open the original in your editor to read past the preview limit.

| Content | Renderer |
| --- | --- |
| Code, configuration and plain text | `bat` with line numbers and syntax highlighting |
| Markdown, MDX | `glow` with image loading disabled |
| CSV, TSV | `xan` for up to 100 rows. If columns or cells would be omitted, the preview switches to vertical records or the original text |

## Opening projects in Zed

Enter opens the pane directory as the project and the selected file inside it. On the local machine the plugin calls `zed -- "$directory" "$file"`. The root stays at the directory where you launched the finder, even when you select a file several folders down.

### Other Rex hosts

Use a Rex remote session or a pane created with `--host`. The floating block runs on the source host. An ordinary `ssh` process inside a local shell does not make that shell a Rex remote block.

- The target needs a POSIX shell and the tool you launch. For LazyGit use a version with `--override-config-file`. For the finder use fzf and Perl. With fzf 0.77+ and fd you get the full tree and reader. Older fzf or missing fd selects a flat search. Debian's `fdfind` and `batcat` names are supported. Missing preview renderers fall back to text.
- The launcher supplies small helper scripts through the Rex terminal command. It writes them in a private temporary directory for the block lifetime. There is no remote package install or permanent watcher. The target needs an executable temporary directory.
- Remote Enter uses `rex open` to send two [Zed SSH links](https://zed.dev/docs/remote-development) to the client in order, first the pane directory and then the selected file. The file stays on the host. Rex Remote Control must be enabled on the client, and Zed must be able to reach the same account over SSH. Zed can prompt for SSH authentication and install its own server on first use.
- An SSH endpoint from Rex takes precedence over the Rex host label. Otherwise the label should resolve as an SSH alias on your Mac. To override either, define `rex_plugin_ssh` **above** the generated section of your Rex `init.lua` and run `rex config reload`. Keys can be Rex host labels or host IDs. Values are SSH aliases or `[user@]host[:port]`. Keep credentials in your local SSH configuration.

```lua
rex_plugin_ssh = {
  ["Work Host"] = "work-ssh",
  ["Lab"] = "dev@lab.example.org:2222",
}
```

## Development

The Lua module queries the source terminal block and creates a floating terminal through `session.new_layer`. Small scripts connect fzf to the renderers and editor. The repository uses [these development guidelines](AGENTS.md) in Chinese.

With the tools above, Perl and Python 3 installed, run `python3 tests/check.py`. The tests start two isolated Rex servers, inspect block placement and process cleanup, and capture Zed arguments and remote URLs without opening a desktop app or contacting your hosts. To test a Homebrew installation instead, set `REX_PLUGIN_PREFIX` to the output of `brew --prefix rex-plugin`.

### Measuring preview latency

Run `python3 tests/latency.py` to measure median Tab, Esc and selection-to-first-preview times in a 120 × 32 pseudo-terminal. Pass another checkout or installed prefix as the argument to compare versions using the same sample data. The benchmark uses 4 KiB and 255 KiB Python fixtures and measures terminal output. It excludes GUI drawing and network latency.

## License

[MIT](LICENSE)
