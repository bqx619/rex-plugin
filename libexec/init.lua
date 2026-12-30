-- Actions run on the configuration host. Rex session calls follow the focused session.
local root = rex.fs.script_dir()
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

local function remote_command(tool, cwd, target)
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

local function open(ctx, name, tool, aliases)
  local source = source_block(ctx)
  local pane = assert(rex.block(ctx.block_id, terminal))
  local dir = assert(pane:list_dir{ path = "", files = true, limit = 1 })
  assert(dir.status == "ok" and dir.path, "Cannot read the pane's directory")

  local options = {
    cwd = dir.path, shell = "none", login = false,
    exit = { on_completion = true },
  }
  if ctx.server or source.host then
    local target = tool == "fzf" and ssh_target(ctx, source, aliases) or ""
    options.command = remote_command(tool, dir.path, target)
  else
    local path = os.getenv("PATH")
    local login = assert(rex.exec.login_path())
    options.env = {
      PATH = path and (path .. ":" .. login) or login,
      REX_PLUGIN_SSH = false,
    }
    options.command = tool == "fzf" and { root .. "/files" }
      or { "lazygit", "--override-config-file", root .. "/lazygit.yml" }
  end

  if tool == "fzf" then
    options.env = options.env or {}
    options.env.REX_PLUGIN_EXTENDED = finder_palette(pane)
  end

  return assert(rex.session.new_layer{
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
end

local function register(key, name, title, aliases)
  if key == false then return end
  local action = "rex_plugin_" .. name
  rex.action{
    name = action,
    title = title .. " in Pane Directory",
    category = "Rex Plugin",
    run = function(ctx) return open(ctx, title, name, aliases) end,
  }
  rex.bind(key, action)
end

local function setup(opts)
  opts = opts or {}
  local files, git = opts.fzf, opts.lazygit
  local aliases = opts.ssh or rawget(_G, "rex_plugin_ssh") or {}
  if files == nil then files = "alt+f" end
  if git == nil then git = "alt+g" end
  assert(not files or files ~= git, "Choose distinct shortcuts for fzf and LazyGit")
  register(files, "fzf", "Find Files (fzf)", aliases)
  register(git, "lazygit", "LazyGit", aliases)
end

return { setup = setup }
