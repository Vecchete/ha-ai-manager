<p align="center"><img src="ai_manager/logo.png" alt="AI Manager" width="420"></p>

# AI Manager for Home Assistant

AI Manager puts an AI agent to work on your Home Assistant. You ask in your own words, and the agent looks at your
house and does the job. It runs **Claude Code**, **Codex** and **Antigravity** as a Home Assistant app, with your own
account, behind a chat, a settings page and a terminal in the sidebar.

**AI Manager is private.** The app starts only with an AI Manager key, which Lucas Vecchete gives to people he knows.
Please don't ask for one, and don't install the app without one.

Five things to ask it:

1. "Which devices in my house are not answering, and why?"
2. "Make an automation that turns on the hall light when the door opens at night. Show it to me before you save it."
3. "My electricity use went up this month. What is using it?"
4. "Back up Home Assistant, then tell me what could break if I update it now."
5. "Make me a simple dashboard for the tablet in the kitchen."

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
- **Internet** and a free **GitHub account**.
- **Your own computer**, with Windows, macOS or Linux, for the last step of the installation.
- **An account for the AI**: a **Claude** plan (Pro or higher), a **ChatGPT** plan (Plus or higher), or a **Google**
  account, which works without a paid plan. An API key of one of them works too.

## What it costs, what it may do, what leaves your house

AI Manager costs nothing. The maker of the agent charges what it charges.

The agents can do **everything an administrator can, and everything on the machine itself, without asking first**. The
installation gives them the operating system under Home Assistant, as root, by turning **Protection mode** off. Keep a
Home Assistant backup somewhere else. [The documentation](ai_manager/DOCS.md#what-it-may-do-in-your-house) says what
you can take back afterwards. The operating system is not part of that: AI Manager does not run without it.

**Remote control** starts by itself after you sign an agent in: you can reach your agents from the maker's own app,
the sessions go through that maker's servers, and anybody who can get into your account there reaches them. An account
signed in with an API key never has it. **GenieACS**, which only matters if you manage routers or access points with
it, also runs by itself where the processor allows it, until you turn it off on the page **About** under **Features**.

**20 ports are open on your home network, without a password.** Anyone on your network can use the admin page (port
8765), read your saved keys and change what your agents do. They can use your agents in Chat (Yep Anywhere, port 3401)
and 15 of the agents' tools, and through them change anything in your Home Assistant and on the machine.
[The documentation](ai_manager/DOCS.md#the-ports) lists every port. To close one, clear it under **Network** in the
app's **Configuration** tab, save and restart the app.

What you type and what the agent reads while it works goes to the maker of the agent. Your private repository goes to
GitHub. [The documentation](ai_manager/DOCS.md#what-leaves-your-house) lists all of it.

## Install

[![Add the repository to my Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FVecchete%2Fha-ai-manager)

**Never installed an app before?** [Step by step, with pictures](docs/step-by-step.md) shows every click. An AI chat such
as ChatGPT, Claude or Gemini can take you through it: that page has the text to paste.

Do all nine steps, in this order. None is optional.

1. Press the button. Or open **Settings > Apps**, press **Install app**, choose **Repositories** in the menu at the top
   right, press **Add** and paste `https://github.com/Vecchete/ha-ai-manager`.
2. Install **AI Manager**. The next four steps are on its page.
3. Paste your **AI Manager key** and a **GitHub token** into the **Configuration** tab and press **Save**. AI Manager
   starts only with both. They are two different things: the key opens AI Manager's own program, the token your own
   GitHub account.
   [About the key](https://github.com/Vecchete/ha-ai-manager/blob/main/ai_manager/DOCS.md#the-ai-manager-key).
   With the token, AI Manager makes one **private repository, `my-house`**, on your own GitHub account: the main place
   for what it knows about your house, your own rules for the agents, your scripts, and passwords encrypted with a key
   that only your machine has.
   [This link](https://github.com/settings/tokens/new?description=AI%20Manager&scopes=repo,read:org,admin:public_key&default_expires_at=none)
   opens GitHub with everything filled in, so you only press **Generate token** and copy the token: `repo` for that
   repository, `read:org` for GitHub's sign-in tool, `admin:public_key` for the agents' SSH key, and **No
   expiration**. A new install does not start when a right it needs is missing, and says which. The token also sets up
   Git for your agents, so there is nothing else to fill in.
4. On the **Info** tab, turn **Protection mode** off. AI Manager does not start while it is on. This gives the agents
   the operating system under Home Assistant. It needs no SSH. [What it means](ai_manager/DOCS.md#root-access-the-systems-shell).
5. In the same place, turn **Auto update** and **Show in sidebar** on.
6. Press **Start**, then **Open Web UI**. It opens with **Setting up AI Manager**. The first start takes about ten
   minutes, and the page goes on by itself when it is over.
7. The page now asks you to **add your AI account**: press **Claude**, **ChatGPT** or **Google Gemini**. One is
   enough, and it opens **Chat**. More can follow later, in **Admin** under **Agent**. Press **Open Admin** at the end.
8. Open **Automations**, press **Switch on**, choose **Look and act** and press **Save**. Your automations can then ask
   an agent.
9. Let your computer in with SSH: a command line on the machine itself, for when Home Assistant's page does not
   open. Paste your computer's public key into **SSH key of your computer** on the **Configuration** tab, press
   **Save** and restart the app. [How to make the key](docs/step-by-step.md#step-9-let-your-computer-in-with-ssh).

Now open **Chat**, start a new session with an agent, and ask. The **Terminal** tab is the second way: run `claude`,
`codex` or `agy` there. [DOCS.md](ai_manager/DOCS.md) has the four steps for the token, the first hour, the ports,
backups, how to remove it and what to do when something is wrong.

## Two projects

| Project | What it is | How it updates |
|---|---|---|
| **AI Manager** (this repository) | The app: the image, the services, the terminal and the screen in Home Assistant | Home Assistant's app updates |
| **AI Manager Service** | What runs in it: agents, accounts, tools, instructions and the settings page | By itself, from its private repository |

The image holds no copy of the service, only the name of the commit it was tested with. The first start downloads the
service with the AI Manager key into `/data/app/ai-manager`, which then follows its repository. A version that needs
more than the image offers (`container-contract`) waits for an app update.

## Development

```sh
python3 -m pytest                        # needs PyYAML and git, and fetches nothing
docker build -t ai-manager ai_manager    # needs no key: the image holds no copy of the service
```

To try an image as a new install, you need a key, and OpenSSH 10 or newer on your machine. Name the service's commit
in the image, then start it:

```sh
read -rs SERVICE_KEY && export SERVICE_KEY    # paste the AI Manager key
engine=$(GIT_SSH_COMMAND=$(tests/service_ssh.py /tmp/aim-key) \
    git ls-remote ssh://git@ssh.github.com:443/Vecchete/ai-manager-service.git refs/heads/main | cut -f1)
echo "$engine" > ai_manager/service.commit
docker build -t ai-manager ai_manager
tests/smoke_image.sh ai-manager "$engine" amd64
```

`AIM_SERVICE_DIR=/path/to/ai-manager-service python3 -m pytest` also checks the app against a local checkout of the
service: its ports and its container contract.

A release is a push to the branch `release`. The workflow tests, builds both images, starts each, publishes them to
`ghcr.io/vecchete/ai-manager` and only then moves `main` to the release. It reads the service with the repository
secret `SERVICE_KEY`, which holds an AI Manager key.

`art/` holds the logo and the icon as SVG. `icon.png` and `logo.png` in `ai_manager/` are rendered from them with
`rsvg-convert` and the SN Pro font.

## License

MIT, for what is in this repository. **AI Manager Service**, the program it downloads, is private and not part of
that: nobody may copy it or pass it on.
