-- Keep shortcut registration stable. The Homebrew opt link survives upgrades.
local root = rex.fs.script_dir()
local loaded, launch

local function launcher()
  local current = assert(rex.fs.realpath(root))
  if current ~= loaded then
    local next_launch = dofile(current .. "/launch.lua")
    assert(type(next_launch) == "function", "Invalid rex-plugin launcher")
    loaded, launch = current, next_launch
  end
  return launch
end

local function register(key, name, title, aliases, editor)
  if key == false then return end
  local action = "rex_plugin_" .. name
  rex.action{
    name = action,
    title = title .. " in Pane Directory",
    category = "Rex Plugin",
    run = function(ctx) return launcher()(root, ctx, title, name, aliases, editor) end,
  }
  rex.bind(key, action)
end

local function setup(opts)
  launcher() -- Also validate the installed code during setup and config checks.
  opts = opts or {}
  local files, git = opts.fzf, opts.lazygit
  local aliases = opts.ssh or rawget(_G, "rex_plugin_ssh") or {}
  local editor = opts.editor or "default"
  assert(editor == "default" or editor == "zed" or editor == "winc", "Invalid file opener")
  if files == nil then files = "alt+f" end
  if git == nil then git = "alt+g" end
  assert(not files or files ~= git, "Choose distinct shortcuts for fzf and LazyGit")
  register(files, "fzf", "Find Files (fzf)", aliases, editor)
  register(git, "lazygit", "LazyGit", aliases)
end

return { setup = setup }
