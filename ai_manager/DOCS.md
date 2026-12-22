# AI Manager

AI Manager runs Claude Code, Codex and Antigravity inside Home Assistant, with their MCP servers,
their accounts and an admin page to manage all of it.

It is two projects. This app is the container: the image, the services, the terminal and the screen
in Home Assistant. [AI Manager Service](https://github.com/Vecchete/ai-manager-service) is the
application that runs in it, and it updates itself.

## Install and first start

AI Manager runs on Home Assistant OS, as this app.

1. In **Settings > Apps > App store > Repositories**, add `https://github.com/Vecchete/ha-ai-manager`, then
   install **AI Manager**.
2. Give it your GitHub token in the app's **Configuration** (see **Resources** below), start the app and open
   **AI Manager** in the sidebar.
3. The first start installs the three agents, their account tools and the MCP servers. It takes a few minutes and
   needs internet access.
4. Open **Admin**, then **Resources**, and press **Make it now** under My house. It reads your house into a private
   repository of yours.
5. Open **MCP**. A server that waits for a key says which one, and its key button says where to get it. Type the
   keys, then press **Apply**.
6. Open **Agent** and add an account to each agent with its **+**.
7. Open **Terminal** and run `claude`, `codex` or `agy`.

The agents can look after your house now, but not the operating system under it. If you want that too, see **Root
access** below.

## The Home folder and my-house

The agents work in the **Home folder**, `/data/workspace/homeassistant`, where the terminal opens. AI Manager makes
it: a plain folder, not a Git repository.

- `AGENTS.md` tells the agents how to work there. A later version brings it up to date while you did not change it.
- `scratchpad/` is for scripts and outputs of one job. Nothing there is saved anywhere else.
- `my-house/` is your one private repository, `my-house`, on your GitHub account. All three agents read it as a
  skill: your rooms and devices, your decisions, and your passwords, each encrypted. The key stays on this computer
  and Home Assistant's backups of the app hold it. Keep a backup: without the key the passwords cannot be read. The
  other facts stay readable in the private repository.

A new install with the same token finds your `my-house` again. AI Manager saves it every hour.

`my-house/jobs.yaml` holds your own scripts that run by themselves, such as a weekly check of the house. AI Manager
starts each when it is due and tells Home Assistant about one that fails. The Resources page counts them.

A Home folder made by an older version, or one that was a Git checkout, is moved once to
`/data/workspace/.previous/`. It is never deleted, nothing is copied out of it, and a Home Assistant notice says
where it is.

## The screen

The app's screen in Home Assistant has two tabs.

- **Terminal**: the terminal of the Claude add-on. Every tab joins the same tmux session, so closing
  the page leaves a long agent session running. It keeps 50000 lines, takes the mouse, and sends and
  receives files with `sz` and `rz`.
- **Admin**: the admin page, with these pages in its sidebar:
  - **MCP**: the servers in use, by kind. The bag icon opens the marketplace with the rest.
  - **Agent**: Claude Code, Codex and Antigravity with their accounts, then the Git identity and the SSH key.
  - **Resources**: My house, your GitHub token and the skills from GitHub.
  - **Performance**: the load, the memory and the storage, by what each process belongs to.
  - **Backup and Restore**: your keys, sign-ins and memories in one sealed file.
  - **Update**: what runs, **Update now**, and how often it updates.
  - **About**: the versions of the app and of the application, and when it last updated.

A server you turn on or off waits for **Apply**, so you can still change your mind. What can't be
undone, such as forgetting an account, asks first.

## The ports

The admin page also answers on the app's own port, without the tabs and without the terminal. The port is 8765 by
default. Open `https://<your Home Assistant>:8765/` from another machine. The app makes its own certificate, so the
browser asks once whether to trust it. The page asks for no password: anyone on your network can open it and change
what it changes.

Port 3401 serves Yep Anywhere, the agents' sessions in a browser or on a phone, over HTTPS and without a password.
To close a port, clear it in the app's **Network** section. Every other port of that section (the MCP servers, and
GenieACS for routers) is off until you set it.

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

AI Manager installs the newest Claude Code, Codex and Antigravity, and updates them with itself.
**Update now** on the Update page does it at once.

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

Below the agents, **Git identity** sets the name and email of every commit the agents make, and
**SSH key** makes the key they use for Git over SSH. **Add to GitHub** puts it on your account.

## Resources

- **My house**: whether it exists, is private and is saved, when GitHub last got it, how many passwords it keeps,
  when the house was last read, and what is wrong. **Make it now** makes it, or connects the one your account has.
  **Save now** saves it, and **Read the house again** reads Home Assistant into it. In the terminal it is
  `ai-manager house status`.
- **GitHub token**: kept in the app's credential stash. Once the app has started, the field in **Configuration** only
  says that it is stored, so nothing that looks at the app can read it. Change it here or there. AI Manager keeps your
  `my-house` and your skills with it, git pushes with it from the terminal, and the github server uses it. Make a
  classic token at https://github.com/settings/tokens/new with the `repo` scope, and `admin:public_key` if AI Manager
  may add its SSH key to your account. A fine-grained token works too: give it all repositories, with Administration
  and Contents set to read and write, and Git SSH keys for the SSH key.
- **Skills from GitHub**: each repository you add is checked out in `/data/claude/skills/<name>` and read by the
  three agents as a skill. A repository named like `lights-skill` gives the skill `lights`. Its top folder needs a
  `SKILL.md`. When you remove one, a checkout with work of its own moves to `/data/workspace/.previous/skills/`.

AI Manager saves and fetches every hour. It never pulls over your changes: a skill with changes or commits of its
own is left as it is, and the page says so.

## Instructions

Each agent reads an AGENTS.md that AI Manager builds from its rules for the servers that are on. Your own
instructions go in the Home folder's `AGENTS.md`, and facts about your house in `my-house`.

## What the app can reach

The app has the rights of a full workstation inside Home Assistant, so its agents have them too:

- Your Home Assistant configuration at `/homeassistant`, read and write.
- Its own folder at `/config`, and the folders of every app at `/app_configs`.
- `/share`, `/media`, `/backup` and the local apps folder at `/local_apps`, read and write.
- `/ssl`, read only.
- Home Assistant's API, and the Supervisor's API with the manager role: it can install, start, stop
  and update apps. The servers that need it get the app's token. The terminal doesn't, so an agent
  can't send it anywhere by mistake.
- The admin port and Yep Anywhere's port on your network, open to anyone on it.

With full access an agent changes anything in that list without asking, other apps and your backups
included.

The operating system underneath is closed to it, until you open it: see the next section.

The image carries a toolbox for network and media work: `tcpdump`, `tshark`, `termshark`, `nmap`, `masscan`,
`arp-scan`, `mtr`, `bmon`, `iptraf-ng`, `iperf3`, `speedtest-cli`, `dig`, `snmpwalk`, `mosquitto_pub`, `ffmpeg`,
ImageMagick, `sqlite3`, `shellcheck`, `bat`, `fd` and more. Some of them need `sudo`.

You can add programs of your own, in the terminal or by asking an agent. They stay:

- `sudo apt-get install` for a Debian package. Home Assistant makes the app's container anew at every start, so
  AI Manager installs it again shortly after. `sudo apt-get remove` ends that, `ai-manager app programs` lists
  what is kept, and Home Assistant tells you about one that did not come back.
- `npm install -g`, `uv tool install` and `go install` for a program from npm, PyPI or Go. It is in `~/.local/bin`
  and lasts like your other files.

This needs AI Manager of 23 December 2026 or newer. It updates itself, and keeps the Debian packages you install
from the next start of the app after that update.

## Root access: the system's shell

In the app's own container the agents can be root, with `sudo`. The operating system under it is closed to them:
Docker, the system's services, the kernel's settings and the system files. Most jobs don't need those, because
settings, disks, the network, logs, updates and backups go through Home Assistant. Some do: seeing and clearing what
Docker keeps, restarting a service of the system, adding a kernel module or a udev rule, or reading temperatures.

To let the agents in:

1. In Home Assistant, open **Settings > Apps > AI Manager**. The switch is on the **Info** tab, under **Controls**.
2. Turn **Protection mode** off.
3. Press **Restart** in the same place. This ends the sessions that run in the app.

To check, ask an agent whether it can reach the system's shell, or run this in the terminal:

```sh
python3 ~/.claude/skills/home-assistant-os/scripts/host_shell.py status
```

To take it back, turn **Protection mode** on and restart the app. Nothing stays behind on the system. An update of the
app leaves the switch as you set it.

Before you turn it off, know this:

- **It is root on the machine that runs your house.** An agent can then read every file on it, stop Home Assistant or
  erase the disk. Their instructions tell the agents to ask you before they change something there. That is an
  instruction, not a lock. Keep a backup somewhere else.
- **Whoever can talk to your agents has it too.** The terminal needs a login to Home Assistant. Yep Anywhere's port
  does not: anyone on your network can use it. Clear that port in the app's **Network** section if you don't want that.
- **Only a person can turn the switch.** Home Assistant refuses an app that tries to turn its own.
- **Home Assistant warns about it.** While the switch is off, the app's page says "Protection mode disabled!". The
  app's security rating is 1, the lowest, even while the switch is on, because the app is able to ask for this.

How it works: with Protection mode off, Home Assistant gives the app access to Docker. For each command, AI Manager
starts a small container of its own image that steps into the system, runs the command and is gone again. It makes no
key and no password.

A key is the other way in. It also works from your own computer, and with the switch left on. Ask an agent how to
reach the operating system by SSH.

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

The only options of the app's Configuration screen are the GitHub token and the log level.
Everything else is on the admin page.

## Moving from an older version

The first start of 0.5 removes what 0.4 kept in the app's data and the new application does not use. Your sign-ins
stay. The Claude Code folder moves to `/data/claude`, which `~/.claude` links to.

From 0.6 the Home folder is a plain folder and the Home folder option is gone. Your old Home folder moves to
`/data/workspace/.previous/`. Skills that its `ai-manager.yaml` named are removed; a checkout with work of its own
moves to `/data/workspace/.previous/skills/`. AI Manager brings its own skills, and your facts go in `my-house`.

## Backups

Home Assistant's backups include the app's data: the credential stash, the accounts and sign-ins, the
agents' settings, the servers' data, the Home folder with `my-house` and its key, and your skill checkouts.
Installed programs, caches and logs are left out, because the app installs them again. A program you put into the
agents' home yourself is kept. The first start after a restore installs what was left out and takes some minutes,
as the very first start did.

## Problems

- **A server stays on Starting**: its install hasn't finished, or failed. Its **i** shows the message
  and its log.
- **A server waits for a key**: its key button says which key and where to get it.
- **My house needs a look**: the Resources page says what is wrong. An agent can fix it with you.
- **An agent says it can't find a server**: start a new agent session. Agents read their servers
  when they start.
- **A skill shows "Not pulled"**: its checkout has changes or commits of its own. Commit and push
  them from the terminal, and the next pull moves it forward.
- **The admin port doesn't answer**: check that the port is set in the app's **Network** section and
  that nothing else on the machine uses it.
- **An agent says the system's shell is closed**: Protection mode is on, or the app was not restarted after you turned
  it off. See **Root access**.
