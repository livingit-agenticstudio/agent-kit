# agent-kit

The agent kit is what you install in Claude Code to work the issues in Agentic Studio the way we do. It decides how
much model and effort an issue needs, builds it test-first in its own git worktree, checks the work before it says
done, and blocks destructive git commands. It can also turn your own Claude Code year into a recap page. This repo
holds the agent kit and its marketplace.

## Install

From the repo you build in. You need git and no GitHub account:

```
claude plugin marketplace add https://github.com/livingit-agenticstudio/agent-kit.git
claude plugin install agent-kit@agentic-studio
claude
```

Use the full address. The short `owner/repo` form tries SSH first, and a developer with no GitHub account has no key.

The agents also need the connection (MCP) to the customer you work for. It goes from your agent to that customer's work
in Agentic Studio, and your agent sees only that customer. Studio shows the connection's address and the
`claude mcp add` command under **Agenter**, for each customer you are assigned to. Claude Code opens the browser the
first time, and you sign in with your Studio account.

A team can also name the marketplace and enable the agent kit in the repo's `.claude/settings.json`, so Claude Code
offers to install it when you trust the folder.

To get a new version, run `claude plugin marketplace update agentic-studio`, or use `/plugin`, Marketplaces, Update
marketplace. An agent kit turned on by `.claude/settings.json` is not listed as installed, so `claude plugin update`
does not apply to it.

## What is in it

- `choose-lane` skill: reads the issue, picks a lane, starts the matching agent, and runs one review round.
- `quick-fix`, `feature-dev` and `feature-dev-secure` agents: worktree, change, checks, a pull request linked to the
  issue. Each may use only file, shell and skill tools and the `agentic-studio` MCP tools it needs.
- `tdd` and `verify-before-done` skills.
- `claude-code-wrapped` skill: an animated year recap of your own Claude Code use, read from `~/.claude` on your
  machine. Ask for your Claude Code Wrapped. It needs `python3`, and nothing leaves your machine unless you publish the
  page.
- A git guardrail hook. It blocks force pushes, pushes to or from the default branch, deleting branches, refs, reflogs
  or stashes, `reset --hard`, `clean -f`, discarding the whole tree, and skipping the repo's hooks. It reads the command
  the way the shell does, so text that only mentions git passes. A command it cannot read is blocked.

| Lane            | Agent                | Model  | Effort |
| --------------- | -------------------- | ------ | ------ |
| Small           | `quick-fix`          | haiku  | medium |
| Normal          | `feature-dev`        | sonnet | medium |
| Large           | `feature-dev`        | opus   | medium |
| Large, security | `feature-dev-secure` | opus   | high   |

The model is set on the call, and the effort in each agent's file. Between two lanes it takes the higher one, and an
agent that hands back reruns the issue one lane up. [docs/dry-run.md](docs/dry-run.md) walks one issue through each
lane, and one through a repo without the starter kit.

## With and without the starter kit

The [starter kit](https://github.com/livingit-agenticstudio/starter-kit) is a template for a new app repo. Its own
`work-an-issue`, `write-an-issue` and `issue-reviewer` belong to the team and stay in the repo.
When `work-an-issue` reaches its Build step, `choose-lane` takes over. Without the kit, `choose-lane` runs the whole flow
with the same MCP tools, and the repo's `AGENTS.md` or `CLAUDE.md` gives the commands, the checks and the code host.
Without an `issue-reviewer`, the review is a general-purpose agent told to only read: that is an instruction in its
prompt, not a limit on its tools.

## What it will not do

- Close an issue or show an initiative to the customer. Merging the pull request closes the issue, and a person on the
  team decides what the customer sees.
- Merge. When to merge is the team's decision under the repo's own rules.
- Change anything in your repo when it updates.
- Run without Claude Code.

## Trust

An agent kit release runs on your machine: its hook runs before every shell command, and its agents run commands in
your repo. Only Livingit's maintainers with write access to this repo can publish a release. A merge to `main` is a release: a
new install or a marketplace update gets the head of `main`, and an existing install picks it up when `version` in
`.claude-plugin/plugin.json` is raised. `main` is protected: changes go through a pull request, with no force push and no
deletion. Versions are tagged (`v1.0.1` and on).

You decide how updates arrive:

- **Turn auto-update off:** `/plugin`, Marketplaces, `agentic-studio`, turn off auto-update. Or set `"autoUpdate": false`
  on the marketplace in `.claude/settings.json`. Update by hand with `claude plugin marketplace update agentic-studio`.
- **Pin a version:** add `"ref": "v1.0.1"` to the marketplace's `source` in `.claude/settings.json`. You stay on that tag
  until you change it.

## Develop

```sh
claude plugin validate . --strict
tests/block-destructive-git.test.sh
tests/agents.test.sh
claude --plugin-dir .
```

Every file is in English, in plain sentences. No file names a person, a team's internal script or an issue label.
