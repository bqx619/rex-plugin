# Rex Plugin

Open a file finder or LazyGit in a floating [Rex](https://www.superlogical.com/rex) terminal without leaving the current tab. Both shortcuts use the foreground directory of the terminal pane that triggered them, including after a `cd`.

| Shortcut on Mac | Action | Controls |
| --- | --- | --- |
| **⌥ F** | Find files with fzf and a live preview | Type to filter, Tab to toggle the preview, Enter to edit, Esc to cancel |
| **⌥ G** | Open LazyGit in the current project | Use LazyGit normally, then press q to quit |

Each terminal block opens centered over its source window. When the program exits, the floating block closes. Both actions are also available under **Rex Plugin** in the command palette.

## Install

Use a local Rex terminal with the `rex` CLI on your PATH. Tested on macOS with Rex Server `1.1.0-preview.4` and Homebrew 7. The plugin declines remote panes so a remote path cannot open an unrelated local directory.

```sh
brew tap bqx619/tap
brew trust --formula bqx619/tap/rex-plugin
brew install bqx619/tap/rex-plugin
rex-plugin setup
```

On older Homebrew versions without `brew trust`, skip that line. Homebrew installs fzf, LazyGit, Glow, xan and bat.

### Configure or remove

`rex-plugin setup` adds a marked section to your Rex `init.lua`, checks the file, reloads Rex and verifies the bindings. Run it again after upgrades. To activate only one tool, use `rex-plugin setup --fzf-only` or `rex-plugin setup --lazygit-only`. A plain `setup` enables both again.

The defaults avoid the [Rex for Mac shortcuts](https://www.superlogical.com/rex/docs/reference/mac-actions). Setup checks the server keymap and block shortcuts for conflicts and restores the previous file if activation fails. Shortcuts recorded in an individual client can override the server configuration. See [Rex shortcut resolution](https://www.superlogical.com/rex/docs/customize/keyboard-shortcuts) if a client behaves differently.

To remove all Rex Plugin settings and refresh Rex, run the following command **before** uninstalling the formula. It preserves configuration outside the managed section.

```sh
rex-plugin unset
```

To remove the package too, run `brew uninstall rex-plugin`.

## File previews

| Content | Renderer |
| --- | --- |
| Markdown, MDX | `glow` with image loading disabled |
| CSV, TSV | `xan view` with aligned columns, up to 100 rows |
| Source code, JSON, configuration and plain text | `bat` with syntax highlighting |

The finder includes hidden files and skips `.git`, `node_modules`, `target` and `.venv`. It reads at most 256 KiB per preview and falls back to bat if a renderer fails. In narrow panes the preview moves below the results.

Enter passes the original file to `VISUAL` or `EDITOR` when set in the Rex process environment. Otherwise it uses the default macOS text editor (`open -t`) or `vi` on other systems. A terminal editor stays in the floating block until it exits.

## Development

The Lua module queries the source terminal block and creates a floating terminal through `session.new_layer`. Small scripts connect fzf to the renderers and editor. The repository uses [these development guidelines](AGENTS.md) in Chinese.

With the tools above, Perl and Python 3 installed, run `python3 tests/check.py`. The tests start a private Rex server and use a temporary configuration, Git repository and editor. To test a Homebrew installation instead, set `REX_PLUGIN_PREFIX` to the output of `brew --prefix rex-plugin`.

## License

[MIT](LICENSE)
