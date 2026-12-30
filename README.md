# Rex Plugin

Open a file finder or LazyGit in a floating [Rex](https://www.superlogical.com/rex) terminal without leaving the current tab. Both shortcuts use the foreground directory of the terminal pane that triggered them, including after a `cd`.

| Shortcut on Mac | Action | Controls |
| --- | --- | --- |
| **⌥ F** | Browse a directory tree with live previews | Type to search recursively, Enter to open, Esc to cancel |
| **⌥ G** | Open LazyGit in the current project | Use LazyGit normally, then press q to quit |

Each terminal block opens centered over its source window. When the program exits, the floating block closes. Both actions are also available under **Rex Plugin** in the command palette.

## Install

Use a local Rex terminal with the `rex` CLI on your PATH. Tested on macOS with Rex Server `1.1.0-preview.4` and Homebrew 7. The plugin declines remote panes so a remote path cannot open an unrelated local directory.

```sh
brew tap bqx619/tap
brew trust --formula bqx619/tap/limn bqx619/tap/rex-plugin
brew install bqx619/tap/rex-plugin
rex-plugin setup
```

On older Homebrew versions without `brew trust`, skip that line. Homebrew installs fzf, fd, LazyGit, Limn, Glow, xan and bat. The tap packages the [official Limn CLI](https://github.com/ekesti/limn/releases) separately.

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
| Enter or double-click | Toggle the selected folder or edit the file |
| Tab | Hide or show the preview |
| Drag the divider | Resize the list and preview within the floating block |
| Ctrl + R | Cycle through 75% right, 45% right, 65% below and the default 60% right. The default moves below in narrow terminals |
| Shift + ↑ / ↓ or Page Up / Down | Scroll the preview |
| Ctrl + O | Open the source in a full-width pager. Scroll sideways with ← / → and press q to return |
| Esc | Close the finder |

Preview lines wrap by default. Renderers receive a sample of up to 256 KiB. Ctrl + O shows that sample without soft wrapping. Open the file in your editor to read beyond the sample.

| Content | Renderer |
| --- | --- |
| Code and configuration | `limn` with ANSI colors and its default Tokyo Night theme |
| Markdown, MDX | `glow` with image loading disabled |
| CSV, TSV | `xan` for up to 100 rows. If columns or cells would be omitted, the preview switches to vertical records or the original text |
| Plain text, raw pager and renderer fallback | `bat` |

Enter passes the original file to `VISUAL` or `EDITOR` when set in the Rex process environment. Otherwise it uses the default macOS text editor (`open -t`) or `vi` on other systems. A terminal editor stays in the floating block until it exits.

## Development

The Lua module queries the source terminal block and creates a floating terminal through `session.new_layer`. Small scripts connect fzf to the renderers and editor. The repository uses [these development guidelines](AGENTS.md) in Chinese.

With the tools above, Perl and Python 3 installed, run `python3 tests/check.py`. The tests start a private Rex server and use a temporary configuration, Git repository and editor. To test a Homebrew installation instead, set `REX_PLUGIN_PREFIX` to the output of `brew --prefix rex-plugin`.

## License

[MIT](LICENSE)
