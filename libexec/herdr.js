// Herdr desktop mod. Both tools use the same terminal and preview helpers as Rex.
import { View, div } from "gpui-kit";
import { h_flex } from "gpui-base";
import { checking, closeOverlay, exec, focused, hc, notify, openOverlay, props,
         readTextFile, spaces, theme } from "herdr";
import * as settings from "./plugin.js";

const { root, tool, editor = "default" } = settings;
const finder = tool === "fzf";
const title = finder ? "Find Files" : "LazyGit";

function localCommand() {
  return finder
    ? ["/usr/bin/env", "REX_PLUGIN_SSH=", "REX_PLUGIN_LIVE=1", "REX_PLUGIN_EXTENDED=0",
       "REX_PLUGIN_EDITOR=" + editor, root + "/files"]
    : ["lazygit", "--override-config-file", root + "/lazygit.yml"];
}

async function remoteCommand(machine, cwd) {
  // hc carries argv directly. No shell interpolation or remote installation.
  const files = finder
    ? ["files", "tree", "preview", "glow.json", "themes/Merino.tmTheme", "reader", "edit"]
    : ["lazygit.yml"];
  const [script, ...data] = await Promise.all(["remote", ...files].map(async file => {
    const text = await readTextFile(root + "/" + file);
    if (!text) throw new Error("Missing " + file);
    return text;
  }));
  return ["/bin/sh", "-c", script, "rex-plugin", "--herdr", tool, cwd, machine,
          ...files.flatMap((name, i) => [name, data[i]])];
}

export default class Popup extends View {
  init(_, cx) {
    if (checking()) return;
    const p = props() ?? {};
    this.address = p.address;
    if (this.address) return; // Title bar of the running terminal.
    const pane = focused();
    const machine = spaces().find(s => s.id === pane?.space)?.machine;
    cx.spawn(async () => {
      try {
        if (!pane?.pane || !pane.terminal || !pane.cwd || machine === undefined)
          throw new Error("Focus a terminal with a working directory first.");
        // An already-resolved promise can wait for Herdr's next scheduler tick.
        // Submit the local terminal before yielding to the host for the first time.
        const argv = machine ? await remoteCommand(machine, pane.cwd) : localCommand();
        if (this.closed) return;
        // A fast Escape can dispose of this view before hc returns its address.
        const name = "rex-plugin-" + Math.random().toString(36).slice(2, 14);
        this.pending = machine ? machine + "/" + name : name;
        // --on selects the core, which expects its own local parent id.
        const result = await hc(["run", "--bg", "--json", "--no-notify",
          "--name", name, "--label", "rex-plugin=" + tool, "--cwd", pane.cwd,
          "--parent", pane.terminal.split("/").pop(),
          ...(machine ? ["--on", machine] : []),
          ...(machine && finder ? [] : ["--rm"]), "--", ...argv]);
        if (this.closed) return;
        if (result.code) {
          this.pending = null;
          throw new Error(result.stderr.trim() || "Could not start terminal");
        }
        const { address } = JSON.parse(result.stdout);
        if (!address) throw new Error("Herdr returned no terminal address");
        // Closing the launcher last would hand the keyboard back to the source pane.
        this.pending = null;
        closeOverlay(p.overlay);
        openOverlay({ kind: "dialog", modal: true, width: 0.9, height: 0.9,
          layout: { type: "column", children: [
            { type: "block", size: { px: 30 }, content: { mod: "rex-plugin-" + tool,
              props: { address, cwd: pane.cwd, machine } } },
            { type: "block", content: { terminal: address } },
          ] } });
      } catch (error) {
        notify({ title, body: String(error), level: "error" });
        closeOverlay(p.overlay);
      }
    });
  }

  async close() {
    this.closed = true;
    if (this.pending)
      return exec(root + "/herdr-finish", [this.pending, "cancel"]);
    if (!this.address) return;
    // Herdr lets an exec started during close finish after the view is gone.
    if (finder && this.address.includes("/"))
      await exec(root + "/herdr-finish", [this.address, editor]);
    else
      await hc(["kill", this.address]);
  }

  render() {
    const t = theme();
    const p = props() ?? {};
    return h_flex().size_full().items_center().gap(10).px(12).bg(t.surface)
      .border_b(1).border_color(t.border).text_size(12)
      .child(div().font_semibold().text_color(t.foreground).child(title))
      .child(div().flex_1().truncate().text_color(t.muted)
        .child(p.address ? (p.machine ? p.machine + "  ·  " : "") + p.cwd : "Opening…"))
      .child(div().id("close").px(6).rounded(4).cursor_pointer().text_color(t.muted)
        .hover(s => s.bg(t.hover).text_color(t.foreground))
        .on_click(() => closeOverlay(p.overlay)).child("✕"));
  }
}
