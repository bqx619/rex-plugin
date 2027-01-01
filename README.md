# Rex Plugin

Open a file finder or LazyGit in a floating [Rex](https://www.superlogical.com/rex) or [Herdr desktop](#herdr-desktop) terminal without leaving the current tab. Both shortcuts use the foreground directory of the terminal pane that triggered them, including after a `cd`.

| Shortcut on Mac | Action | Controls |
| --- | --- | --- |
| **⌥ F** | Browse a directory tree with live previews | Type to search, Tab for a full preview, Enter to open, Esc to cancel |
| **⌥ G** | Open LazyGit in the current project | Esc backs out of a dialog and closes LazyGit at the top level. The q key also quits |

In Rex, each shortcut creates a native terminal block in a floating layer of the source window. Tab expands the preview inside the same block. When the program exits, the block closes. LazyGit receives its own configuration overlay, leaving your normal LazyGit settings intact. Both Rex actions are also available under **Rex Plugin** in the command palette.

## Appearance

Choose Light, Dark or Auto in Rex. The finder and previews follow the terminal palette, including cached code in the full reader. Switching appearance keeps your query, selection, split and scroll position.

![File tree and code preview in Merino Light and Merino Dark](https://raw.githubusercontent.com/bqx619/rex-plugin/main/docs/appearance/finder.png)

The colors are tuned for Merino Light and Merino Dark. Blue marks folders and the current row. The selected search result underlines matching letters. With Rex's [extended theme palette](https://www.superlogical.com/rex/docs/reference/mac-settings#themes) enabled, a soft gray band highlights the row. The finder checks this setting when it opens. Reopen it after toggling the extended palette.

Code and Markdown use the same colors for keywords, functions, strings and numbers. Tables keep text neutral and distinguish numbers from booleans. LazyGit uses [terminal color detection](https://github.com/jesseduffield/lazygit/blob/v0.69.0/docs/Config.md#themes-for-dark-and-light-backgrounds) to switch between two selection tints. External diff tools keep their own colors.

[Compare the finder, reader, Markdown, tables and LazyGit in both themes](https://github.com/bqx619/rex-plugin/tree/main/docs/appearance).

## Install

**No editor or editor CLI is required for installation or default setup.** Install on the Mac running the desktop app. For Rex, put `rex` on your PATH. For Herdr only, replace the final command with `rex-plugin setup --herdr`.

```sh
brew tap bqx619/tap
brew trust --formula bqx619/tap/rex-plugin
brew install bqx619/tap/rex-plugin
rex-plugin setup
```

On older Homebrew versions without `brew trust`, skip that line. The formula installs fzf, fd, LazyGit, Glow, xan and bat. Enter opens each file in its system default application. You can [choose an editor](#opening-files) later without reinstalling.

## Herdr desktop

Open [Herdr App](https://github.com/herdrdev/herdr-app) once so it creates its default keys. Put `herdr-app` and `hc` on your PATH. With the same Homebrew formula installed, run

```sh
rex-plugin setup --herdr
```

This targets the desktop app's [mods and keyboard settings](https://github.com/herdrdev/herdr-app/blob/v0.1.21/defaults/AGENTS.md#keys-keysjson). Herdr's separate terminal multiplexer uses a different configuration. No Rex installation is required for Herdr. Tested with Herdr App 0.1.21 and herdr-core 0.1.23 on Apple Silicon.

- Focus a terminal and press **⌥ F** or **⌥ G**. The popup occupies 90% of the window. It uses the active terminal directory and machine, the Herdr terminal palette and the same controls as in Rex. Use the title bar's **×** to stop the popup. Escape stays with the running tool.
- On keyboards where Option types characters, set **Settings → Keyboard → Option as Alt** to the desired side. Setup leaves this preference alone.
- Use `rex-plugin setup --herdr --fzf-only` or `rex-plugin setup --herdr --lazygit-only` for one tool. Run `rex-plugin unset --herdr` to remove the Herdr integration. The Rex commands remain independent. Remove both integrations before uninstalling the shared package if you enabled both.
- Setup checks the mods with `herdr-app check`, refuses shortcut conflicts and uses the app's live reload. It manages two personal mods and entries in `keys.json` under `$HERDR_APP_HOME` (default `~/.config/herdr-app`). Herdr treats modified key files as personal on app upgrades. Unset restores the original default bytes when no other edits intervene.
- Use `brew upgrade` normally. The mods link to the Homebrew `opt` path. Open a new popup for the updated helpers.

For a remote Herdr space, install the terminal tools on that machine and make `hc` available there. The plugin sends temporary helpers through herdr-core. Enter returns the selected path to the Mac. The system opener downloads a copy using `hc exec` and `dd`. For optional SSH editing, the local Herdr machine registry supplies the destination. For a custom `hc machine add --via` connection, configure a matching SSH alias using the machine name.

## Upgrade

Once the shortcuts are configured, run `brew upgrade` as usual, or `brew upgrade bqx619/tap/rex-plugin` to upgrade just this formula. Open a new finder or LazyGit block to use the update. Configurations from v0.9.1 or earlier use the system default. To keep a specific editor, [choose it during setup](#opening-files).

The shortcuts check Homebrew's `opt` link on launch and load the new Lua code once when the target changes. This works for local and remote panes, preserves single-tool selections and SSH aliases, and needs no background process. Leave `setup` for initial configuration or changing which tools are enabled.

**Moving from rex-plugin v0.7.0 or earlier** — If Rex still has the old plugin loaded, the first local finder launch asks Rex to reload its configuration once. If you only use LazyGit or remote panes, automatic updates activate the next time the server reads its configuration. To activate them immediately in that case, run `rex config reload` on the configuration host. The plugin never edits the configuration during an upgrade.

### Configure or remove

`rex-plugin setup` adds a marked section to your Rex `init.lua`, checks the file, reloads Rex and verifies the bindings. To activate only one tool, use `rex-plugin setup --fzf-only` or `rex-plugin setup --lazygit-only`. A plain `setup` enables both again.

The defaults avoid the [Rex for Mac shortcuts](https://www.superlogical.com/rex/docs/reference/mac-actions). Setup checks the server keymap and block shortcuts for conflicts and restores the previous file if activation fails. Shortcuts recorded in an individual client can override the server configuration. See [Rex shortcut resolution](https://www.superlogical.com/rex/docs/customize/keyboard-shortcuts) if a client behaves differently.

To remove all Rex Plugin settings and refresh Rex, run the following command **before** uninstalling the formula. It preserves configuration outside the managed section.

```sh
rex-plugin unset
```

To remove the package too, run `brew uninstall rex-plugin`.

## File finder

With an empty query the left pane shows the current directory, folders first. Expand only the branches you need. Typing switches to recursive file search with `fd` and fzf, including files in collapsed folders. Clear the query to restore your expanded tree. Hidden files are included. Both views skip `.git`, `node_modules`, `target` and `.venv`. They also skip paths containing the ESC control character because fzf can strip escape sequences from a filename.

| Control | Action |
| --- | --- |
| ↑ / ↓ | Select a file or folder |
| → / ← | Expand a folder or collapse it or its parent. While searching, move the text cursor |
| Enter or double-click | Toggle the selected folder or open the file |
| Tab | Fill the floating block with the selected preview |
| Drag the divider | Resize the list and preview within the floating block |
| Ctrl + R | Cycle through 75% right, 45% right, 65% below and the default 60% right. The default moves below in narrow terminals |
| Shift + ↑ / ↓ | Scroll the preview one line without moving the selection |
| Page Up / Page Down | Scroll the preview by one page |
| Esc | Close the finder |

### Full preview

Press **Tab** on a file or folder. If the search is still running and has no matches yet, press Tab once. The preview opens when the search finishes with a match. Editing the query cancels the pending request. Esc closes the finder while waiting.

The same fzf process expands the current preview without switching terminal screens. **Esc**, **Tab** or **q** returns to the same query, selection and expanded folders. The split keeps its exact size when the window is unchanged. Resizing the window restores the adaptive layout, with the preview below the list in narrow windows.

| Control | Action |
| --- | --- |
| Enter | Open the selected file. On a folder, return to the tree |
| ↑ / ↓ or k / j | Scroll one line |
| Page Up / Page Down or b / Space | Scroll one page |
| u / d | Scroll half a page up or down |
| Home / End | Jump to the top or bottom |
| g, then a line number and Enter | Go to a line in the rendered preview. Backspace corrects the number and Esc cancels the prompt |

[The fzf manual](https://github.com/junegunn/fzf/blob/v0.77.0/man/man1/fzf.1) lists Shift + ↑ and Shift + ↓ as the default preview scroll keys. Rex Plugin binds the paging and navigation actions and adds the line prompt.

Both views wrap long lines and preview up to 256 KiB. Code and text arrive as a single stream so that scrolling stays in place while rendering finishes. A large file may take longer to show its first lines on the first visit. The finder caches up to four completed large previews in its private temporary directory when Perl’s Digest::SHA module is available. Changing the filename or sampled bytes invalidates the match. Closing the finder removes this directory. For code and plain text, the displayed line numbers correspond to the source. Markdown and tables use rendered lines. Open the original in your editor to read past the preview limit.

| Content | Renderer |
| --- | --- |
| Code, configuration and plain text | `bat` with line numbers and the plugin's Merino theme |
| Markdown, MDX | `glow` with terminal colors and image loading disabled |
| CSV, TSV | `xan` for up to 100 rows. If columns or cells would be omitted, the preview switches to vertical records or the original text |

Homebrew prepares the bat theme and syntax cache during installation. On a remote host, the first code preview builds those assets under `$XDG_CACHE_HOME/rex-plugin` (default `~/.cache/rex-plugin`). Later popups reuse them until bat or the theme changes. This cache contains no project files or rendered previews. You can delete it between sessions. A read-only cache directory or a source checkout uses the block's temporary directory instead. Older bat versions can fall back to basic ANSI highlighting. Your normal bat configuration stays intact.

## Opening files

The editor integrations are optional. Choose one setup command for each app. Enter and double-click use that choice in both the tree and full preview. The choice applies to the finder only. It does not change file associations or the Git editor.

| Open with | Rex | Herdr desktop |
| --- | --- | --- |
| System default | `rex-plugin setup` | `rex-plugin setup --herdr` |
| Zed | `rex-plugin setup --editor zed` | `rex-plugin setup --herdr --editor zed` |
| Winc | `rex-plugin setup --editor winc` | `rex-plugin setup --herdr --editor winc` |

Omitting `--editor` resets the choice for that app. Repeat `--fzf-only` if you want to leave LazyGit disabled. Both `--editor winc` and `--editor=winc` work. Open a new finder after changing the setting.

- **System default** opens only the selected local file with `open` on macOS. A remote file is downloaded and opened as a local copy. Rex handles its own download. Herdr saves each copy in a unique directory under `~/Downloads`. Edits to a copy are **not** sent back to the host.
- **Zed or Winc** requires its CLI on the Mac. The editor receives the original pane directory as the project root, then the selected file, even several folders deep. For remote projects the editor connects to the host over SSH and edits the original file. See [Zed remote development](https://zed.dev/docs/remote-development) or [Winc's command-line manual](https://winc.si/zh-cn/manual/command-line/). Enable the SSH Remote module in Winc. The plugin passes the project and file in a single call, with `:1` on the remote file URL.

### Other Rex hosts

Use a Rex remote session or a pane created with `--host`. The floating block runs on the source host. An ordinary `ssh` process inside a local shell does not make that shell a Rex remote block.

- The target needs a POSIX shell and the tool you launch. For LazyGit use a version with `--override-config-file`. For the finder use fzf and Perl. With fzf 0.77+ and fd you get the full tree and reader. Older fzf or missing fd selects a flat search. The tree runs with the target host’s `perl` on PATH, regardless of the Perl version on the Mac. Debian’s `fdfind` and `batcat` names are supported. Missing preview renderers fall back to text.
- The launcher sends small helpers through the Rex terminal command and keeps them in a private temporary directory for the block lifetime. No remote package install or permanent watcher is required.
- The system default and Zed use `rex open` on the host. Enable Rex Remote Control on the client. Winc uses a local helper that waits for the finder to exit and reads the selected relative path from that block's final output. Escape or closing the block cancels the request. The SSH target and project root always come from the launching side.
- An SSH endpoint from Rex takes precedence over the Rex host label. Otherwise the label should resolve as an SSH alias on your Mac. To override either, define `rex_plugin_ssh` **above** the generated section of your Rex `init.lua` and run `rex config reload`. Keys can be Rex host labels or host IDs. Values are SSH aliases or `[user@]host[:port]`. Keep credentials in your local SSH configuration.

```lua
rex_plugin_ssh = {
  ["Work Host"] = "work-ssh",
  ["Lab"] = "dev@lab.example.org:2222",
}
```

## Development

Tested on macOS with Rex Server `1.1.0-preview.5`, fzf `0.77.0` and Homebrew 7.

`libexec/init.lua` registers the shortcuts and caches the launcher by installation directory. Keep its call to `launch.lua` compatible across releases. The launcher queries the source terminal block and creates a floating terminal through `session.new_layer`. Small scripts connect fzf to the renderers and editor. Run `rex config reload` after editing Lua in place in a checkout. The repository uses [these development guidelines](AGENTS.md) in Chinese.

With the tools above, Perl and Python 3 installed, run `python3 tests/check.py`. The tests start two isolated Rex servers, inspect block placement and process cleanup, and capture opener arguments and remote URLs without opening an editor or contacting your hosts. Run `python3 tests/herdr.py` for the independent Herdr configuration and SSH relay tests. It uses the installed mod checker when available and a stub otherwise. To test a Homebrew installation instead, set `REX_PLUGIN_PREFIX` to the output of `brew --prefix rex-plugin`.

### Measuring preview latency

Run `python3 tests/latency.py --samples 20` to measure median and P95 times for Tab, Esc, first displayed lines, completed previews and revisits. A 120 × 32 pseudo-terminal waits for the file marker and the final fzf line count separately. Pass another checkout or installed prefix as the positional argument to compare versions against the same 4 KiB and 255 KiB fixtures. The measurements exclude GUI drawing and network latency.

See [Herdr startup measurements](https://github.com/bqx619/rex-plugin/blob/main/docs/performance.md) for the time from opening each mod to its first usable terminal output and the time spent inside the launcher.

## License

[MIT](LICENSE)
