# Rex Plugin 开发规范

本仓库收录为个人工作流设计的开源 Rex 插件。插件负责把现有工具接入 Rex，所有插件通过同一个 Homebrew Formula 分发。

## 先检查 Block 能力

**凡是能用 Rex Block 实现的功能，禁止使用 `rex do`。** 这条规则同样适用于脚本、快捷键调用和文档示例。

1. 用 `rex block types --json` 查看当前服务器提供的类型及参数。要操作已有 Block，先用 `rex block inspect BLOCK --json` 确认方法及参数，再用 `rex block call -b BLOCK METHOD` 调用。根据需要传入符合方法定义的 JSON 参数。
2. 优先使用内置 Block。交互式 CLI 使用终端 Block，可通过 `rex split` 或 `rex run` 启动。例如，在当前项目中运行 `rex split -c "$PWD" -- lazygit`。
3. 内置 Block 无法表达所需交互时，评估 Lua Custom Block。只在 Block 中实现 Rex 所需的展示、交互和生命周期管理。
4. 只有确认 Block 无法完成某一步时，才可对该步骤使用 `rex do`。在变更说明中写明检查过的 Block 能力、缺少的操作及采用该调用的理由。

用已安装版本的 `rex COMMAND --help` 和实际服务器返回的 schema 核对用法。不要猜测 API、模拟键入可直接调用的命令，或绕过 Rex 接口操作底层通信协议。

## 桥接现有工具

- 先查找可复用的 CLI。模糊选择可用 `fzf`，Git 交互可用 `lazygit`，Markdown 渲染可用 `glow`，代码高亮可用 `bat`，差异展示可用 `git-delta` 提供的 `delta`。这些是选型示例，按实际功能引入。
- 优先用 Lua 或简短脚本处理上下文、参数、进程退出和错误提示。把搜索、渲染和版本控制等工作交给对应工具。只有现有工具确有能力缺口时才自研底层组件，先说明缺口，语言首选 Rust。
- 明确目标 Block、工作目录和执行主机。将程序和参数分开传递，避免把用户输入拼成 shell 命令。不要硬编码个人目录或 Homebrew 前缀。
- Block 内的界面跟随 Rex 终端配色。优先使用默认前景、背景、基础 ANSI 调色板或工具原生的终端明暗通知。验证时在同一个 Block 上切换明暗，覆盖分栏、全窗、缓存和远程预览。
- 每个插件都应能独立启用、停用和解除注册。保留用户已有的 Rex 配置和快捷键，卸载时只清理插件自己管理的内容。卸载整套软件时再移除统一的 Homebrew 包。
- 保持 `libexec/init.lua` 的快捷键入口与新版 `launch.lua` 兼容。升级后由下一次打开 Block 加载新版本，保留单插件选择和 SSH 别名。测试要在同一 Rex 服务中切换 Homebrew 的 `opt` 链接，确认新代码生效且无需重写配置。
- Herdr 桌面版使用独立的 `--herdr` 配置入口和原生终端浮层，复用现有工具脚本。不要修改 Herdr 自带的布局和模组。使用隔离的 `HERDR_APP_HOME`、`HC_SESSION` 和测试主机验证，覆盖启动中取消、关闭清理和回传远程文件。

## Homebrew 与发布

- 本仓库维护源码、测试和 GitHub Releases。[bqx619/homebrew-tap](https://github.com/bqx619/homebrew-tap) 维护唯一的 `rex-plugin` Formula，本地检出目录为 `../homebrew-tap`。所有插件共用版本号，安装入口为 `brew install bqx619/tap/rex-plugin`。
- 仅为实际使用的外部工具声明 Homebrew `depends_on`，使用 Formula 名称。例如调用 `delta` 时声明 `depends_on "git-delta"`。不要在插件启动时自行下载工具或把第三方可执行文件打进发布包。
- 采用语义化版本和 `vX.Y.Z` 标签。Lua 和脚本直接打包。若引入 Rust，通过 GitHub Actions 对支持的平台和架构运行测试、编译并上传预编译产物，用户安装正式版无需本地编译。
- 发布时为各归档生成 SHA-256 校验值。确认 GitHub Release 产物可下载后，更新 tap 中的版本、下载地址和校验值，并验证安装与升级。首个可用插件就绪前，不发布空包。

## 验证与提交

- 为每项功能提供可复现的验证步骤，覆盖正常调用、用户取消、依赖缺失和路径含空格等适用场景。
- 修改 Rex 配置时，用 `rex config check PATH` 检查测试配置并查看警告。新增 Block 时，还要在测试会话中确认类型注册、创建、方法调用和关闭行为。配置检查本身不会启动插件。
- 修改 Formula 时验证 `brew install`、`brew test` 和卸载流程。无法运行的检查要在交付说明中列明原因。
- 本文件使用中文。面向用户的文档、代码注释、提交信息和 Release Notes 使用英文。遵循 Conventional Commits，每次提交聚焦一个变更。
- 不提交凭据、个人配置、构建产物或包含敏感信息的测试输出。
