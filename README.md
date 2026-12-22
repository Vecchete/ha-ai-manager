<p align="center"><img src="ai_manager/logo.png" alt="AI Manager" width="420"></p>

# AI Manager for Home Assistant

AI Manager is a Home Assistant app (add-on) that runs coding agents next to your Home Assistant.
It installs Claude Code, Codex and Antigravity, gives them MCP servers to work with, writes their
instructions, keeps their accounts, and puts all of it behind a terminal and an admin page in the
Home Assistant sidebar.

Everything is set on the admin page: which servers run, their keys, the accounts, your GitHub token
and your own repositories. AI Manager runs as an app on Home Assistant OS, nothing else. The app's Configuration
screen keeps only the GitHub token and the log level.

## Two projects

| Project | What it is | How it updates |
|---|---|---|
| **AI Manager** (this repository) | The container: the image, the system packages and tools, the services, the terminal, and the screen in Home Assistant | Home Assistant's app updates |
| **[AI Manager Service](https://github.com/Vecchete/ai-manager-service)** | The application: agents, accounts, MCP servers, the credential stash, your repositories, instructions and the admin page | Itself, from its repository, once a day by default |

The app bundles a git bundle of the service. At the first start the boot step clones it into
`/data/app/ai-manager`, which then follows its repository on GitHub with the app's token. A commit that needs
more than the image offers (`container-contract`) waits until the app is updated. So a fix reaches every
install without a new image.

## What you get

- **Claude Code, Codex and Antigravity**, installed on first start, updated every day, and run with
  full access as the user `agent`, since Claude Code refuses full access as root.
- **Accounts per agent**, added and rotated through
  [claude-switch](https://github.com/Vecchete/claude-switch),
  [codex-switch](https://github.com/Vecchete/codex-switch) and
  [agy-switch](https://github.com/Vecchete/agy-switch). When one account runs out, the next one
  with room takes over on its own.
- **29 MCP servers**, the ones of the Claude add-on, one definition file each, so adding or removing a
  server is adding or removing a file. Each runs once for every agent.
  The ones that need a key wait for it, and the page says where to get it.
- **A credential stash**, encrypted in the app's data, written only by the admin page.
- **Your house's record**: `my-house`, one private repository of yours, keeps what is true about your house and
  its passwords, encrypted. Skills from your GitHub account are loaded by every agent.
- **A Home folder** where the agents work and the terminal opens: a plain folder AI Manager makes.
- **One AGENTS.md per agent**, with what each server is for. Blocks can depend on the servers that
  are on, so the text never mentions a tool the agent doesn't have.
- **A screen in Home Assistant** with two tabs: **Terminal**, the one of the Claude add-on, and
  **Admin** with MCP, Agent, Resources, Performance, Update and About.
- **The admin page on its own port**, over HTTPS and without the terminal, for the other machines of
  your home.
- **Root access when you allow it**: Home Assistant's own switch, **Protection mode**, opens the operating system's
  shell to the agents. It is closed until you turn that switch off.
- **A workstation's toolbox** in the image: network capture and scanning, DNS, SNMP and MQTT. The
  runtimes and the tools of the servers are installed and kept up to date by AI Manager itself.

[DOCS.md](ai_manager/DOCS.md) explains every page, file and key.

## Install

On Home Assistant OS, add `https://github.com/Vecchete/ha-ai-manager` in
**Settings > Apps > App store > Repositories**, install **AI Manager**, start it and open it in the sidebar. Then
add your GitHub token under **Resources**. [DOCS.md](ai_manager/DOCS.md) has the first steps.

## Development

```sh
python3 -m pytest              # needs PyYAML and git, and fetches nothing
docker build -t ai-manager ai_manager   # takes the service from GitHub, or from ai_manager/service.bundle
```

`AIM_SERVICE_DIR=/path/to/ai-manager-service python3 -m pytest` also checks the app against a local checkout
of the service: its ports and its container contract. The bundle is made from the service's `main`.

`art/` holds the logo and the icon as SVG. `icon.png` and `logo.png` in `ai_manager/` are rendered from
them with `rsvg-convert` and the SN Pro font.

## Not there yet

- Exporting and importing the stash, the sign-ins and the memories as one file.
- Reaching the MCP servers from other machines on the network.
- A welcome tour.

## License

MIT
