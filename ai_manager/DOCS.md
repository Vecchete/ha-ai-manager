# AI Manager

AI Manager puts an AI agent to work on your Home Assistant. You ask in your own words, and the agent looks at your
house and does the job: it reads devices and logs, writes automations and dashboards, finds out why something broke.

An agent here is a program from one of three makers: **Claude Code** (Anthropic), **Codex** (the maker of ChatGPT)
or **Antigravity** (Google). You use it with your own account. AI Manager installs the three, keeps them up to date,
gives them the tools for your house and puts them in the Home Assistant sidebar.

Five things to ask it:

1. "Which devices in my house are not answering, and why?"
2. "Make an automation that turns on the hall light when the door opens at night. Show it to me before you save it."
3. "My electricity use went up this month. What is using it?"
4. "Back up Home Assistant, then tell me what could break if I update it now."
5. "Make me a simple dashboard for the tablet in the kitchen."

You can ask in your own language. The house instructions are written in English and in Brazilian Portuguese.

## What you need

- **Home Assistant OS** with Home Assistant 2026.12 or newer, on a 64-bit machine: a Raspberry Pi 4 or 5, a mini PC
  or a virtual machine.
- On a PC or a virtual machine, a processor with **AVX**. A virtual machine needs the processor type of its host.
- **Memory**: 4 GB works, without the heaviest tools: the browsers, reading text in pictures and Serena, which is for
  code. 8 GB is recommended and gets everything. At rest, a machine with 4 GB then uses about 2.2 GB, Home Assistant
  included, and one with 8 GB about 3.5 GB. An agent at work takes about 500 MB more.
- **Free disk**: 20 GB. A new install takes about 9 GB on a machine with 4 GB of memory, and 13 GB with every tool.
- **Internet**, all the time.
- A free **GitHub account**.
- A paid plan or an API key for at least one of **Claude**, **ChatGPT** or **Google**.

## What it costs

AI Manager costs nothing. The maker of the agent charges what it charges: your monthly plan, or each use of an API
key. Long jobs and automations that ask an agent count against the same plan. Some tools you can turn on, such as
Google Maps, have their own prices.

## What it may do in your house

**Everything an administrator can, and everything on the machine itself, without asking you first.** The agents run with
full access. They can read and change your Home Assistant configuration, call any device, install, stop and update apps,
open your backups and use your GitHub token on your GitHub account. The installation also gives them the operating
system under Home Assistant, as root: they can read every file on the machine, restart it or erase it.

Their instructions tell them to take care, and to ask before they do something risky. An instruction is not a lock. So
keep a Home Assistant backup somewhere else, before you install.

To take something back after the installation:

- **The operating system**: turn **Protection mode** on again. See **Root access**.
- **The two network ports** that are open: close them, if you don't use them. See **The ports**.
- **Automations that act**: choose **Only look** on the page **Automations**.
- **Remote control**: sign the agents in with an API key. See **Agents and accounts**.
- **Your other code on GitHub**: use a separate free account for AI Manager.

The full list of what the app can reach is under **What the app can reach**.

## What leaves your house

- **To the maker of the agent you use** (Anthropic, OpenAI or Google): what you type, the instructions, and whatever
  the agent reads while it works. That can be names of rooms and devices, states, logs, files and camera pictures.
  Their own privacy rules apply.
- **To GitHub**: your private repository `my-house`. Passwords in it are encrypted. The rest is readable to you and
  to GitHub. Also the agents' public SSH key.
- **To search and documentation services** (DuckDuckGo, Context7, DeepWiki): what an agent searches for.
- **To the service of each tool you turn on**, such as Google, Spotify or Microsoft.
- **Downloads**: AI Manager fetches programs and updates from their makers.
- **Remote control**, which starts after you sign an agent in: those sessions go through the servers of the agent's
  maker, and anybody who can get into your account there can reach them.

AI Manager has no server of its own.

## Install

[![Add the repository to my Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FVecchete%2Fha-ai-manager)

Do all eight steps, in this order. None is optional: the agents count on every one of them, and only a person can do
them.

1. Press the button above. Or open **Settings > Apps > App store**, choose **Repositories** in the menu, and add
   `https://github.com/Vecchete/ha-ai-manager`.
2. Install **AI Manager** from the app store. The next four steps are on its page.
3. Make a GitHub token, as the next section says, and paste it into the **Configuration** tab. Press **Save**.
4. On the **Info** tab, under **Controls**, turn **Protection mode** off. This gives the agents the operating system
   under Home Assistant. It needs no SSH. Home Assistant now says "Protection mode disabled!" on this page, and that is
   how it has to be. **Root access** says what it means.
5. In the same place, turn **Auto update** and **Show in sidebar** on.
6. Press **Start**, then **Open Web UI**. The first start takes about ten minutes. Under **Admin** you see when it is
   over: the message about setting up is gone.
7. Open **Admin**, then **Agent**, and add an account: press the **+** of Claude Code, Codex or Antigravity and follow
   the link, or paste an API key. One is enough to begin with.
8. Open **Automations** and press **Switch on**. Then, under **Limits**, choose **Look and act** and press **Save**. Now
   your automations can ask an agent. **Automations that ask an agent** says how.

## The GitHub token

AI Manager does not start without it. With the token it makes one **private repository, `my-house`**, on your own
free GitHub account. It is the main place for your house. See **my-house** below.

Make the token in four steps:

1. Sign in to GitHub, or make a free account.
2. Open
   [this link](https://github.com/settings/tokens/new?description=AI%20Manager&scopes=repo,read:org,admin:public_key).
   It fills in the name and the three rights.
3. Under **Expiration**, choose **No expiration**, or a date you will remember. Press **Generate token**.
4. Copy the token and paste it into **GitHub token** in the app's **Configuration** tab. GitHub shows it only once.

| Right | Why AI Manager needs it |
|---|---|
| `repo` | Makes and saves your private repository `my-house`, and reads the skill repositories you add |
| `read:org` | GitHub's own command line tool asks for it before it signs in |
| `admin:public_key` | Puts the agents' SSH key for Git on your account |

A fine-grained token works too. Give it all repositories, with **Administration** and **Contents** set to read and
write, and the account permission **Git SSH keys**.

**When the token ends**, AI Manager warns you 14 days before, on its page and in Home Assistant. It also tells you when
GitHub refuses the token, because it was mistyped or revoked. Without a good token it keeps running, but `my-house` is
only saved on your machine and the agents can't use GitHub. Make a new token and paste it under **Resources** in AI
Manager, or in the app's **Configuration** tab.

After the first start the field in **Configuration** only says that the token is stored. So nothing that looks at the
app can read it.

## The first hour

1. **Let the first start end.** It downloads the agents and their tools. With a fast connection the page answers at once
   and everything is there after about ten minutes.
2. **Look at your house's record.** At the first start AI Manager makes `my-house` and reads your rooms and devices
   into it. Open **Admin**, then **Resources**. If you do not see it there, press **Make it now**.
3. **Say hello.** Open **Terminal** and run `claude`, `codex` or `agy`. Ask one of the five things above.
4. **Check step 4 of the installation.** Ask the agent: "Can you reach the system's shell?" If it says no, see **Root
   access**.

The app's screen has two tabs:

- **Terminal**: where you talk to the agents. Closing the page does not end a running session. It keeps 50000 lines,
  takes the mouse, and sends and receives files with `sz` and `rz`.
- **Admin**: the settings. **MCP** holds the tools of the agents. **Agent** holds the accounts. **Resources** holds
  `my-house`, the GitHub token and your skills. **System** holds **Performance**, **Backup and Restore**, **Update**
  and **About**. **Automations** and **GenieACS** have pages of their own. **Yep Anywhere**, at the foot of the
  sidebar, opens your agents' sessions in a new browser tab.

## my-house

`my-house` is one private repository on your GitHub account. AI Manager makes it at the first start. It holds:

- what is true about your house: rooms, devices, habits, decisions
- your own rules for the agents, which they read at the start of every session
- your scripts, and the jobs that run them by themselves (`jobs.yaml`)
- passwords, each one encrypted

The key that opens the passwords stays on your machine. It is never sent to GitHub. Home Assistant's backups of the
app hold it. To keep your own copy, run this in the **Terminal**, choose a passphrase, and keep the file somewhere
safe:

```sh
ai-manager house key export ~/my-house-key.txt
sz ~/my-house-key.txt
rm ~/my-house-key.txt
```

To look at your repository, open GitHub and choose **my-house** in your repositories. Nobody else can see it.

A second machine, or a new install, with a token of the same account finds it again. To open the passwords there,
bring the key file and run `ai-manager house key import` with the file.

AI Manager saves `my-house` every hour. The **Resources** page shows when GitHub last got it and what is wrong, if
anything. In the terminal that is `ai-manager house status`.

## Agents and accounts

AI Manager installs the newest Claude Code, Codex and Antigravity, and updates them.

They run with full access, without asking before each step. They run as the user `agent`, whose home is
`/data/home`. `agent` can run anything as root with `sudo`, without a password.

Each agent can have several accounts.

- **+** adds an account.
- **Rotation** moves to the next account with room when the one in use runs out. The arrows change the order.
- **Use** makes an account the one new sessions run on, and turns rotation off, so your choice stays.
- The button with a model's name sets the model that the sessions you open on that account start with. Claude Code and
  Codex accounts have it.
- **Sign in** signs an account in again, **New key** replaces a key, and **Fallback** lets a Claude long-lived token
  stand in for the claude.ai account of the same subscription.

Below the agents, **Git identity** sets the name and email on the changes the agents save, and **SSH key** shows their
key for Git.

**Remote control** lets you reach your agents from the maker's own app: claude.ai and the Claude app, the ChatGPT
app, or antigravity.google.com. It starts by itself after you sign an agent in. For Codex, you also add your machine
in the ChatGPT app with the pairing code from the **Agent** page. Those sessions go through that maker's servers, and
**anybody who can get into your account there can reach your agents**, and through them your house. Use a strong
password and a second step to sign in there.

An account signed in with an **API key** or a gateway key never has remote control. Neither has a Claude long-lived
token. To do without it, sign your agents in with such an account only.

## Tools of the agents

The tools an agent uses are called **MCP servers**. A new install starts the ones that need no key, sign-in or
subscription of another company, as many as the machine's memory allows. The most important come first: Home
Assistant, the two kinds of memory, tasks, reading web pages and web search are always on. The **MCP** page says which
were left off for the memory's sake, and one click turns them on. Tools that need a key or a sign-in, such as Brave
Search, Google Maps, Microsoft 365 or Spotify, wait until you add yours.

- A switch turns a tool on or off for all agents. **Apply** makes it happen, **Discard** forgets it.
- A tool that needs a key waits for it. Its key button says where to get the key. **Forget** takes a saved one away.
- **Microsoft 365** and **Spotify** work with your account there. Turn the tool on, press **Sign in** in its row and
  follow the steps, on a computer or a phone. The row then says who is signed in. Spotify needs an app of your own,
  which is free: the steps say how to make it. It also ends every sign-in after six months. Home Assistant tells you two
  weeks before, and **Sign in again** gives you the next six.
- The **i** of a tool says what it is for and what it installs, with its log and a restart button.
- The keys are stored encrypted in the app's data. The eye beside a saved key shows it.

**GenieACS** manages routers and access points that speak TR-069. It only matters if you manage such devices with
it. It runs by itself wherever the processor allows it: a PC or virtual machine with AVX, not a Raspberry Pi. Where it
cannot run, AI Manager says why. Its web page asks for `admin` / `admin` until you change it, and its ports are closed
until you open them. It takes a few hundred megabytes of memory. If you don't use it, open **About** and turn it off
under **Features**. It stays off until you turn it on again, and its devices and settings are kept.

Your own instructions for the agents go in `my-house`.

## Automations that ask an agent

An automation or a script can ask an agent and use the answer in its next step. The installation switched this on in
step 8, so your Home Assistant has the action **Ask AI Manager** and two blueprints. In an automation, add the action,
write your question and give a response variable a name.

```yaml
actions:
  - action: script.ask_ai_manager
    data:
      prompt: The dishwasher stopped in the middle of its programme. Look at its history and say why, in two sentences.
    response_variable: reply
  - action: notify.mobile_app_phone
    data:
      message: "{{ reply.answer }}"
```

The two blueprints are **When something goes wrong, ask why** and **Ask at a fixed time**.

- An automation only looks unless you tell that one to act. A run that only looks reads your house and searches the web.
  It changes nothing, and it opens no web address, so that a text from outside, such as the subject of a mail, cannot
  make it send something to a stranger.
- To let one act, choose **Also act** in the action or in the blueprint **Ask at a fixed time**. In the other blueprint,
  turn on the button **Fix it**. The agent then does what you wrote, without asking you first.
- To forbid acting for all of them, choose **Only look** on the page **Automations**.
- Only an administrator, or an automation, can use it.
- Two run at once and the rest wait. There is a limit of runs in an hour, and a time limit for each.
- The page lists the last runs, with what was asked and how it ended.
- Each run uses your plan or key.

Don't use it for what a plain automation can do, for what must happen at once, or where a wrong answer could hurt
somebody. It needs version 0.8.0 of the app or newer.

## The ports

Home Assistant reaches the page and the terminal with your login. **Two ports are also open on your home network after
an install, and neither asks for a password.** Anyone on your network can use them, a guest or a cheap gadget included.

- **The admin page**, on port 8765: `https://<your Home Assistant>:8765/`. Somebody there can read your saved keys and
  change what your agents do. The app makes its own certificate, so the browser asks once whether to trust it. The
  terminal is never on this port.
- **Yep Anywhere**, on port 3401: your agents' sessions in a browser or on a phone. Somebody there can use your agents,
  and through them change anything in your Home Assistant. Its link in the sidebar opens it. To do without it, open
  **About** and turn it off under **Features**: that also frees the memory it takes.

**To close a port**, open **Settings > Apps > AI Manager**, go to the **Configuration** tab, and under **Network**
clear the port's field. Save and restart the app.

The MCP servers and GenieACS each have a port of their own. Those are closed until you set one, under **Show disabled
ports**. They ask for no password either.

Never forward any of these ports from your router to the internet.

## Resources and skills

- **My house**: its state, with **Save now** and **Read the house again**.
- **GitHub token**: change it here or in the app's **Configuration**.
- **Skills from GitHub**: each repository you add becomes a skill that all agents read. Its top folder needs a
  `SKILL.md`. When you remove one that has work of its own, it moves to `/data/workspace/.previous/skills/`.

AI Manager never pulls over your changes: a skill with changes of its own stays as it is, and the page says so.

## The Home folder

The agents work in the **Home folder**, `/data/workspace/homeassistant`, where the terminal opens. It holds
`AGENTS.md`, which tells the agents how to work there, `scratchpad/` for the files of one job, and `my-house/`.

## Updates

Two things update.

- **The app**. Home Assistant downloads a ready-made image and restarts the app by itself, because the installation
  turned **Auto update** on.
- **AI Manager inside it**, with the agents and their tools. It looks for something new every two hours and updates
  everything once a day, behind the other work of your machine. On the **Update** page you choose **Tested updates**
  (the normal choice), **Newest**, for people who help to test, or **Off**. **Update now** does it at once. The page
  says why an update did not go through. When a new version does not work, AI Manager goes back to the one before.

A new version of AI Manager that needs a newer app waits until the app is updated, and the page says so.

## Backup and Restore

**Home Assistant's backups** include the app's data: accounts and sign-ins, keys, settings, `my-house` with its key,
your skills and files. Programs that AI Manager can install again are left out. The first start after a restore
installs them and takes some minutes.

**The Backup and Restore page** of AI Manager moves it to another install as one sealed file. The file holds the
sign-ins of the agents, the data and memories of the tools and the saved keys.

1. Under **Unattended backups**, choose how often. The first time it makes the backup key and shows a **recovery
   code**. Keep that code somewhere safe: it is shown only once.
2. Press **Backup** to make a file now and download it. Automatic ones stay in the app's data, the last 7.
3. On the other install, press **Restore**, choose the file and type the recovery code. You pick what to take.

A file in the app's data is lost when you remove the app. Download a copy.

## What the app can reach

The app has wide rights inside Home Assistant, and so have its agents:

- Your Home Assistant configuration at `/homeassistant`, read and write.
- Its own folder at `/config`, and the folders of every app at `/app_configs`.
- `/share`, `/media`, `/backup` and the local apps folder at `/local_apps`, read and write.
- `/ssl`, read only.
- Home Assistant's API, and the Supervisor's API with the manager role: it can install, start, stop and update apps.
- The operating system underneath, as root, since step 4 of the installation: see the next section.

The app carries tools for network and media work: `tcpdump`, `tshark`, `nmap`, `masscan`, `arp-scan`, `mtr`,
`iperf3`, `dig`, `snmpwalk`, `mosquitto_pub`, `ffmpeg`, ImageMagick, `sqlite3`, `shellcheck` and more. Some need
`sudo`.

You can add programs of your own, in the terminal or by asking an agent. They stay:

- `sudo apt-get install` for a Debian package. Home Assistant makes the app's container new at every start, so
  AI Manager installs it again shortly after. `sudo apt-get remove` ends that, `ai-manager app programs` lists what
  is kept, and Home Assistant tells you about one that did not come back.
- `npm install -g`, `uv tool install` and `go install` for a program from npm, PyPI or Go. It lasts like your other
  files.

## Root access: the system's shell

The agents are root in the app's own container, with `sudo`, and in the operating system under it. Step 4 of the
installation gives them the system, by turning **Protection mode** off. It needs no SSH and no key. They use it for
what Home Assistant cannot do for them: seeing and clearing what Docker keeps, restarting a service of the system,
adding a kernel module or a udev rule, or reading temperatures.

To check it, ask an agent whether it can reach the system's shell, or run this in the terminal:

```sh
python3 ~/.claude/skills/home-assistant-os/scripts/host_shell.py status
```

The answer has to be "open". If it is "not open", do step 4 now:

1. In Home Assistant, open **Settings > Apps > AI Manager**. The switch is on the **Info** tab, under **Controls**.
2. Turn **Protection mode** off.
3. Press **Restart** in the same place. This ends the sessions that run in the app.

What it means:

- **It is root on the machine that runs your house.** An agent can then read every file on it, stop Home Assistant or
  erase the disk. Their instructions tell the agents to ask you before they change something there. That is an
  instruction, not a lock. Keep a backup somewhere else.
- **Whoever can talk to your agents has it too.** That includes anyone on your network while the port of Yep
  Anywhere is open.
- **Only a person can turn the switch.** Home Assistant refuses an app that tries to turn its own.
- **Home Assistant warns about it.** While the switch is off, the app's page says "Protection mode disabled!". The
  app's security rating is 1, the lowest, even while the switch is on, because the app is able to ask for this.

How it works: with Protection mode off, Home Assistant gives the app access to Docker. For each command, AI Manager
starts a small container that steps into the system, runs the command and is gone again. It makes no key and no
password. An update of the app leaves the switch as you set it.

**To take it back**, turn **Protection mode** on and restart the app. Nothing stays behind on the system. The agents
still look after Home Assistant, its apps, backups and updates, and Home Assistant itself lets them set the machine's
network address, Wi-Fi, clock and network shares, read the system's log and restart the machine. For the rest they
tell you that step 4 is missing.

### With an SSH key instead

If Protection mode has to stay on, the agents can also come in over SSH, once you put their key on the system. This
gives them the same power. It needs a USB stick, and it opens port 22222 on your home network for whoever has the key.
The switch is the easier way.

The SSH server meant here is the one of Home Assistant OS itself. The **Terminal & SSH** app is something else: signing
in there doesn't reach the system.

1. In AI Manager, open **Admin**, then **Agent**, and press **Copy key** under **SSH key**. If there is no key yet,
   press **Make key** first.
2. Format a USB stick as FAT32 or exFAT and name it `CONFIG`, in capitals.
3. Make a plain text file on it, named `authorized_keys` without an ending such as `.txt`, and paste the key into it.
   The stick replaces every key the system has. If you put one there before, add it on a line of its own.
4. Put the stick into the machine that runs Home Assistant and restart the machine: open **Settings > System**, press
   the power button at the top, then **More options** and **Reboot system**. With the **Terminal & SSH** app you can
   run `ha os import` there instead.
5. Take the stick out and check as above. The answer is now "open, through SSH". There is nothing to set in AI Manager:
   it takes whichever way is open.

Some machines try to start from the stick and don't come back. Then take it out, start the machine, put the stick in
again and use `ha os import`.

To take it back, do the same with a stick named `CONFIG` that has no `authorized_keys` on it. The system then forgets
every key and closes the port.

The agents' key is part of the app's data, so Home Assistant's backups of the app hold it too. Home Assistant's own
description of this way is on
[its pages for developers](https://contributors.home-assistant.io/os/operating-system/debugging/).

## Stopping and removing

**To stop it**, open **Settings > Apps > AI Manager** and press **Stop**. No agent runs, and automations that ask one
get no answer.

**To remove it**:

1. Switch **Automations** off in AI Manager. This takes away the action and blueprints it added.
2. If you want to keep your passwords readable, export the key, as under **my-house**. **The key is deleted with the
   app.**
3. Press **Uninstall**. Home Assistant deletes the app's data: accounts, keys, settings and files.

What stays, for you to remove if you want:

- the `my-house` repository on GitHub
- the SSH key named **AI Manager** under **Settings > SSH and GPG keys** on GitHub, and the token under
  **Settings > Developer settings**
- what the agents changed in Home Assistant, such as automations and dashboards
- the folder `www/ai-manager` in Home Assistant's configuration, with one small file for the app's screen
- the agents' key on the operating system, if you put it there. **Root access** says how to take it back
- Home Assistant backups that include the app
- the sign-ins and connected apps in your accounts at the makers

## Problems

- **The machine runs short of memory**: turn heavy tools off on the **MCP** page, such as the browsers and reading
  text in pictures.
- **The install stops with "An unknown error occurred"**: the download was cut off. Press **Install** again.
- **The app does not start**: the GitHub token is missing. Paste it into **Configuration**.
- **A tool stays on Starting**: its install has not finished, or failed. Its **i** shows the message and the log.
- **A tool waits for a key**: its key button says which one and where to get it.
- **My house needs a look**: the **Resources** page says what is wrong.
- **An agent can't find a tool**: start a new session. Agents read their tools when they start.
- **A skill shows "Not pulled"**: it has changes of its own. Save and push them from the terminal.
- **The admin port does not answer**: check that the port is set under **Network** and that you restarted the app.
- **An agent says the system's shell is closed**: step 4 of the installation is missing, or the app was not restarted
  after it. See **Root access**.

The app's **Log** tab shows what it does. To report a problem, open an issue at
`https://github.com/Vecchete/ha-ai-manager/issues`.
