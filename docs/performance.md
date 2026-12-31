# Herdr startup measurements

These are measurements on one Apple Silicon Mac with Herdr App 0.1.21, herdr-core 0.1.23, fzf 0.77.0, bat 0.27.0 and LazyGit 0.69.0. The second core ran on the same Mac through a local test transport. Real SSH latency, keyboard delivery and display refresh are outside the measurements.

## Time to terminal content

The timer starts before the Herdr CLI submits the mod command. It stops once the popup exists and its terminal contains the first code preview or the LazyGit commits panel. CLI startup and polling are included.

| Pane and tool | v0.9.0 (ms) | v0.9.1 (ms) | Median speedup |
| --- | ---: | ---: | ---: |
| Local fzf | 219.6 / 300.6 | 101.5 / 109.7 | 2.16× |
| Local LazyGit | 290.2 / 313.7 | 130.6 / 139.2 | 2.22× |
| Second core, fzf | 489.5 / 922.1 | 112.1 / 124.4 | 4.37× |
| Second core, LazyGit | 153.6 / 165.2 | 138.4 / 164.6 | 1.11× |

Each cell gives the median and P95 in milliseconds over 12 measured launches. Each series included one warm-up. The order was old, new, new, old with six measured launches per series. Remote fzf reuses compiled bat assets on the new version. A separate launch with that cache removed took 355 ms.

## Switching and closing

The gains were concentrated in startup. In the launch test, Tab 80 ms after the first local code preview took 28.7 ms on v0.9.0 and 41.0 ms on v0.9.1. Escape back to the tree took 27.8 and 32.3 ms. Closing the finder took 39.4 and 45.6 ms locally, and 37.0 and 47.9 ms on the second core. These timings include Herdr CLI calls and polling.

In a separate test starting 700 ms after the first preview, each popup alternated between the reader and the tree ten times. Across two runs per version, the per-run medians were 34.5–35.3 ms for Tab and 51.5–52.3 ms for Escape. Neither key showed a consistent improvement.

## Time inside the local mod

The local launcher used to yield to Herdr even though all arguments were ready. It now submits the core request in the same callback. In a separate 12-launch trace, the median from reading the focused pane to calling the core went from 97.0 to 0.145 ms for fzf and 172.7 to 0.254 ms for LazyGit. This interval ends before the core creates a terminal or runs the program. It depends on the host's scheduling and does not describe the full startup speedup.

## Reproducing the comparison

1. Use a private Herdr App home and core session for each test. Create a small Git repository containing a Rust file named `code.rs` with `fn quartz() {}`, a Markdown file and a CSV file. Show a terminal in this directory. Use a second core with its own home for the remote case.
2. Stage each version with its Homebrew bat cache. Run `rex-plugin setup --herdr` in the test environment. Keep the same terminal sizes and software versions. Run `rex-plugin unset --herdr` between versions.
3. Start a monotonic clock and run `herdr-app do mod.open --name rex-plugin-fzf` or `herdr-app do mod.open --name rex-plugin-lazygit`. Identify the new terminal with `hc ls`, check for the layout overlay in `herdr-app status`, then poll `hc read ADDRESS` until the marker appears. The markers are `fn quartz` and `Commits`. Pause 5 ms between unsuccessful polls.
4. For the finder, exercise Tab and Escape and verify return to the tree. Close the popup with Escape. Wait for both the overlay and terminal to disappear before the next run.
5. To measure the local launcher alone, log immediately before `focused()` and immediately before `hc(["run", ...])` in temporary copies of both mods. Subtract the timestamps of each pair in Herdr's log. Remove instrumentation for the startup comparison.

For directory traversal, run `perl libexec/tree list` from a directory of 16,000 empty files with `REX_PLUGIN_TREE` pointing to an empty file outside it. Capture stdout and compare the bytes. The median of eight runs fell from 76.8 ms to 37.6 ms with identical output. This measures list generation only.
