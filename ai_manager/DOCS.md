# AI Manager

AI Manager runs Claude Code, Codex and Antigravity inside Home Assistant, with their MCP servers,
their accounts and an admin page to manage all of it.

It is two projects. This app is the container: the image, the services, the terminal and the screen
in Home Assistant. [AI Manager Service](https://github.com/Vecchete/ai-manager-service) is the
application that runs in it, and it updates itself.

## First start

1. Start the app and open **AI Manager** in the sidebar.
2. The first start installs the three agents, their account tools and every MCP server. It takes a
   few minutes and needs internet access. The bar at the bottom of the **Admin** tab shows each step.
3. Open **Admin**, then **Resources**, and add your GitHub token. Then choose your skill repositories
   and your workspace.
4. Open **MCP**. A server that waits for a key says which one, and its key button says where to get it.
   Type the keys, then press **Apply**.
5. Open **Agent** and add an account to each agent with its **+**.
6. Open **Terminal** and run `claude`, `codex` or `agy`.

## The screen

The app's screen in Home Assistant has two tabs.

- **Terminal**: the terminal of the Claude add-on. Every tab joins the same tmux session, so closing
  the page leaves a long agent session running. It keeps 50000 lines, takes the mouse, and sends and
  receives files with `sz` and `rz`.
- **Admin**: the admin page, with these pages in its sidebar:
  - **MCP**: the servers in use, by kind. The bag icon opens the marketplace with the rest.
  - **Agent**: Claude Code, Codex and Antigravity with their accounts, then the Git identity and the SSH key.
  - **Resources**: your GitHub token, your skill repositories and your workspace.
  - **Performance**: the load, the memory and the storage, by what each process belongs to.
  - **Update**: AI Manager Service, the agents and the app, with what runs and when they update.
  - **About**: the configuration, its problems, the AGENTS.md of each agent, and the log.

A server you turn on or off waits for **Apply**, so you can still change your mind. What can't be
undone, such as forgetting an account, asks first.

## The admin port

The admin page also answers on the app's own port, without the tabs and without the terminal. The
port is 8765 by default, and you can change it in the app's **Network** section.

Open `https://<your Home Assistant>:8765/` from another machine. The app makes its own certificate,
so the browser asks once whether to trust it. The page asks for no password: anyone on your network
can open it and change what it changes, like the other services of your home. To close it, clear the
port in the **Network** section.

The terminal is only on the Home Assistant screen, which only Home Assistant administrators can open.

## MCP servers

AI Manager knows 29 servers, the ones the Claude add-on ran, and turns on every one it can.

- A switch turns a server on or off for the three agents at once. **Apply** makes the changes happen,
  **Discard** forgets them. What you choose is kept in the app's data, so it stays after a restart, an
  update or a new default.
- A server that needs a key waits for it. Its key button lists each key with where to get it, and
  **Forget** takes a saved one away. A key you type for a server you're turning on waits with the
  switch until **Apply**.
- AI Manager runs each server once for every agent, on a port of its own from 8000 to 8999 that only
  the app reaches. A server that speaks over its standard input and output runs behind a bridge that
  serves it over HTTP. A remote server, such as context7, runs elsewhere and the agents reach it
  directly.
- The **i** of a server says why it matters, how it runs and what it installs, with its log and a
  restart button.

The keys live in the app's credential stash, a file encrypted with a key of its own, both in the
app's data. Only the admin page writes it. The page never shows a saved key again.

## Agents and accounts

AI Manager installs the newest Claude Code, Codex and Antigravity, and updates them every day.
**Update them now** on the Update page does it at once.

They run with full access, as their harness settings say: Claude Code in bypass permissions mode,
Codex with no approvals and no sandbox of its own, Antigravity with every tool allowed. They run as
the user `agent`, whose home is `/data/home`, since Claude Code refuses full access as root. `agent`
can run anything as root with `sudo`, without a password.

Each agent can have several accounts, kept and rotated by
[claude-switch](https://github.com/Vecchete/claude-switch),
[codex-switch](https://github.com/Vecchete/codex-switch) and
[agy-switch](https://github.com/Vecchete/agy-switch). The app installs them on its first start.

- **+** adds an account: a sign-in gives you a link and a code to paste back, or a code to type on
  the vendor's page, and a key is pasted once.
- **Rotation** moves to the next account with room when the one in use runs out, in the order of the
  list. The arrows change that order.
- **Use** makes an account the one new sessions run on. A pin marks an account you chose by hand while
  rotation is on.
- **Sign in** signs an account in again, **New key** replaces the key an account keeps, and
  **Fallback** lets a Claude long-lived token stand in for the claude.ai account of the same
  subscription.
- Every 5 minutes the app runs each tool's rotation check, and every 4 hours it refreshes the sign-ins.
- In the terminal, `ai-manager login claude` (or `codex`, or `agy`) signs an account in with the
  tool's own sign-in.

Below the agents, **Git identity** sets the name and email of every commit the agents make, and
**SSH key** makes the key they use for Git over SSH. **Add to GitHub** puts it on your account.

## Resources

Your own repositories, which AI Manager keeps checked out for the agents.

- **GitHub**: a token, kept in the stash. AI Manager lists and clones your repositories with it, git
  pushes with it from the terminal, and the github server uses it. Make a classic token at
  https://github.com/settings/tokens/new with the `repo` scope, and `write:public_key` if AI Manager
  may add its SSH key to your account. A fine-grained token works too.
- **Skills**: every repository you choose is checked out in `/data/skills/<name>` and loaded by the
  three agents as a skill. A repository named like `homeassistant-skill` gives the skill
  `homeassistant`. Its top folder needs a `SKILL.md`.
- **Workspace**: one repository, checked out in `/data/workspace/<name>`. The terminal opens there.
  Without one it opens in `/homeassistant`.

AI Manager pulls every hour, and when you press the pull button. It only ever moves a checkout
forward: one with changes or commits of its own is left as it is, and the page says so. Pushing is
the agents' work, or yours.

## The config folder

Home Assistant shows the app's own folder as `addon_configs/<slug>_ai_manager`, and the app sees it as
`/config`. Files there add to what AI Manager ships, or replace it:

```
mcp-servers/<name>.jsonc   an MCP server definition, or one that replaces the built-in one of that name
harness/claude.jsonc       settings added to the ones AI Manager writes for Claude Code
harness/codex.jsonc        the same for Codex
harness/agy.jsonc          the same for Antigravity
instructions/*.md          text added to every agent's AGENTS.md, in file name order
skills/<name>/SKILL.md     skills copied to every agent
```

The files are JSON with comments and trailing commas allowed. A definition follows the structure of
[docs/definitions.md](https://github.com/Vecchete/ai-manager-service/blob/main/docs/definitions.md),
and `mcp-servers.example.jsonc` shows one. Harness settings are merged key by key
with the built-in ones, so this lowers Claude Code's effort and keeps everything else:

```jsonc
// harness/claude.jsonc
{ "settings.json": { "effortLevel": "high" } }
```

A file with an error is not used as it is: AI Manager falls back to the last copy of the folder that
applied cleanly, and the About page names the file and the place. Changes apply when you press
**Apply again** on the About page, or at the next start.

## Instructions

Each agent reads an AGENTS.md built from the instructions, with a list of the servers that are on and
what each one is for. A part can keep lines only for some setups:

```markdown
<!-- ai-manager: when server homeassistant -->
Use the homeassistant server before you edit YAML by hand.
<!-- ai-manager: end -->

<!-- ai-manager: when not agent codex -->
Codex doesn't read this.
<!-- ai-manager: end -->

<!-- ai-manager: servers -->
```

The `servers` marker is where the list of servers goes. Without it the list goes at the end.

## What the app can reach

The app has the rights of a full workstation inside Home Assistant, so its agents have them too:

- Your Home Assistant configuration at `/homeassistant`, read and write.
- Its own folder at `/config`, and the folders of every app at `/addon_configs`.
- `/share`, `/media`, `/backup` and the local apps folder at `/addons`, read and write.
- `/ssl`, read only.
- Home Assistant's API, and the Supervisor's API with the manager role: it can install, start, stop
  and update apps. The servers that need it get the app's token. The terminal doesn't, so an agent
  can't send it anywhere by mistake.
- One port on your network, the admin port, open to anyone on it.

With full access an agent changes anything in that list without asking, other apps and your backups
included.

The image carries a toolbox for network and media work: `tcpdump`, `tshark`, `nmap`, `mtr`,
`iperf3`, `dig`, `snmpwalk`, `mosquitto_pub`, `ffmpeg`, ImageMagick, `sqlite3`, `shellcheck` and more.

## Updates

AI Manager has three things that update.

- **The app** comes with Home Assistant's app updates. It holds the system packages, the services, the
  terminal, and a bundle of AI Manager to start with.
- **AI Manager**, the application, is a git checkout in `/data/app/ai-manager`. It fetches its repository
  on GitHub with the app's token every two hours and moves to the new commit only when it is ahead and
  the image can run it. The Update page shows it.
- **The agents** and the tools AI Manager installs (Node.js, uv, the servers) update with it.

A commit that needs a newer app waits until the app itself is updated, and the Update page says so. When an
app update brings a commit the checkout does not have, and the checkout has no unsaved changes, it moves
forward to it.

The only options of the app's Configuration screen are the GitHub token, the Home folder and the log level.
Everything else is on the admin page.

## Moving from 0.4

The first start of 0.5 removes what 0.4 kept in the app's data and the new application does not use: its
releases, tools, servers, logs and state. Your sign-ins, your skills and your workspace stay. The Claude
Code folder moves to `/data/claude`, which `~/.claude` links to.

## Backups

Home Assistant's backups include the app's data: the credential stash, the accounts and sign-ins, the
agents' settings, the servers' data, your skill and workspace checkouts, and the last working copy of
the config folder. Installed programs, caches and logs are left out, because the app installs them
again.

## Problems

- **A server stays on Starting**: its install hasn't finished, or failed. Its **i** shows the message,
  and the log on the About page says why.
- **A server waits for a key**: its key button says which key and where to get it.
- **The config folder shows "An earlier copy"**: a file there has an error. The About page names the
  file and the place.
- **An agent says it can't find a server**: start a new agent session. Agents read their servers
  when they start.
- **A repository shows "Not pulled"**: its checkout has changes or commits of its own. Commit and push
  them from the terminal, and the next pull moves it forward.
- **The admin port doesn't answer**: check that the port is set in the app's **Network** section and
  that nothing else on the machine uses it.
