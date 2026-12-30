# Rex Plugin

A collection of [Rex](https://www.superlogical.com/rex) plugins for personal terminal workflows. Each plugin connects a Rex block to an existing command-line tool.

**Status** — The repository currently contains project guidelines only. No plugins, releases, or Homebrew formula are available yet.

## Design

- Use built-in Rex blocks first, including terminal blocks for interactive tools. Consider a Lua custom block when a workflow needs its own interface. Use `rex do` only for operations that blocks cannot perform.
- Let each tool handle its own work. For example, a plugin could open `lazygit` in the active project, use `fzf` to select a file, or render Markdown with `glow`. These are examples of possible integrations.
- Keep each plugin independently configurable and preserve existing Rex settings and key bindings.

## Planned installation

The first release will bundle all plugins in one formula in [bqx619/homebrew-tap](https://github.com/bqx619/homebrew-tap). Homebrew will install the tools the bundle uses.

Once the formula is available, install the bundle with these commands.

```sh
brew tap bqx619/tap
brew install bqx619/tap/rex-plugin
```

## Development

See [AGENTS.md](AGENTS.md) for the development and release guidelines in Chinese. Start with Lua or a small script. If an integration needs a native component, prefer Rust and publish prebuilt binaries through GitHub Actions.

## License

[MIT](LICENSE)
