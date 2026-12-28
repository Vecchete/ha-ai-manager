# Changelog

## 0.18.1

- After a power cut, AI Manager starts again by itself, also when the cut left some of its own files empty. They come
  back.
- With AI Manager's own update at the same time:
  - A power cut or a full disk loses none of your choices, such as the servers that are on and your automations.
  - The page **Update** says when AI Manager can't update itself, and what to do.
  - Back leads to the place where you left a page.

## 0.18.0

- A dot on the tab **Terminal** says that an agent there waits for you: it is done, it asks something or it stopped
  with an error. It comes while you are in Chat or Admin, and goes when you open the Terminal.

## 0.17.1

- In the tab **Terminal**, the bar at the bottom shows the title of the agent that is running, such as what it works
  on. A phone shows a bell there when the agent waits for you.

## 0.17.0

- AI Manager reaches the system under Home Assistant in a second way, over the system's own bus. It is faster, and it
  works while Docker hangs. A job an agent starts there can go on by itself.
- In the tab **Terminal**, `ai-manager app shell` opens the system's command line as root.
- The installation has eight steps.
- The agents know what they can do for you on the system, and offer it.

## 0.16.0

- With AI Manager's own update at the same time:
  - `my-house` can hold your house in numbers, such as the size of each room. Give an agent your floor plan: it writes
    down the sizes and draws each floor for you to check.
  - The agents understand Portuguese of Brazil in every job.
  - Text in a picture is read with its accents, in every language with Latin letters.
  - The agents know how to work with the routers of about twenty more brands.

## 0.15.0

- AI Manager now talks to Home Assistant over the connection Home Assistant made for apps. The old one is there in case
  the new one fails. There is nothing to do, and nothing looks different.

## 0.14.1

- Nothing changes for you today. Home Assistant will one day stop giving apps their key to the Supervisor by itself.
  AI Manager asks for it now, so it keeps working then.

## 0.14.0

- Programs you installed with `apt` are back shortly after a start, without downloading them again. Programs from
  a `.deb` file come back too.
- `pip install` works, without `sudo`, and what it installs stays.
- Every Debian package can be installed now, and `man` finds the manual pages of what you add.
- With AI Manager's own update at the same time: **Claude Code** follows its newest release, and ChatGPT's **Codex**
  starts although one of the MCP servers is down.

## 0.13.0

- A new install opens on **Admin** and takes you through its start: it shows how the setup goes on, then asks for your
  AI account. One is enough, and it opens **Chat**.
- An install that is there already opens as before.
- The documentation says which plans work: **Claude** from Pro on, **ChatGPT** from Plus on, and a **Google** account
  without a paid plan. It also names the switch **ChatGPT** needs before it takes your sign-in.

## 0.12.0

- A new install checks your **GitHub token** before anything else. When GitHub does not accept it, or a right is
  missing, AI Manager does not start, and its log and a notification say what to do. When the key or Protection mode is
  wrong too, they name everything at once. An install that already runs is never stopped for the token.
- The link for the token opens GitHub with everything filled in, **No expiration** too, and it is on the app's **Info**
  tab: **Make your GitHub token**.
- New: [Set up AI Manager, step by step](https://github.com/Vecchete/ha-ai-manager/blob/main/docs/step-by-step.md), with
  pictures of every step, and a page that lets an AI chat such as ChatGPT, Claude or Gemini take you through it.
- **Chat** says when there is no AI account yet, and leads you to the page where you add one.

## 0.11.1

- On an iPhone, an iPad and in Safari, going back in **Chat** could end on an empty page. It ends where you started now.
- With a contrast theme of your computer, only the open tab is underlined.

## 0.11.0

- New tab **Chat**: your agents' sessions in Yep Anywhere, inside AI Manager. Start a new session with an agent there,
  or go on with an earlier one.
- The tabs are **Chat**, **Admin** and **Terminal**, in this order. AI Manager opens on Chat, and after that on the tab
  you pressed last.
- Yep Anywhere always runs, and the switch that turned it off is gone. If you had turned it off, it starts with this
  update.
- Its port, 3401, is still there. Notifications on a phone and a microphone at home need it.
- If you still see two tabs after the update, your browser shows its old copy. Reload the page, or close Home
  Assistant's app on your phone and open it again.

## 0.10.1

- **AI Manager keys can't be requested.** Lucas Vecchete gives them to people he knows. The app's messages and its
  documentation say so now.
- Your **GitHub token** opens only your own GitHub account. The app no longer tries it for AI Manager's own program when
  the key is missing: only the **AI Manager key** opens that.

## 0.10.0

**From this version on AI Manager needs an AI Manager key to update itself.** Everything keeps working and your AI
tools still update, but without a key AI Manager itself stays at its version: no fixes, nothing new. **After this
update**, open the app's **Configuration** tab, paste your key into **AI Manager key** and press **Save**. Press
**Restart** when no agent is working.
[About the key](https://github.com/Vecchete/ha-ai-manager/blob/main/ai_manager/DOCS.md#the-ai-manager-key)

- New field **AI Manager key** in the **Configuration** tab. The app downloads AI Manager and its updates with it.
- A new install does not start without a key that works. Its log and a notification say why.
- The app's image no longer holds a copy of AI Manager. A new install downloads it at its first start.
- On a phone, the text under **GitHub token** is no longer cut off.

## 0.9.0

**Before you update: open the app's Info tab and turn Protection mode off.** From this version on AI Manager does not
start while it is on. If Home Assistant has already installed the update and the app has stopped, do the same and press
**Start**.

- AI Manager no longer starts while **Protection mode** is on. Its agents need the operating system under Home
  Assistant, and turning the switch off gives it to them, as root. If the app stops right after its start, the switch is
  still on: its log and a notification say so.
- A new install opens the ports of 15 tools and of GenieACS on the home network, for agents on another computer. **Your
  install keeps the ports it has.** To open the same ones, set them in the **Configuration** tab under **Network**: the
  documentation lists them.
- The documentation says of every open port what somebody on your network could do with it.

## 0.8.3

- You can turn **GenieACS** off. It frees its memory, and your routers and access points can't report to it until you
  turn it on again. Its devices and settings are kept. The switch is in **AI Manager**, on the page **About** under
  **Features**. It stays on until you turn it off.
- While GenieACS is off or starting, its address says so, and opens it once it runs. It was a bare `502 Bad Gateway`
  before.

## 0.8.2

- While Yep Anywhere is off or starting, its address says so, and opens it once it runs. It was a bare `502 Bad Gateway`
  before. You turn it off and on in **AI Manager**, on the page **About** under **Features**.
- The documentation says what is new on AI Manager's page: a default model for each account, what an update waits for,
  and the link to Yep Anywhere.

## 0.8.1

- The bar with **Terminal** and **Admin** is light or dark as Home Assistant is, no longer as the browser is. The switch
  **Dark mode** on AI Manager's page still decides when you have used it.
- The bar has the colors of Home Assistant's current release.

## 0.8.0

- An automation or a script can ask an agent, once you switch **Automations** on.
- The services and the terminal use the time zone of Home Assistant.
- Home Assistant downloads a ready-made image, so an update no longer builds on your machine.
- An update of AI Manager that does not work is taken back by itself, even when you restart the app meanwhile.
- The documentation is written anew, and the settings are translated into Brazilian Portuguese. It says plainly
  who can use the two open ports and how to close them.

## 0.7.1

- The network tools answer in the terminal and to the agents. `arp-scan`, `iftop`, `ethtool`, `nft` and others said
  "command not found", because the folders they are in were not searched.
- `bat` and `fd` work under those names.
- New in the toolbox: `bmon`, `iptraf-ng`, `termshark`, `masscan` and `speedtest-cli`.
- Documents can be turned into PDF files. AI Manager downloads Typst for that itself.

## 0.7.0

- You can give the agents root access to the machine: turn **Protection mode** off on the app's page in Home Assistant
  and restart the app. Until you do, nothing changes. **Root access** in the documentation says what it means and how to
  take it back.
- Home Assistant now shows the app's security rating as 1, also while Protection mode is on, because the app is able to
  ask for this access.
- An option that a later version of the app does not have any more is taken out of its saved configuration at the next
  start. Home Assistant wrote a warning about it into its log again and again.
- The documentation names the folders of other apps and of local apps as they are: `/app_configs` and `/local_apps`.

## 0.6.0

- The Home folder is a plain folder now, made by AI Manager, with no Git. The Home folder option is gone. An older
  Home folder moves to `/data/workspace/.previous/`, never deleted.
- `my-house`, your one private repository, keeps what is true about your house and its passwords. The Resources
  page makes it, saves it and shows its state, and `ai-manager house` does it in the terminal.
- The agents know how to look after a whole house: eighteen skills for Home Assistant, the network, energy, bills,
  heating, devices, security, voice, mail, music and maps. Ask in English or in Portuguese of Brazil.
- A skill that nothing names any more is cleaned up.
- The jobs of `my-house/jobs.yaml` run by themselves, and Home Assistant is told about one that fails.
- The agents have `uv` and `uvx`.
- Home Assistant tells you before the Spotify sign-in ends, and when Microsoft 365 is not signed in any more.
- The Microsoft 365 server no longer writes the text of your mails into its logs, and the old logs are removed.
- A backup is about 1.8 GB smaller: it leaves out programs that AI Manager installs again after a restore.

## 0.5.0

AI Manager is a self-updating application now, and the app is its container.

- The application is a git checkout in `/data/app/ai-manager`, seeded from the image's bundle and updated from
  GitHub with the app's token. A commit that needs a newer image waits until the app is updated.
- The boot step prepares `/data`, seeds or moves the checkout, makes the certificate of the LAN port, and hands the
  options, the published ports and the host's address to the application's own `app boot`.
- The page runs in plain HTTP behind the app's nginx, which serves the terminal and the page in Home Assistant and
  the page alone over HTTPS on the LAN port. Home Assistant 2026.12 or newer is required.
- A thin image: the runtimes (Node.js, uv, ripgrep, pandoc) and the tools of the servers are installed and kept up
  to date by the application, in `/data` or with `sudo`. The first start installs them and takes a few minutes.
- Every server and service of the application has its port listed, off. The page's LAN port is 8443 on 8765 and
  Yep Anywhere is 3400 on 3401.
- What 0.4 kept in `/data` and 0.5 does not use is removed at the start. The agents' sign-ins and work stay.

## 0.4.0

Everything is managed from the admin page now, and the page does a lot more.

- 29 MCP servers, one definition file each, so adding or removing one is adding or removing a file. They run once
  for every agent, and the ones that need a key wait for it.
- The MCP page is a marketplace by kind, with a key button that says where to get each key, and an
  Apply bar. The servers you turn on or off stay that way after a restart.
- A credential stash, encrypted in the app's data. Only the admin page writes it.
- The agents run with full access, as harness settings say, under the user `agent` with passwordless
  sudo, since Claude Code refuses full access as root. They update to their newest release every day.
- The Agent page has a section for each harness with its own mark, a + to add an account, a Rotation
  switch, and accounts with their usage, Use, Sign in, New key, Fallback, arrows to order them and
  Forget. The Git identity and the SSH key follow, with Add to GitHub.
- A Resources page: your GitHub token, the skill repositories every agent loads, and the workspace the
  terminal opens in. AI Manager pulls them every hour and never over your changes.
- The terminal is one tmux session that every tab joins.
- The page moves: pages cross-fade, dialogs and the bar fade in and out, a row that goes folds, an
  account you move glides. With reduced motion asked for, things only fade.
- The Configuration screen keeps only the log level and the updates. The first start moves the
  secrets, the servers you chose and the Git identity from 0.3. Configuration sources, the permission
  mode, the commit attribution and the agents' versions are gone.

## 0.3.0

The app and the application are now two projects, and the page is new.

- The application is AI Manager Service, in its own
  repository. This app is the container around it: the image, the services, the terminal and the screen in
  Home Assistant. The service updates itself, once a day unless `app_update_hours` says otherwise.
- The screen in Home Assistant has two tabs: **Terminal** and **Admin**. Admin is the new admin page:
  MCP, Agent, Performance, Update and About, in white, blue and grey.
- A logo, and an icon for the app store.
- The admin page also answers on the app's own port, over HTTPS, without the terminal and without a
  password. Clear the port in the app's Network section to close it.
- Antigravity joins Claude Code and Codex. The three are the only agents.
- Accounts and their rotation go through claude-switch, codex-switch and agy-switch.
- The container has the rights and the tools of a full workstation: the manager role, the auth API,
  every folder Home Assistant can map, and a network and media toolbox (tcpdump, tshark, nmap, ffmpeg,
  ImageMagick and more).
- New option: `app_update_hours`.

## 0.2.0

Two layers, like a container and the tooling that updates itself inside it.

- The app image is the container layer: system packages, Node, uv, ttyd, nginx, the services,
  and a bundled copy of the application. It changes only through Home Assistant's app updates.
- The application layer (the manager, its page and its built-in defaults) updates itself from
  the project's Git repository. A new release is checked before it runs: it must compile, import,
  load its built-in layer cleanly and need no newer image. A release that can't start three times
  in a row is rolled back.
- New options: `app_updates` (auto, notify or off), `app_repository` and `app_ref`.
- The Overview page shows what runs, the app image, the update settings and the last check.

## 0.1.0

First version.

- Claude Code and Codex, installed on first start and kept in the app's data folder.
- Configuration in layers: built in, Git sources, the app's config folder and the Configuration screen.
  A layer with an error falls back to its last working copy.
- MCP servers defined in YAML files. They run as services, are started by each agent, or are reached
  remotely. Home Assistant (ha-mcp), memory and a web page reader are on by default.
- One AGENTS.md per agent, built from every layer's instructions, with blocks that depend on the
  servers that are on.
- Named accounts per agent, signed in from the terminal.
- A web page in the Home Assistant sidebar: overview, servers, agents, configuration, instructions,
  terminal and log.
