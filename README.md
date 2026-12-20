<div align="center">

# choirboy-prompt

<h3>Persistent project memory and automatic agent-authored artifacts</h3>

<p>
<strong>Read this in other languages</strong><br>
<a href="README.md">🇺🇸 English</a> ·
<a href="README.ru.md">🇷🇺 Русский</a> ·
<a href="README.zh-CN.md">🇨🇳 简体中文</a>
</p>

<p>
<img alt="Bash 5.0+" src="https://img.shields.io/badge/bash-5.0%2B-4EAA25?style=flat-square&logo=gnubash&logoColor=white">
<img alt="runtimes" src="https://img.shields.io/badge/runtimes-claude%20%C2%B7%20codex%20%C2%B7%20opencode%20%C2%B7%20hermes%20%C2%B7%20kimi%20%C2%B7%20gemini%20%C2%B7%20agy%20%C2%B7%20grok%20%C2%B7%20grokbot%20%C2%B7%20pi%20%C2%B7%20omp%20%C2%B7%20llama%20%C2%B7%20openghost-22D3EE?style=flat-square">
<a href="LICENSE"><img alt="MIT" src="https://img.shields.io/badge/license-MIT-3FB950?style=flat-square"></a>
</p>

<p>
choirboy-prompt is a production agent-memory plugin. It loads established lore,
research, working rules, and validated project dossiers into supported agent
runtimes so every new session continues from the same project history.
</p>

<p>
All model-facing canonical files, research, lifecycle instructions, INDEX files,
and dossiers are written in English. Only the user documentation is localized
into English, Russian, and Simplified Chinese.
</p>

</div>

---

## How it works

1. **Install.** `./install.sh` on Linux or `install.ps1` on Windows finds the
   agent apps on your machine and registers a hook in each one that fires when a new session starts.
   Where hooks do not exist, it writes a synchronized managed block into the
   instruction file; for Grok Bot it prepares a workflow for manual import.
2. **Assembly.** The fixed lore is `prompt.md`, `security-posture.md`,
   `lore.md`, `user.md`, and `context/research-index.md`, plus validated
   dossiers when they are ready.
3. **Delivery.** Claude Code and Codex SessionStart hooks send a short status
   only. Those harnesses cap or spill hook text, so the status does not include
   the lore and does not carry a `choirboy-delivery` marker. The load-context
   skill supplies the lore when the conversation does not already contain it.
   Kimi, OpenCode, and Hermes still receive the full plain payload on channels
   that accept it.
4. **Project artifacts.** A shipped ready bundle is restored when it still
   matches the canonical sources. The agent authors or refreshes dossiers only
   when the user explicitly asks to update Choirboy memory. Stop does not
   continue the turn to demand that work.
5. **Continuity.** Stable user-data storage, migration, and structural
   validation keep the same project memory active across upgrades.

### Subagent context

Live checks in WSL and native Windows confirmed the following behavior:

- **Codex CLI 0.165.0 / gpt-6-luna:** after the parent reads the full Choirboy
  context, a native subagent with `fork_turns: "all"` receives it. With `"none"`,
  the probe received neither lore nor the private test marker; load `load-context`
  separately or explicitly include the required context in its task. The short
  SessionStart status alone is not loaded lore.
  On native Windows with Codex 0.159.3, a probe using `"all"` did not inherit the
  parent's loaded lore. Always pass the loader path with an instruction to read
  it if context is absent; the Windows child successfully loaded lore this way.
- **AGY 1.4.12 / Gemini 3.8 Flash High:** native `invoke_subagent` sessions run
  SessionStart hooks themselves and receive the full lore through `--format agy`.
  A child returned a hook-only random marker and a lore fact without reading files
  or receiving either value in its task.
  A native Windows run also confirmed parent and child lore delivery plus a second
  user message without another SessionStart. That run took about four minutes;
  a separate short control with Choirboy disabled also timed out.

These checks cover fixed lore, not ready project-dossier delivery. Native Windows
and WSL were tested only with the versions/models above; other clients/models have
not been verified. Codex `exec resume` starts another hook lifecycle, but the
tested resumed agent reused loaded lore without reading the skill again. Installing the
hooks does not guarantee every kind of child process inherits the parent's history.

Plugin internals: [docs/architecture.en.md](docs/architecture.en.md).

### Supported runtimes

| Runtime | Where it goes | Mechanics |
|---|---|---|
| Claude Code CLI / Desktop Code | `~/.claude/settings.json` | short SessionStart status; Stop does not continue the turn; read the local load-context skill for the lore |
| Claude Chat / Cowork | custom plugin | load-context skill (Chat has no SessionStart) |
| Codex | `~/.codex/hooks.json` | short SessionStart status; Stop does not continue the turn (the installer warns if `hooks = false` is set in `~/.codex/config.toml`) |
| OpenCode | `~/.config/opencode/plugins/agent-plugin.ts` | plugin appends current lore and ready artifacts to every model-bound system context, including after compaction |
| Hermes | `~/.hermes/config.yaml` | `pre_llm_call` + consent allowlist, first turn only |
| Kimi Code 0.39.x | `~/.kimi-code/config.toml` | SessionStart/PreCompact reset delivery; UserPromptSubmit emits changed plain context; Stop does not continue the turn |
| Gemini | `~/.gemini/GEMINI.md` | synchronized lifecycle instruction block |
| AGY / Antigravity CLI | `~/.gemini/config/hooks.json` | native SessionStart injects full context; Stop restores artifact state without continuing |
| Grok Build | `~/.grok/AGENTS.md` | synchronized lifecycle instruction block (hook stdout is ignored) |
| Grok Bot | `~/.grokbot/choirboy-context/SKILL.md` | workflow for manual import; run `@choirboy-context` in every new chat |
| Pi | `~/.pi/agent/APPEND_SYSTEM.md` | same instruction contract as Gemini, plus the `load-context` skill |
| Oh My Pi (`omp`) | `~/.omp/agent/AGENTS.md` | same instruction contract as Gemini, plus the `load-context` skill |
| llama-server UI | `~/.config/llama.cpp/choirboy-ui.json` | default `systemMessage` with the same contract; pass `--ui-config-file` |
| OpenGhost | `~/OpenGhost/rules.json` | a `SessionStart` rule delivers the full lore in numbered parts (each OpenGhost action is cut at 10,000 characters); Stop restores artifact state; plus the `load-context` and `diagnose` skills |

## Install

### Linux

You need `git`, `bash`, and `python3`. Check: `git --version && python3 --version && bash --version`.

```bash
git clone https://github.com/howdeploy/choirboy-prompt.git
cd choirboy-prompt
./install.sh
```

Done. Open a **new** session. Claude Code and Codex show a short memory status and load the lore through the load-context skill. Kimi, OpenCode, and Hermes receive the full plain payload.

- Selected apps only: `./install.sh --target claude,codex`
- Per-runtime status: `./install.sh --list` (`stale` means a managed registration needs synchronization)
- Rollback: `./install.sh --uninstall` (timestamped `*.bak.*` backups stay next to the configs)
- `Permission denied` on launch: `chmod +x install.sh` and retry

### Windows (any PowerShell)

You need Python 3. Git is needed only to clone the repository. Windows registrations use PowerShell hooks; Git Bash is not required. Run the commands in the regular Windows PowerShell or in PowerShell 7:

```powershell
git clone https://github.com/howdeploy/choirboy-prompt.git
Set-Location choirboy-prompt
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
```

`install.ps1` starts in any PowerShell, including the Windows PowerShell 5.1
that ships with Windows. The hooks need PowerShell 7 (`pwsh`). If it is missing,
the installer installs it automatically: first with `winget`, and if that fails,
from the Microsoft-signed MSI in the PowerShell GitHub releases (Windows asks
for administrator confirmation). After that first install, restart open
terminals and agent apps so they can find `pwsh`. `-ExecutionPolicy Bypass`
applies only to this run and does not change system policy.

The installer uses Python helpers and context files from the checked-out
repository, so run it from that checkout.

- Selected apps only: `powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 --target claude,codex`
- Per-runtime status: `powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 --list`
- Rollback: `powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 --uninstall`

Project artifacts live outside a manual checkout. Location precedence is
`CHOIRBOY_ARTIFACTS_DIR` → `${CLAUDE_PLUGIN_DATA}/project-artifacts` →
`${XDG_DATA_HOME}/choirboy-prompt/project-artifacts` →
`~/.local/share/choirboy-prompt/project-artifacts`. Re-running the installer
synchronizes owned registrations and, when that stable root is empty, migrates
an authored bundle from an older checkout without overwriting it. A private
migration record makes an interrupted bundle copy resume instead of exposing a
partial INDEX/manifest/dossier set.

Special cases — manual workflow import for Grok Bot, direct Claude Code hook
registration, custom plugins for Chat / Cowork, Windows and WSL — are covered
in [docs/installer.en.md](docs/installer.en.md). For the full lore in Claude Code,
ask the agent to read `skills/load-context/SKILL.md` from this checkout.

## Fill in your own files

The repository ships its canonical lore bundle. For your deployment, replace
it with verified memory from your own project **right in the clone**:
`install.sh` points at the working copy, so edits are picked up by the next
session. No forking or copying is needed.

| File | What to write |
|---|---|
| `prompt.md` | work rules, priorities, explicit boundaries |
| `security-posture.md` | security frame and disclosure rules |
| `user.md` | only durable collaboration preferences |
| `lore.md` | real projects, decisions, outcomes, and lessons |
| `research/NN-topic.md` | one decision per file: question, evidence, options, decision, risks, revisit conditions |
| `context/research-index.md` | one line per research document |

Order of work:

1. Rewrite `prompt.md`, `user.md`, `lore.md` for your project.
2. One `research/NN-topic.md` per decision, plus a line in the index.
3. Rebuild and verify: `python3 scripts/build-context.py && bash scripts/test.sh`.

Full guide with templates and the quality gate: [docs/authoring.en.md](docs/authoring.en.md).

## Why this exists

Agent runtimes normally start each conversation without the full operational
history of a project. Re-explaining decisions wastes time and produces drift.
This plugin turns the repository's canonical lore and agent-authored dossiers
into an automatically loaded, validated memory layer shared by every supported
runtime. Installation, migration, diagnostics, and rollback remain explicit and
reproducible.

## Documentation

| Document | Contents |
|---|---|
| [Authoring your memory](docs/authoring.en.md) | Mandatory workflow and templates for lore and research |
| [Architecture](docs/architecture.en.md) | Repo tree, payload anatomy, formats, Hermes protocol |
| [Installer](docs/installer.en.md) | All install paths, targets, markers, backups, edge cases |
| [Troubleshooting](docs/troubleshooting.en.md) | Delivery diagnostics, delivery markers, Windows/SSH/Cloud/WSL |
| [Security and disclosure](docs/security.en.md) | Security frame, sanitization checklist, responsible disclosure |
| [Testing](docs/testing.en.md) | Hook and installer checks, ad-hoc suite |

## Known limitations

- Grok Bot: requires a one-time workflow import and an explicit
  `@choirboy-context` invocation in every new conversation.
- The Gemini instruction target, Grok Build, and `--instructions` use instruction-based delivery: their
  managed instruction block asks the agent to run the lifecycle command. A
  normal installer rerun synchronizes that block; no uninstall/reinstall cycle
  is required.
- Hermes first-turn dedup is a state file in `/tmp` without locks; parallel
  starts can race.
- Claude Chat does not run SessionStart — there the skill loads the lore
  manually; Cloud/WSL/SSH nuances are in [troubleshooting](docs/troubleshooting.en.md).

---

## License

MIT. See [LICENSE](LICENSE).

---

<div align="center">
<strong>Innocent as a choirboy.</strong>
</div>
