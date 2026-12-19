# Laravel agents and skills

These skills teach coding agents the conventions of [Laravel Rust](https://laravel.com/rust/docs/installation), [Laravel Go](https://laravel.com/go/docs/installation), Laravel (PHP), NestJS and TypeScript. The library also includes brainstorming, project learning, code review and the factory workflow. One installer sets them up for Claude Code and Codex on macOS or Linux.

## Quick start

From the project directory, open the stack picker with Node.js and `npx`. This runs the installer from GitHub without requiring a local checkout. You still need Git and Python 3.10 or later.

```bash
npx github:IsaacHatilima/skills --project .
```

The installer looks for the `codex` and `claude` commands on `PATH`. The picker shows which assistants it will set up.
If it finds neither, it stops before writing any files. For an editor-only install, CI or a shared project, you can
choose `--host codex`, `--host claude` or `--host both` yourself.

Press **→** to see the skills in the highlighted stack and **←** to hide them. Select one or more stacks with **Space** and press **Enter**. Each selection installs the entire stack plus TypeScript. Project installs detect frontend dependencies in `package.json` and add the [frontend design skills](skills/frontend/index.md) automatically. With no stacks checked, **Enter** installs only the shared tools. Every installation includes brainstorming, learning, Factory and all quality skills.

Omit `--project .` to install for your account. To list the choices or skip the picker, pass the same arguments as [`./install`](#installing).

```bash
npx github:IsaacHatilima/skills --list
npx github:IsaacHatilima/skills --project . laravel-go
npx github:IsaacHatilima/skills --project . basic
npx github:IsaacHatilima/skills --project . --host both basic
```

If you prefer a local checkout, you can run the Python installer directly without Node.js.

```bash
git clone https://github.com/IsaacHatilima/skills.git ~/skills
~/skills/install                      # choose stacks for your account
~/skills/install --project ~/code/app # or for one project
```

Start a new session to load the commands. You can brainstorm independently of Factory.

| Task | Codex | Claude Code |
|---|---|---|
| Explore an idea | `$planning-brainstorming <idea>` | `/planning-brainstorming <idea>` |
| Build a feature | `$factory <description>` | `/factory <description>` |

```text
install                    installs the skills, and the factory, for your account or a project
agents/
  factory/                 the factory workflow: AGENT.md, roles, bin/, templates/
skills/
  catalog.md               the skill index the factory resolves skills from
  laravel-rust/<name>/     one folder per skill, with a SKILL.md
  laravel-go/<name>/       domain-driven Laravel Go features
  laravel-php/<name>/      the Laravel (PHP) skills, the same way
  nest/<name>/             the NestJS skills
  typescript/<name>/       TypeScript rules for any stack
  frontend/<name>/         one web UI concept per skill, such as table design
  planning/brainstorming/  brainstorm and grill an idea, one question at a time
  knowledge/learning/      retrieve and record project lessons
  quality/<name>/          review skills included in every install
  archive/                 the previous skills; never installed
tests/                     python3 -m unittest discover -s tests
```

## Agent workflows

[Factory](agents/factory/README.md) builds descriptions into reviewed, documented pull requests: intake, specification, implementation, a scripted gate, routed reviews, learning from confirmed fixes, feature documentation, and approval. It is adapted from the ZazenCodes software factory v2 and, like the original, licensed under the [GPLv3](agents/factory/LICENSE).

After [installation](#installing), try `$factory add a login page` in Codex or `/factory add a login page` in
Claude Code. Factory prepares the project automatically on the first job and continues with your original request.
Use `/factory run` to resume queued jobs or `/factory mitarbo <task-key>` to read one named task through the host's
connected Mitarbo tool. Plain descriptions need no task-service connection. GitHub hosts branches and pull requests.
Factory creates no issues or labels. `AGENT.md` defines the workflow and `SKILL.md` exposes the command.

Add future workflows under `agents/<name>/`, with an `AGENT.md` entrypoint and the roles or command adapter they need. An E2E or security-testing workflow can work directly on existing code and reuse the shared library.

## Skills

Every skill lives in `skills/<group>/<name>/SKILL.md`. Use lowercase, hyphenated names and YAML `name` and `description` fields that say when to use the skill. Add supporting files only when needed. Register each skill in [the catalog](skills/catalog.md) as `<group>/<name>`. It installs as `<group>-<name>`.

Choose complete stacks in the picker or on the command line. The four stack names are `laravel-rust`, `laravel-go`, `laravel-php` and `nest`. The picker counts skills from each stack's folders, so new skills join the stack automatically. TypeScript and any frontend design skills install once even if you select multiple stacks. Use `basic` for the shared tools alone. Individual skill names are no longer accepted as installation arguments. The installer skips `skills/archive/`.

**Frontend detection.** Account-wide stack installs include every frontend design skill. With `--project`, the installer
checks the target directory's `package.json` for frontend packages such as React, Vue, Svelte, Angular, Vite,
`@inertiajs/vite` or Tailwind CSS. It checks dependency names in `dependencies`, `devDependencies`, `peerDependencies`
and `optionalDependencies`. A missing or invalid manifest, or one with only API and general tooling dependencies,
leaves the `frontend/` group out. Each stack's own skills stay together.

Run `./install --project . --list` to preview the selection. Rerunning the installer after removing frontend dependencies
removes the group's entries from the managed instructions and leaves existing files on disk.

All coding skills share a [120-character line limit](skills/catalog.md#code-line-length). UI rendering, styles, email templates, PDF generation and similar layout code can run longer. The installer includes this rule in the agent instructions.

[Laravel Go](skills/laravel-go/index.md) pairs with the starter's `.agents/skills/` and the guides bundled with `go.laravel.com`. Each domain keeps its HTTP code in `handlers/<resource>/handler.go`, permissions in `policy.go`, typed inputs and rules in `validation/`, and business operations and queries in `actions/`. Each operation has its own validation and action files.

## Installing

It needs `git` and `python3` 3.10 or later. Everything goes into your home directory, for every project, unless you pass `--project`.

```bash
./install                                  # open the stack picker
./install --list                           # show stacks, skill counts and shared tools
./install --project . --list               # check frontend detection for this project
./install basic                            # shared tools only
./install laravel-go                       # one stack plus TypeScript, frontend and the shared tools
./install laravel-rust laravel-php nest    # multiple stacks
./install all                              # every stack
./install --project ~/code/app laravel-go  # install into one project
./install --host codex basic               # only Codex, regardless of detection
./install --host claude basic              # only Claude Code
./install --host both basic                # both assistants, even if neither command is on PATH
```

| Key | Action |
|---|---|
| **↑/↓** or **j/k** | Move between stacks. An open skill list follows the highlight. |
| **→** / **←** | Show or hide the highlighted stack's skills without changing your selection. |
| **Page Up** / **Page Down** | Browse a skill list that spans several pages. |
| **Space** | Toggle the whole stack. |
| **a** | Select or clear all stacks. |
| **Enter** | Install the selection and shared tools. |
| **q** or **Esc** | Cancel without writing. |

Fully installed stacks start checked. A partial installation shows its installed count and starts unchecked. Clearing a stack leaves existing files in place. In scripts or CI, pass a stack name, `basic` or `all`.

Both project and account installs default to `--host auto`. The installer checks for executable commands without
running them. Existing project files and settings directories do not count as installed assistants. Rerunning the
installer leaves files for any other assistant in place. You can use `--list` even if neither command is available.

Each skill has one copy in `.ai/skills/` (`~/.ai/skills/` for your account). Laravel Boost projects use `.skills/`
because Boost manages `.ai/skills/`. For each detected or selected assistant, the installer adds an
`## Installed skills` block listing the skills and when to use them. It preserves everything outside the block.

| Assistant | Project instructions | Account instructions |
|---|---|---|
| Codex | `AGENTS.md` | `~/.codex/AGENTS.md` |
| Claude Code | `CLAUDE.md` | `~/.claude/CLAUDE.md` |

When `CLAUDE.md` imports `@AGENTS.md`, the shared block goes in `AGENTS.md` once. If a project has `AGENTS.md` and
no `CLAUDE.md`, the installer creates `CLAUDE.md` with that import when setting up Claude Code.

In a project whose formatter reads `.prettierignore` (it has one, or `package.json` names Prettier, oxfmt or vite-plus), the installer also lists the files it installs in a managed block there, so a fresh install passes the project's format check. They stay the installer's copies: formatted to the project's style, the next install would see them as changed.

- **Skills.** Each `skills/laravel-rust/<name>/` becomes `.ai/skills/laravel-rust-<name>/`, with that `name`.
- **Catalog.** `skills/catalog.md` goes to `.ai/skills/catalog.md`. The factory resolves skills through it.
- **Factory.** Every install puts Factory in `.ai/skills/factory/`. Each detected or selected assistant gets its own
  command and roles. Claude Code uses `.claude/skills/factory/SKILL.md` (`/factory`) and `.claude/agents/<name>.md`.
  Codex uses `.agents/skills/factory/SKILL.md` (`$factory`) and `.codex/agents/<name>.toml`. Each role keeps its
  [assistant-specific settings](agents/factory/README.md).

To update, rerun the same `npx` command or pull your local checkout and rerun `./install`. If installed files differ, review the listed paths before adding `--force` to overwrite them.

### After installing

- **Start a new session.** Claude Code and Codex read `CLAUDE.md`, `AGENTS.md`, agents and commands when a session starts, so an open session won't see the install.
- **Skills need nothing else.** Agents read the block in the instruction files and open the skill a task needs.
- **Brainstorming** is available directly from the skill picker. The installer registers a short pointer in
  `.agents/skills/planning-brainstorming/` for Codex and `.claude/skills/planning-brainstorming/` for Claude Code.
  Both read the same installed skill. Brainstorming never starts a Factory job.
- **Factory sets up the project on the first job.** It configures and verifies the project's checks, writes the
  dashboard, updates project instructions and commits the setup. The job starts once that setup reaches its base
  branch. With GitHub delivery, this can require approval to push or merge the setup. Use `$factory setup` in Codex
  or `/factory setup` in Claude Code if you want to prepare a project in advance or revisit its settings.
- **Codex loads a project's agents only once you trust the project.** Until then, `.codex/agents/*.toml` are ignored and the factory's roles don't appear as agent types. Trust it when Codex first asks in that folder, or run `codex exec --trust` there once.
- **The factory's UI and UX reviewers drive a browser.** Unless a project's `AGENTS.md` names another browser workflow, install [agent-browser](https://github.com/vercel-labs/agent-browser) once per machine: `npm install -g agent-browser && agent-browser install`. Without it they can only read the code.
- **Claude Code and Codex share it.** One install covers both, and setup's files serve both. Run the factory from one of them at a time per project, because two orchestrators can pick up the same job. The dashboard counts both tools' subagents: tokens always, and dollars for models listed in `prices_usd_per_mtok` in `factory/config.json`. Add your Codex models' prices there to see their cost. Costs count only subagents started from a session in this repository, and only from each job's start, so run the factory from the project, not from a session in another folder.
- **Worktrees see only what their branch has.** A project install exists only on branches that contain its commit, so a thread working in another worktree won't find it. When you work in many worktrees, as T3 Code does, install for your account instead.

## Tests

```bash
python3 -m unittest discover -s tests
```

They cover the factory's scripts end to end, the installer and its checklist, and the library's consistency: every skill in the catalog, names matching folders, and links that resolve. Any `python3` runs them, including macOS's 3.9: the factory's scripts re-run themselves under a newer Python they find. Use 3.11 or later for full coverage; older versions skip the test that reads the Codex agents' TOML.
