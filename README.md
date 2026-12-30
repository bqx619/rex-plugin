# Rex Plugin

Open a file finder or LazyGit in a floating [Rex](https://www.superlogical.com/rex) terminal without leaving the current tab. Both shortcuts use the foreground directory of the terminal pane that triggered them, including after a `cd`.

| Shortcut on Mac | Action | Controls |
| --- | --- | --- |
| **⌥ F** | Browse a directory tree with live previews | Type to search, Tab for a full preview, Enter to open, Esc to cancel |
| **⌥ G** | Open LazyGit in the current project | Use LazyGit normally, then press q to quit |

Each terminal block opens centered over its source window. When the program exits, the floating block closes. Both actions are also available under **Rex Plugin** in the command palette.

## Install

Use a local Rex terminal with the `rex` CLI on your PATH. Tested on macOS with Rex Server `1.1.0-preview.4`, fzf `0.77.0` and Homebrew 7. The plugin declines remote panes so a remote path cannot open an unrelated local directory.

```sh
brew tap bqx619/tap
brew trust --formula bqx619/tap/rex-plugin
brew install bqx619/tap/rex-plugin
rex-plugin setup
```

On older Homebrew versions without `brew trust`, skip that line. Homebrew installs fzf, fd, LazyGit, Glow, xan and bat.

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
| Tab | Fill the floating block with the selected preview |
| Drag the divider | Resize the list and preview within the floating block |
| Ctrl + R | Cycle through 75% right, 45% right, 65% below and the default 60% right. The default moves below in narrow terminals |
| Shift + ↑ / ↓ | Scroll the preview one line without moving the selection |
| Page Up / Page Down | Scroll the preview by one page |
| Esc | Close the finder |

### Full preview

Press **Tab** on a file or folder. The finder stays open underneath. **Esc**, **Tab** or **q** returns to the same query, selection, expanded folders and split size.

| Control | Action |
| --- | --- |
| ↑ / ↓ or k / j | Scroll one line |
| Page Up / Page Down or b / Space | Scroll one page |
| u / d | Scroll half a page up or down |
| Home / End | Jump to the top or bottom |
| g, then a line number and Enter | Go to a line in the rendered preview. Esc cancels the line prompt |

[The fzf manual](https://github.com/junegunn/fzf/blob/v0.77.0/man/man1/fzf.1) lists Shift + ↑ and Shift + ↓ as the default preview scroll keys. Rex Plugin binds the paging and navigation actions and adds the line prompt.

Both views wrap long lines and preview up to 256 KiB. For code and plain text, the displayed line numbers correspond to the source. Markdown and tables use rendered lines. Open the original in your editor to read past the preview limit.

| Content | Renderer |
| --- | --- |
| Code, configuration and plain text | `bat` with line numbers and syntax highlighting |
| Markdown, MDX | `glow` with image loading disabled |
| CSV, TSV | `xan` for up to 100 rows. If columns or cells would be omitted, the preview switches to vertical records or the original text |

Enter passes the original file to `VISUAL` or `EDITOR` when set in the Rex process environment. Otherwise it uses the default macOS text editor (`open -t`) or `vi` on other systems. A terminal editor stays in the floating block until it exits.

## Development

The Lua module queries the source terminal block and creates a floating terminal through `session.new_layer`. Small scripts connect fzf to the renderers and editor. The repository uses [these development guidelines](AGENTS.md) in Chinese.

With the tools above, Perl and Python 3 installed, run `python3 tests/check.py`. The tests start a private Rex server and use a temporary configuration, Git repository and editor. To test a Homebrew installation instead, set `REX_PLUGIN_PREFIX` to the output of `brew --prefix rex-plugin`.

## License

[MIT](LICENSE)
