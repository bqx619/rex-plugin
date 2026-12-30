-- Loaded by the user's init.lua. Keep all paths relative to this file.
local root = rex.fs.script_dir()
local terminal = "com.superlogical.terminal"

local function open(ctx, name, program)
  assert(ctx.block_id and ctx.session_id and not ctx.server, "Focus a local terminal pane first")
  local source = assert(rex.session.describe_block{ block_id = ctx.block_id }).block
  assert(source.window_id and source.creator_name == terminal, "Focus a terminal pane first")
  local host = assert(rex.call("server.status", {}))
  assert(source.host_id == host.host_id, "Cannot run local tools in a remote pane")
  local pane = assert(rex.block(ctx.block_id, terminal))
  -- An empty path asks the source block for its foreground working directory.
  local dir = assert(pane:list_dir{ path = "", files = true, limit = 1 })
  assert(dir.status == "ok" and dir.path, "Cannot read the pane's directory")

  local path = assert(rex.exec.login_path())
  return assert(rex.session.new_layer{
    window_id = source.window_id,
    bounds = { 0.05, 0.05, 0.90, 0.90 },
    focus = true,
    layout = rex.layout.block{
      flavor = terminal .. ".shell",
      label = name,
      options = {
        cwd = dir.path,
        shell = "none",
        login = false,
        command = { program },
        env = { PATH = path },
        exit = { on_completion = true },
      },
    },
  })
end

local function register(key, name, title, program)
  if key == false then return end
  local action = "rex_plugin_" .. name
  rex.action{
    name = action,
    title = title .. " in Pane Directory",
    category = "Rex Plugin",
    run = function(ctx) return open(ctx, title, program) end,
  }
  rex.bind(key, action)
end

local function setup(opts)
  opts = opts or {}
  local files, git = opts.fzf, opts.lazygit
  if files == nil then files = "alt+f" end
  if git == nil then git = "alt+g" end
  assert(not files or files ~= git, "Choose distinct shortcuts for fzf and LazyGit")
  register(files, "fzf", "Find Files (fzf)", root .. "/files")
  register(git, "lazygit", "LazyGit", "lazygit")
end

return { setup = setup }
