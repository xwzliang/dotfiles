# Dotfiles

Clean, organized dotfiles configuration with automated symlink management.

## Directory Structure

```
dotfiles/
├── agents/
│   ├── AGENTS.md        # Shared global instructions
│   ├── codex.md         # Codex-only instructions
│   ├── antigravity.md   # Antigravity-only instructions
│   ├── claude.md        # Claude-only instructions
│   ├── opencode.md      # OpenCode-only instructions
│   ├── workbuddy.md     # WorkBuddy-only instructions
│   └── targets.csv      # Global rule paths for both installers
├── config/              # Directly maps to ~/.config/
│   ├── browsh/          # browsh config.toml
│   ├── fish/            # fish shell config and prompt functions
│   ├── mpv/             # mpv video player configuration
│   ├── qutebrowser/     # qutebrowser config & user stylesheets
│   └── zathura/         # zathura PDF viewer configuration
├── git/
│   └── gitconfig        -> ~/.gitconfig
├── shell/               # Maps to ~/.<filename>
│   ├── all_sh_aliases   -> ~/.all_sh_aliases
│   ├── all_sh_env       -> ~/.all_sh_env
│   ├── bash_aliases     -> ~/.bash_aliases
│   ├── bash_profile     -> ~/.bash_profile
│   └── zsh_aliases      -> ~/.zsh_aliases
├── vim/                 # Vim configuration
│   ├── vimrc            -> ~/.vimrc
│   ├── vimrc.bundles    -> ~/.vimrc.bundles
│   └── vim_vixen_config.json
├── tmux/
│   └── tmux.conf        -> ~/.tmux.conf
├── ssh/
│   └── config           -> ~/.ssh/config
├── aria2/
│   └── aria2.conf       -> ~/.aria2/aria2.conf
├── elinks/
│   └── elinks.conf      -> ~/.elinks/elinks.conf
├── gdb/
│   └── gdbinit          -> ~/.gdbinit
├── X11/
│   └── Xresources       -> ~/.Xresources
├── install.sh           # macOS and Linux dotfiles
└── install.cmd          # Windows agent rules and ~/.gitconfig
```

## Git config

`git/gitconfig` holds the shared global Git configuration (`[user]` name and
email, editor, aliases including `lg`, `color.status`, `merge.conflictStyle`,
and `github.user`). It ends with `[include] path = ~/.gitconfig.local` for
machine-specific or OS-specific overrides such as credential helpers, proxies,
signing keys, or `core.autocrlf`.

- **macOS and Linux:** `./install.sh` symlinks `~/.gitconfig -> git/gitconfig`.
  Use `./install.sh --git-only`, `./install.sh status --git-only`, or
  `./install.sh unlink --git-only` to manage only `~/.gitconfig`.
- **Windows:** `.\install.cmd` writes a UTF-8 LF copy to `%USERPROFILE%\.gitconfig`
  (no Developer Mode required). Use `-GitOnly` to manage only `.gitconfig`, or
  `-AgentsOnly` to manage only global agent rules.

## Global agent rules

Edit `agents/AGENTS.md` for shared instructions. Each installer combines that
file with the corresponding agent file below. Rerun the installer after editing
or pulling changes, then start a new conversation.

| Agent | Additional instructions | Default path under your home directory |
| --- | --- | --- |
| Codex | `agents/codex.md` | `.codex/AGENTS.md` |
| Antigravity | `agents/antigravity.md` | `.gemini/GEMINI.md` |
| Claude Code | `agents/claude.md` | `.claude/CLAUDE.md` |
| [OpenCode](https://opencode.ai/docs/instructions/) | `agents/opencode.md` | `.config/opencode/AGENTS.md` |
| [WorkBuddy](https://github.com/yetone/magpie/issues/3142) | `agents/workbuddy.md` | `.workbuddy/rules/AGENTS.md` |

If `XDG_CONFIG_HOME` is an absolute path, OpenCode's file goes under
`$XDG_CONFIG_HOME/opencode/`. WorkBuddy gets an [always-on rule](https://www.codebuddy.cn/docs/ide/User-guide/Rules)
with `alwaysApply: true`. If the [international edition](https://github.com/Tencent/teamai-cli/blob/main/docs/guide/zh-CN/sharing.md)
has created `~/.workbuddy-ai/`, it also gets `rules/AGENTS.md` there.

### Windows

From the repository root in PowerShell or Command Prompt, run

```powershell
.\install.cmd
.\install.cmd status
```

Approve the Windows administrator prompt to install UTF-8 copies of the global
agent rules and `.gitconfig` under your user profile. The installer leaves other
dotfiles alone. Pass `-AgentsOnly` or `-GitOnly` to limit it to one group. Both
installation and removal request elevation unless the shell is already elevated
or you pass `-NoElevate`. Use `.\install.cmd -NoElevate` for a regular user
install.

The installer uses the built-in Windows PowerShell to run inline commands.
It works with the default `Restricted` script policy and leaves your
execution policy unchanged.

`status` and `help` run without an administrator prompt.
`status` compares installed copies with the current sources. `.\install.cmd unlink` removes
only copies that still match the last generated files in this checkout.
Reinstalling backs up locally modified files before replacing them.

### macOS and Linux

To install and check only global instructions, run

```bash
./install.sh --agents-only
./install.sh status --agents-only
```

The Bash installer links each rule to `agents/generated/<agent>.md`.
Use `./install.sh unlink --agents-only` to remove just these links.

Both installers keep generated files in this Git-ignored directory. Edit the
sources in `agents/` because the next install replaces generated content.
Existing regular files receive timestamped backups. Both installers leave
backups in place after removal.

## All dotfiles on macOS and Linux

```bash
# Create or update all symlinks, including the agent rules (default)
./install.sh

# Check all managed symlinks
./install.sh status

# Remove symlinks pointing to this repository
./install.sh unlink
```

Ordinary dotfiles link directly to this checkout. Editing either the installed
file or the repository source changes the same file and appears in `git status`.
