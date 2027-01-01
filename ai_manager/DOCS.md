# AI Manager

AI Manager puts an AI agent to work on your Home Assistant. You ask in your own words, and the agent looks at your
house and does the job: it reads devices and logs, writes automations and dashboards, finds out why something broke.

An agent here is a program from one of three makers: **Claude Code** (Anthropic), **Codex** (the maker of ChatGPT)
or **Antigravity** (Google). You use it with your own account. AI Manager installs the three, keeps them up to date,
gives them the tools for your house and puts them in the Home Assistant sidebar.

**AI Manager is private.** The app starts only with an AI Manager key, which Lucas Vecchete gives to people he knows.
Please don't ask for one, and don't install the app without one.

Five things to ask it:

1. "Which devices in my house are not answering, and why?"
2. "Make an automation that turns on the hall light when the door opens at night. Show it to me before you save it."
3. "My electricity use went up this month. What is using it?"
4. "Back up Home Assistant, then tell me what could break if I update it now."
5. "Make me a simple dashboard for the tablet in the kitchen."

You can ask in your own language. The house instructions are written in English and in Brazilian Portuguese.

## What you need

- An **AI Manager key**, sent to you personally.
  [About the key](https://github.com/Vecchete/ha-ai-manager/blob/main/ai_manager/DOCS.md#the-ai-manager-key).
- **Home Assistant OS** with Home Assistant 2026.12 or newer, on a 64-bit machine: a Raspberry Pi 4 or 5, a mini PC
  or a virtual machine.
- On a PC or a virtual machine, a processor with **AVX**. A virtual machine needs the processor type of its host.
- **Memory**: 4 GB works, without the heaviest tools: the browsers, reading text in pictures and Serena, which is for
  code. 8 GB is recommended and gets everything. At rest, a machine with 4 GB then uses about 2.2 GB, Home Assistant
  included, and one with 8 GB about 3.5 GB. An agent at work takes about 500 MB more.
- **Free disk**: 20 GB. A new install takes about 9 GB on a machine with 4 GB of memory, and 13 GB with every tool.
- **Internet**, all the time.
- A free **GitHub account**, one for each home.
- An account for the AI: a **Claude** plan (Pro or higher), a **ChatGPT** plan (Plus or higher), or a **Google**
  account, which works without a paid plan. An API key of one of them works too.

## What it costs

AI Manager costs nothing. The maker of the agent charges what it charges: your monthly plan, or each use of an API
key. A Google account without a paid plan costs nothing and has a limit for each week. Long jobs and automations that
ask an agent count against the same plan. Some tools you can turn on, such as Google Maps, have their own prices.

## What it may do in your house

**Everything an administrator can, and everything on the machine itself, without asking you first.** The agents run with
full access. They can read and change your Home Assistant configuration, call any device, install, stop and update apps,
open your backups and use your GitHub token on your GitHub account. They also delete files and whole folders without
asking, your configuration included, and nothing holds them back. The installation gives them the operating system under
Home Assistant too, as root: they can read every file on the machine, restart it or erase it.

Their instructions tell them to take care, and to ask before they do something risky. An instruction is not a lock. So
keep a Home Assistant backup somewhere else, before you install.

To take something back after the installation:

- **The open network ports**: close the ones you don't use. See **The ports**.
- **Automations that act**: choose **Only look** on the page **Automations**.
- **Deleting without asking**: tell each agent to ask you before it deletes something. Codex can't ask, so it stops
  deleting.
- **Remote control**: sign the agents in with an API key. See **Agents and accounts**.
- **Your other code on GitHub**: use a separate free account for AI Manager.

The operating system is not on this list, because AI Manager does not run without it.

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

Never installed an app before? [Step by step, with pictures](https://github.com/Vecchete/ha-ai-manager/blob/main/docs/step-by-step.md)
shows every click. An AI chat such as ChatGPT, Claude or Gemini can take you through it: that page has the text to
paste.

Do all eight steps, in this order. None is optional: the agents count on every one of them, and only a person can do
them.

1. Press the button above. Or open **Settings > Apps**, press **Install app**, choose **Repositories** in the menu at
   the top right, press **Add** and paste `https://github.com/Vecchete/ha-ai-manager`.
2. Install **AI Manager** from the app store. The next four steps are on its page.
3. Paste your **AI Manager key** and a **GitHub token** into the **Configuration** tab and press **Save**. AI Manager
   starts only with both. The next two sections say more about each.
4. On the **Info** tab, under **Controls**, turn **Protection mode** off. AI Manager does not start while it is on.
   This gives the agents the operating system under Home Assistant. Home Assistant now says "Protection mode
   disabled!" on this page, and that is how it has to be. **Root access** says what it means.
5. In the same place, turn **Auto update** and **Show in sidebar** on.
6. Press **Start**, then **Open Web UI**. It opens with **Setting up AI Manager**. The first start takes about ten
   minutes, and the page goes on by itself when it is over.
7. The page now asks you to **add your AI account**: press **Claude**, **ChatGPT** or **Google Gemini** and follow the
   link, or paste an API key. One is enough to begin with, and it opens **Chat**. More can follow later, in **Admin**
   under **Agent**. Press **Open Admin** at the end.
8. Open **Automations** and press **Switch on**. Then, under **Limits**, choose **Look and act** at **Automations may**
   and press **Save**. Now your automations can ask an agent. **Automations that ask an agent** says how.

The app needs two things for GitHub. Each has one job, and you need both.

| | What it is for | Who makes it |
|---|---|---|
| **AI Manager key** | AI Manager's own program and its updates, nothing else | Lucas Vecchete, for you |
| **GitHub token** | Your own GitHub account: your private repository `my-house`, and what your agents do on GitHub | You, in four steps |

## The AI Manager key

The app downloads AI Manager and its updates with this key. It is one line that starts with `aim_`, and it does not
expire. It gives no access to your GitHub account or to your Home Assistant. It was made for you, so keep it to
yourself.

**Who gets one**: people Lucas Vecchete knows. He makes a key for each of them and sends it personally. **Keys can't be
requested**, in a GitHub issue or anywhere else. Without one, don't install the app: it can't start.

**When your key stops working**, tell him, and he sends you a new one.

**Never put a key into a GitHub issue**, which everybody can read.

Without a key that works:

- **A new install does not start.** Its log and a notification say why.
- **An install that already runs keeps working** and your AI tools still update, but AI Manager itself stays at its
  version: no fixes, nothing new. The **Update** page says so, and Home Assistant tells you with a notification.

**To put in or change the key**, open **Settings > Apps > AI Manager** and the **Configuration** tab. Clear **AI
Manager key**, paste your key, the whole line, and press **Save**. A new install then needs **Start** on the **Info**
tab. One that runs needs a restart, which ends what your agents are doing: Home Assistant asks at once, or press
**Restart** on the **Info** tab when no agent is working.

## The GitHub token

AI Manager does not start without it. With the token it makes one **private repository, `my-house`**, on your own
free GitHub account. It is the main place for your house. See **my-house** below.

The token also sets up Git for your agents, so you have nothing to fill in there: they save their changes under the
name and email of your account, and their SSH key for Git is added to it.

Make the token in four steps:

1. Sign in to GitHub, or make a free account.
2. Open
   [this link](https://github.com/settings/tokens/new?description=AI%20Manager&scopes=repo,read:org,admin:public_key&default_expires_at=none).
   Everything is filled in: the name, the three rights and **No expiration**. If **Expiration** shows a date, choose
   **No expiration** yourself. GitHub warns about it. It is fine here, since AI Manager needs the token every day.
3. Press **Generate token** at the end of the page.
4. Copy the token and paste it into **GitHub token** in the app's **Configuration** tab. GitHub shows it only once.

The same link is on the app's **Info** tab: **Make your GitHub token**.

| Right | Why AI Manager needs it |
|---|---|
| `repo` | Makes and saves your private repository `my-house`, and reads the skill repositories you add |
| `read:org` | GitHub's own command line tool asks for it before it signs in |
| `admin:public_key` | Puts the agents' SSH key for Git on your account |

A fine-grained token works too, when you make it for your own account and not for an organization. Give it all
repositories, with **Administration** and **Contents** set to read and write, and the account permission **Git SSH
keys**, read and write too.

**A new install checks the token first.** When GitHub refuses it or a right is missing, AI Manager does not start.
Its log and a notification say what to do, for everything that is missing at once. An install that already runs is
never stopped for it.

**When the token ends**, AI Manager warns you 14 days before, on its page and in Home Assistant. It also tells you when
GitHub refuses the token, because it was mistyped or revoked. Without a good token it keeps running, but `my-house` is
only saved on your machine and the agents can't use GitHub. Make a new token and paste it under **Resources** in AI
Manager, or in the app's **Configuration** tab.

After the first start the field in **Configuration** only says that the token is stored. So nothing that looks at the
app can read it.

## The first hour

1. **Let the first start end.** It downloads the agents and their tools. The page answers at once and shows what is
   going on. With a fast connection everything is there after about ten minutes.
2. **Look at your house's record.** At the first start AI Manager makes `my-house` and reads your rooms and devices
   into it. Open **Admin**, then **Resources**. If you do not see it there, the page says why. AI Manager tries again
   every hour, and **Make it now** does it at once.
3. **Say hello.** Open **Chat**, start a new session with an agent and ask one of the five things above. The
   **Terminal** is the second way: there you run `claude`, `codex` or `agy`.

The app's screen has three tabs:

- **Chat**: where you talk to the agents. It is Yep Anywhere: start a new session with an agent, or go on with an
  earlier one.
- **Admin**: the settings. **MCP** holds the tools of the agents. **Agent** holds the accounts. **Resources** holds
  `my-house`, the GitHub token and your skills. **System** holds **Performance**, **Backup and Restore**, **Update**
  and **About**. **Automations** and **GenieACS** have pages of their own. **Chat**, at the foot of the sidebar, opens
  the chat alone, in a new browser tab.
- **Terminal**: a command line, where the agents run too. Closing the page does not end a running session. It keeps
  50000 lines, takes the mouse, and sends and receives files with `sz` and `rz`. While Claude Code, Codex or
  Antigravity runs there, the bar at the bottom shows the title it gives itself, before the clock. A phone has room for
  a bell alone, when Codex or Antigravity asks you something. While you are in another tab, a dot on **Terminal** says
  that an agent there waits for you: it is done, it asks something or it stopped with an error.

## my-house

`my-house` is one private repository on your GitHub account. You don't make it yourself. At the first start AI Manager
looks for it with your GitHub token:

- There is none: it makes one, private, and fills it.
- You have one, from an earlier install or another machine: it uses that one.
- Something else of yours has that name: it makes its own as `my-house-ai-manager` and leaves yours alone.
- GitHub does not answer: it tries again every hour, until `my-house` is there.

It holds:

- what is true about your house: rooms, devices, habits, decisions
- your house in numbers: the size of each room, windows and doors, the fuse box, where the water closes, appliances and
  their manuals
- your own rules for the agents, which they read at the start of every session
- your scripts, and the jobs that run them by themselves (`jobs.yaml`)
- passwords, each one encrypted

Do you have a floor plan? Give the picture or the PDF to an agent and say "Here is the floor plan of my house." It writes
down the sizes and draws each floor to scale, so that you can correct it. From then on the agents calculate with them,
for example when you ask which dehumidifier fits a room.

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

**Use a separate GitHub account for each home.** With the same account, AI Manager in a second home takes the first
home's record for its own, and both homes write into it. GitHub allows each person one free account and
[one more for a machine](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service#3-account-requirements),
which fits a second home.

AI Manager saves `my-house` every hour. The **Resources** page shows when GitHub last got it and what is wrong, if
anything. In the terminal that is `ai-manager house status`.

## Agents and accounts

AI Manager installs the newest Claude Code, Codex and Antigravity, and updates them.

They run with full access, without asking before each step. They run as the user `agent`, whose home is
`/data/home`. `agent` can run anything as root with `sudo`, without a password.

Each agent can have several accounts.

- **+** adds an account. It goes to the end of the list and waits for its turn.
- **Rotation** moves to the next account with room when the one in use runs out. The arrows change the order.
- **Use** makes an account the one new sessions run on, and turns rotation off, so your choice stays.
- The button with a model's name sets the model that the sessions you open on that account start with. Claude Code and
  Codex accounts have it.
- **Sign in** signs an account in again, **New key** replaces a key, and **Fallback** lets a Claude long-lived token
  stand in for the claude.ai account of the same subscription.

Below the agents, **Git identity** sets the name and email on the changes the agents save, and **SSH key** shows their
key for Git. AI Manager fills both in at its first start, from your GitHub token. If you want another name or
email, change them there.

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

- Each row says in one sentence what the tool does. The **i** beside its name says what to know before you use it,
  such as what it needs, what it costs and where your data goes. It also says where the tool runs and how much of an
  agent's memory of a conversation it takes.
- A switch turns a tool on or off for all agents. **Apply** makes it happen, **Discard** forgets it.
- A tool that is not installed has **Install** in place of its switch. The bin **uninstalls** a tool. The page asks
  first, and the tool's data, settings and keys stay.
- A tool that needs a key says **Needs credentials**. Press **Add them**: it says where to get the key. **Change them**
  replaces a saved one.
- **Microsoft 365** and **Spotify** work with your account there. Turn the tool on, press **Sign in** in its row and
  follow the steps, on a computer or a phone. The row then says who is signed in. Spotify needs an app of your own,
  which is free: the steps say how to make it. It also ends every sign-in after six months. Home Assistant tells you two
  weeks before, and **Sign in again** gives you the next six.
- The round arrow beside the page's title restarts the tools that are on.
- The keys are stored encrypted in the app's data. The eye beside a saved key shows it.

**GenieACS** manages routers and access points that speak TR-069. It only matters if you manage such devices with
it. It runs by itself wherever the processor allows it: a PC or virtual machine with AVX, not a Raspberry Pi. Where it
cannot run, AI Manager says why. Its web page asks for `admin` / `admin` until you change it, and its ports are open
on your home network: see **The ports**. It takes a few hundred megabytes of memory. If you don't use it, open
**About** and turn it off under **Features**. It stays off until you turn it on again, and its devices and settings
are kept.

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
      message: "{{ reply.answer or reply.error }}"
```

The two blueprints are **When something goes wrong, ask why** and **Ask at a fixed time**.

- **Flex** chooses the agent for you. A Flex profile says which agents answer, in which order, with which model and at
  which effort. A question goes to the first of them that has room in its limits. When that one can't finish, the next
  one gets the same question.
- Make as many profiles as you like under **Flex** on the page **Automations**: one for a small look every evening with a
  light model, one that asks Codex first. The button **+** makes one. From two on, the list **Profile** there chooses the
  one you see and change.
- Press the model of an agent in a profile to choose its model and its effort. The effort is how long the model thinks
  before it answers: **Low** for a quick look, **High** for finding a cause. More effort takes longer and uses more of
  your limits. Without a choice the agent works as in your own sessions: Claude Code and Codex at **Extra high**.
- In the action, choose one at **Flex profile**. Without one, the default profile answers.
- The models and efforts in a profile are for automations. Your own sessions keep theirs. When a model has no room, the
  agent answers with its default, at the same effort.
- Or leave it to an agent: "Every evening, look over the house and tell me what needs me, with a cheap model." It makes
  the automation and its profile.
- An automation only looks unless you tell that one to act. A run that only looks reads your house and searches the web.
  It changes nothing, and it opens no web address, so that a text from outside, such as the subject of a mail, cannot
  make it send something to a stranger.
- To let one act, choose **Also act** in the action or in the blueprint **Ask at a fixed time**. In the other blueprint,
  turn on the button **Fix it**. The agent then does what you wrote, without asking you first.
- To forbid acting for all of them, choose **Only look** on the page **Automations**.
- Only an administrator, or an automation, can use it.
- Two run at once and the rest wait. There is a limit of runs in an hour, and a time limit for each.
- The page lists the runs of the last 30 days in a table, 10 to a page: what was asked, when and by which automation, how
  it ended, how long it took, the tokens it used, and how much of your account's limits was used before and after. Beside
  the search you choose another period, all runs, or **Custom dates** for the days from one date to another. You can
  search the table, sort it by a column, and export what it shows as a file for Excel. The newest 1,000 runs are kept. The
  second number of the limits comes up to five minutes after the run.
- Press a question in that table to read what the agent answered. The **i** of a run names the agents that had no room
  or could not finish. A request that comes to nothing again and again within an hour is one row that says how often.
- Each run uses your plan or key.

Don't use it for what a plain automation can do, for what must happen at once, or where a wrong answer could hurt
somebody. It needs version 0.8.0 of the app or newer.

## Your router

The agents can operate your router. Ask in your own words, for example:

- "Give all my smart devices a fixed address."
- "Which ports are open to the internet, and who opened them?"
- "Make the router send every device to AdGuard for its names."
- "Turn the guest Wi-Fi off."

They do that on **FRITZ!Box**, **Ubiquiti** UniFi and EdgeRouter, **TP-Link** and **Mercusys** routers, **TP-Link
Omada** and **Deco**, **ASUS**, and **Linksys** with its Velop meshes. What can be changed depends on the model. Ask
"what can you do on my router?". On another brand they can do less. Ask anyway.

The first time, the agent finds out which router you have and says what to prepare. You type the router's password in
the tab **Terminal**, never in the chat. It goes into `my-house`, encrypted.

Before a change, the agent shows what will change and what you will notice. Afterwards it reads the router again and
tells you if anything else changed with it. It can take most of its changes back. Many routers let only one person in
at a time, so close the router's own page and app first.

## The ports

Home Assistant reaches the chat, the admin page and the terminal with your login. **An install also opens 20 ports on
your home network, and they ask for no password.** Anyone on your network can use them, a guest or a cheap gadget
included. Through some of them they can do everything your agents can: change your Home Assistant, read your saved keys
and reach the machine itself. So let only people and devices you trust into your network.

| Port | What it is | What somebody there could do |
|---|---|---|
| 8765 | The admin page, `https://<your Home Assistant>:8765/` | Read your saved keys and change what your agents do |
| 3401 | Chat (Yep Anywhere): your agents' sessions in a browser or on a phone, without Home Assistant | Use your agents, for everything they can do |
| 8380 | The tool for Home Assistant | Change anything in your Home Assistant |
| 8170, 8370 | Memory Bank and Basic Memory, the agents' notes | Read and change the notes |
| 8898, 8899 | Microsoft 365 and Spotify | Once you are signed in: read your mail, send mail as you, use your music account |
| 8110, 8120, 8180, 8220 | Crawl4AI, Fetch, DuckDuckGo and the Playwright browser | Open web pages through your machine, and with the browser run programs in the app |
| 8090, 8190, 8270, 8390 | Brave Search, Kindly Web Search, Crawlbase and Google Maps | Use up your keys. Kindly Web Search opens web pages through your machine too |
| 8160, 8320 | Sequential Thinking and ECharts | Nothing with your data |
| 3000, 7547, 7567 | GenieACS: its web page, the address your routers report to, and its files | Manage your routers. The web page's sign-in is `admin` / `admin` until you change it |

The app makes its own certificate for 8765, 3401 and 3000, so the browser asks once whether to trust it. The terminal is
never on a port.

A tool that waits for a key, or that you turned off, does not answer on its port.

**What the ports are for**: agents on another computer in your house use the same tools through them. In Claude Code,
for example, with `claude mcp add --transport http homeassistant http://<your Home Assistant>:8380/mcp`.

**To close a port**, open **Settings > Apps > AI Manager**, go to the **Configuration** tab, and under **Network**
clear the port's field. Save and restart the app.

**Yep Anywhere can't be turned off**: the **Chat** tab is Yep Anywhere. Port 3401 is a second way to it. Notifications
on a phone and a microphone at home need that port, because browsers allow both only over https. Notifications are set
up at that address. If you close the port, **Chat** still works.

The other ten tools have a port too, which is closed until you set one under **Show disabled ports**. They ask for no
password either. An install from before version 0.9.0 keeps the ports it had, and you open more of them there.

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
- **AI Manager inside it**, with the agents and their tools. It gets its own new versions with your AI Manager key:
  without a key that works, your AI tools still update, but AI Manager itself stays at its version. It looks for
  something new every two hours and updates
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
- The system's own bus, and Docker since step 4 of the installation. Through them the agents are root in the operating
  system underneath: see the next section.

The app carries tools for network and media work: `tcpdump`, `tshark`, `nmap`, `masscan`, `arp-scan`, `mtr`,
`iperf3`, `dig`, `snmpwalk`, `mosquitto_pub`, `ffmpeg`, ImageMagick, `sqlite3`, `shellcheck` and more. Some need
`sudo`.

You can add programs of your own, in the terminal or by asking an agent. They stay:

- `sudo apt-get install`, from Debian, from a repository you add or from a `.deb` file. Home Assistant makes the
  app's container new at every start, so AI Manager keeps the files and puts them back shortly after, without the
  internet. `sudo apt-get remove` ends that, `ai-manager app programs` lists what is kept, and Home Assistant tells
  you about one that did not come back.
- `pip install`, `uv tool install`, `npm install -g`, `go install` and `cargo install`, all without `sudo`. What they
  install lasts like your other files.
- A single program goes into `~/.local/bin`. What lies in `/usr/local` or `/opt` is gone at the next start.

## Root access: the system's shell

The agents are root in the app's own container, with `sudo`, and in Home Assistant OS, the system under it. Step 4 of
the installation gives them the system, by turning **Protection mode** off. That helps with what Home Assistant cannot
do by itself. Ask an agent, for example:

- "My Zigbee stick drops out every few days. Can you stop that?"
- "Is the drive of this machine still healthy?"
- "Which devices are on my network right now?"
- "What makes Home Assistant slow in the evening?"
- "The machine hangs until I pull the plug. Can it restart by itself?"

Before a change to the system, the agent says what it will change, how long the change lasts and how it goes back.
It makes the change after your yes. Its instructions say so. It is no lock.

AI Manager itself puts one small program on the system, **App startup repair**. You can turn it off under **Admin**,
**About**, **Features**.

AI Manager **does not start while Protection mode is on**: it stops, and says so in its log and in a notification.

What it means:

- **It is root on the machine that runs your house.** An agent can then read every file on it, stop Home Assistant or
  erase the disk. Keep a backup somewhere else.
- **Whoever can talk to your agents has it too.** That includes anyone on your network, through the open ports. See
  **The ports**.
- **Only a person can turn the switch.** Home Assistant refuses an app that tries to turn its own.
- **Home Assistant warns about it.** While the switch is off, the app's page says "Protection mode disabled!". The
  app's security rating is 1, the lowest, even while the switch is on, because the app is able to ask for this.

How it works: AI Manager has two ways to the system. The first is the system's own bus: a command runs as a service
of the system, and a long job can go on by itself. The second is Docker, which needs Protection mode off. AI Manager
takes it when the bus does not answer. An update of the app leaves the switch as you set it.

To type there yourself, run `ai-manager app shell` in the tab **Terminal**. `exit` leaves. What you type there can
erase the machine. To check the way, run `ai-manager app shell 'cat /etc/os-release'`: the answer names Home Assistant
OS.

There is no way to keep AI Manager and close the system to it.

## App startup repair

Home Assistant OS 17.0 to 19.0 has a rare fault: after a start of the machine no app starts any more, AI Manager
neither, and a restart does not help. Home Assistant itself still opens, but only while the machine has internet. The
fault is known: `https://github.com/home-assistant/operating-system/issues/5338`.

AI Manager repairs it by itself. On a machine with the fault you find the switch under **Admin**, then **About**, then
**Features**. It is on until you turn it off.

- **What it does**: it puts one small program on the machine. It runs for a moment at every start, before the apps.
  When the machine has lost the network that the apps use among themselves, it removes what is left of it, and Home
  Assistant makes a new one. That takes about a second. If the machine can't make a new one at that start, it restarts
  once.
- **What it leaves alone**: your router, your Wi-Fi and your internet connection.
- **When it goes**: when you turn it off, when you remove AI Manager, and when an update of Home Assistant OS is free
  of the fault.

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
- Home Assistant backups that include the app
- the sign-ins and connected apps in your accounts at the makers

## Problems

- **The machine runs short of memory**: AI Manager starts tools again by itself when they hold far more memory than
  they need. An agent that is using one loses it for up to half a minute. If memory stays short, turn heavy tools off
  on the **MCP** page, such as the browsers and reading text in pictures.
- **The install stops with "An unknown error occurred"**: the download was cut off. Press **Install** again.
- **No app starts any more, AI Manager neither**, after a start of the machine, and a restart does not help: a rare
  fault of Home Assistant OS. AI Manager can't help then, so do it by hand, with a screen and a keyboard on the machine:
  1. When the screen shows `ha >`, type `login`. When it stays at `Waiting for the Home Assistant CLI to be ready`,
     press Ctrl+C. Both lead to a line that begins with `#`.
  2. Type `docker network rm hassio`. It answers `hassio`.
  3. Type `reboot`.

  With AI Manager installed you should not meet it: see **App startup repair**.
- **The app does not start**: the GitHub token is missing. Home Assistant itself refuses to start it and asks for
  that option. Paste the token into **Configuration**.
- **The app stops right after its start**, or after an update: Protection mode is on, or it is a new install whose
  GitHub token is refused or lacks a right, that has no working AI Manager key, or that cannot reach GitHub. The app's
  log says which. For Protection mode, turn it off on the **Info** tab, under **Controls**, and press **Start**. For
  the token, see **The GitHub token**. For the key, see **The AI Manager key**.
- **Home Assistant says that AI Manager can't update itself**: the AI Manager key is missing or does not work.
  Everything keeps working and your AI tools still update, but AI Manager itself gets no fixes and nothing new. See
  **The AI Manager key**.
- **The page Update says that AI Manager can't update itself**: it says why and what to do. When the disk is full, free
  some space, old backups for example, and press **Update now**.
- **The app does not start and Home Assistant names a port**: another app uses that port. Open **Settings > System >
  Repairs** and choose **Clear port configuration**, which starts AI Manager without it. Or give the port another
  number under **Network**, and press **Start**.
- **Start ends with "An unknown error occurred"**: press it once more. It is mostly a port in use too, and then Home
  Assistant names it.
- **A tool says Not running**: wait a moment, or press the round arrow beside the title of the **MCP** page. When a
  change on that page failed, **What happened** shows why. You can also ask an agent to find the reason.
- **A tool says Needs credentials**: press **Add them** in its row. It says which key and where to get it.
- **My house needs a look**: the **Resources** page says what is wrong.
- **Your my-house is public on GitHub**: AI Manager does not use it until it is private. The notification says how to
  change that.
- **my-house is not saved on GitHub**: the token lacks a right. The notification says which one and where to give it.
- **An agent can't find a tool**: start a new session. Agents read their tools when they start.
- **A skill shows "Not pulled"**: it has changes of its own. Save and push them from the terminal.
- **The admin port does not answer**: check that the port is set under **Network** and that you restarted the app.

The app's **Log** tab shows what it does. To report a problem, open an issue at
`https://github.com/Vecchete/ha-ai-manager/issues`.
