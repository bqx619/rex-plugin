-- Actions run on the configuration host. Rex session calls follow the focused session.
local terminal = "com.superlogical.terminal"

local function source_block(ctx)
  assert(ctx.session_id and ctx.block_id, "Focus a terminal pane first")
  -- The list has the placement and host without the full method schemas.
  local listing = assert(rex.session.list_blocks{})
  for _, block in ipairs(listing.blocks) do
    if block.block_id == ctx.block_id then
      assert(block.window_id and block.creator_name == terminal, "Focus a terminal pane first")
      return block
    end
  end
  error("The source pane is no longer available", 0)
end

local function ssh_target(ctx, source, aliases)
  local label = not source.host and ctx.server or nil
  local endpoint
  local records
  if source.host then
    records = assert(rex.call("hosts.list", {})).hosts
  elseif not aliases[source.host_id] and not aliases[label] then
    -- For an entire remote session the session API would list the *remote*
    -- server's hosts. Look up the initiating Mac's host records instead.
    local result = rex.exec({ "rex", "--autostart=false", "hosts", "--json" },
                            { timeout = 1, env = { PATH = rex.exec.login_path() } })
    if result and result.ok then
      local ok, data = pcall(rex.json.decode, result.stdout)
      if ok and data then records = data.hosts end
    end
  end
  for _, host in ipairs(records or {}) do
    if (source.host and host.id == source.host) or
       (not source.host and (host.label == label or (source.host_id and host.host_id == source.host_id))) then
      assert(not host.host_id or host.host_id == source.host_id, "The Rex host has changed")
      label = host.label
      for _, url in ipairs(host.endpoints or {}) do
        endpoint = endpoint or url:match("^ssh://([^/]+)/?$")
      end
      break
    end
  end
  -- Only the SSH authority goes to the terminal. Never forward passwords or options.
  local target = aliases[source.host_id] or aliases[label] or endpoint or label
  if type(target) == "string" then target = target:match("^ssh://([^/]+)/?$") or target end
  assert(type(target) == "string", "Set a rex_plugin_ssh alias for this Rex host")
  local user, address = target:match("^([%w._-]+)@(.+)$")
  address = address or target
  local host, port = address:match("^(.+):(%d+)$")
  host = host or address
  assert((host:match("^[%w_][%w._-]*$") or host:match("^%[[%x:%.]+%]$"))
    and (not port or (tonumber(port) > 0 and tonumber(port) <= 65535))
    and (not user or user:sub(1, 1) ~= "-"),
    "Set rex_plugin_ssh for this host to [user@]host[:port]")
  return target
end

local function remote_command(root, tool, cwd, target)
  -- Rex sends argv to the target host. Only the small bridge scripts travel with it.
  local command = { "/bin/sh", "-c", assert(rex.fs.read(root .. "/remote")),
                    "rex-plugin", tool, cwd, target }
  local helpers = tool == "fzf" and { "files", "tree", "preview", "glow.json", "themes/Merino.tmTheme", "reader", "edit" }
                              or { "lazygit.yml" }
  for _, file in ipairs(helpers) do
    table.insert(command, file)
    table.insert(command, assert(rex.fs.read(root .. "/" .. file)))
  end
  return command
end

-- Probe just one cell at launch. With extended colors disabled, the xterm
-- gray at 233 stays #121212 even in light mode. Use basic ANSI in that case.
local function finder_palette(pane)
  local cell = { tag = "active", x = 0, y = 0 }
  local frame = pane:format{ format = "vt", extra_palette = true,
                            area = { from = cell, to = cell } }
  local shade = frame and frame.content and frame.content:match("\27%]4;233;rgb:([%x/]+)")
  return shade and shade ~= "12/12/12" and "1" or "0"
end

local function local_path()
  local path = os.getenv("PATH")
  local login = assert(rex.exec.login_path())
  return path and (path .. ":" .. login) or login
end

return function(root, ctx, name, tool, aliases, editor)
  -- Older shortcut registrations call the launcher without an editor.
  editor = editor or "default"
  local source = source_block(ctx)
  local pane = assert(rex.block(ctx.block_id, terminal))
  local dir = assert(pane:list_dir{ path = "", files = true, limit = 1 })
  assert(dir.status == "ok" and dir.path, "Cannot read the pane's directory")

  local options = {
    cwd = dir.path, shell = "none", login = false,
    exit = { on_completion = true },
  }
  local target
  if ctx.server or source.host then
    -- The default opener transfers a file through Rex, without SSH.
    if tool == "fzf" then
      target = editor == "default" and "remote" or ssh_target(ctx, source, aliases)
    end
    options.command = remote_command(root, tool, dir.path, target or "")
  else
    options.env = {
      PATH = local_path(),
      REX_PLUGIN_SSH = false,
      REX_PLUGIN_LIVE = "1",
    }
    options.command = tool == "fzf" and { root .. "/files" }
      or { "lazygit", "--override-config-file", root .. "/lazygit.yml" }
  end

  if tool == "fzf" then
    options.env = options.env or {}
    options.env.REX_PLUGIN_EXTENDED = finder_palette(pane)
    options.env.REX_PLUGIN_EDITOR = editor
  end

  local relay = target and editor == "winc"
  if relay then options.exit.on_completion = false end
  local layer = assert(rex.session.new_layer{
    window_id = source.window_id,
    bounds = { 0.05, 0.05, 0.90, 0.90 },
    focus = true,
    layout = rex.layout.block{
      flavor = terminal .. ".shell",
      host = source.host,
      label = name,
      options = options,
    },
  })
  if relay then
    -- Winc accepts SSH projects through its local CLI. Keep the finished
    -- terminal just long enough for the Mac to read the selection and close it.
    local id = layer.block_ids[1]
    local handle, err = rex.exec.start(
      { root .. "/open-ssh", "rex-winc", target, dir.path, id, ctx.server or "" },
      { detach = true, env = { PATH = local_path() } })
    if not handle then
      rex.call("block.close", { block_id = id, session_id = ctx.session_id })
      error(err, 0)
    end
  end
  return layer
end
