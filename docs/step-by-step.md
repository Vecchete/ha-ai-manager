# Set up AI Manager, step by step

AI Manager is an app for Home Assistant. It puts an AI agent to work on your house: you ask in your own words, and the
agent does the job. The setup takes about 25 minutes, most of it waiting. Nothing is lost if you stop in between and go
on later.

The pictures show Home Assistant in English. In another language the places are the same.

## Let an AI help you

Copy this and paste it into ChatGPT, Claude, Gemini or another AI chat:

```
Help me set up AI Manager in my Home Assistant, one step at a time. Read this page first and follow it:
https://raw.githubusercontent.com/Vecchete/ha-ai-manager/main/docs/for-ai-assistants.md
```

If your chat can't open links, open [the page for AI assistants](for-ai-assistants.md), press the copy button at the top
right of the text and paste it into the chat.

**Never paste your AI Manager key or your GitHub token into that chat. The assistant doesn't need them.**

## What you need first

- An **AI Manager key**. Lucas Vecchete sends it personally to people he knows. It can't be requested. Without a key,
  stop here: the app can't start.
- **Home Assistant OS**, with Home Assistant 2026.12 or newer. Look under **Settings > About**: **Installation method**
  says **Home Assistant OS**, and **Core** shows the version.
- A 64-bit machine: a Raspberry Pi 4 or 5, a mini PC or a virtual machine.
- On a PC or a virtual machine, a processor with **AVX**, a feature that newer processors have. A virtual machine needs
  the processor type of its host.
- **Memory**: 4 GB works, without the heaviest tools. 8 GB is better. Look under **Settings > System > Hardware**, at
  **Memory**. The second number is what your machine has.
- **20 GB of free disk space**. Look under **Settings > System > Storage**.
- Internet, all the time.
- A free **GitHub account**. GitHub is a website that keeps files. Make one at <https://github.com/signup>.
- A paid plan or an API key of **Claude**, **ChatGPT** or **Google**. An API key is a password that is billed by use.

Know this before you start: **the agents can do everything an administrator can, and everything on the machine itself,
without asking you first.** Make a backup under **Settings > System > Backups** and keep a copy on another device.
[What it may do in your house](../ai_manager/DOCS.md#what-it-may-do-in-your-house) says more.

## Step 1: Add the AI Manager repository

A repository is an address where Home Assistant finds apps.

1. In Home Assistant's sidebar, press **Settings**, then **Apps**.
2. Press **Install app** at the bottom right. The **App store** opens.
3. Press the three dots at the top right.
4. Choose **Repositories**.
5. Press **Add** at the bottom right.
6. Paste this address into **URL**: `https://github.com/Vecchete/ha-ai-manager`
7. Press **Add** in the small window.
8. Press the arrow at the top left to go back to the **App store**.

![The Apps page. The mark 2 is on the button Install app, at the bottom right.](pictures/open-app-store.png)

![The App store with its menu open. The mark 3 is on the three dots at the top right, the mark 4 on Repositories in the menu.](pictures/repositories-menu.png)

![The window Add repository. The mark 6 is on the field URL with the address in it, the mark 7 on the button Add below it.](pictures/add-repository.png)

**Done when**: the App store shows a part called **AI Manager apps**.

If you don't see it, wait a minute, then press the three dots and **Check for updates**.

## Step 2: Install AI Manager

Install **AI Manager** from the App store:

1. Under **AI Manager apps**, press the card **AI Manager**.
2. Press **Install**. Wait. It can take a few minutes.

![The part AI Manager apps of the App store. The mark 1 is around the card AI Manager.](pictures/app-card.png)

![The page of AI Manager. The mark 2 is on the button Install, at the bottom right of the first box.](pictures/install.png)

**Done when**: the page shows the tabs **Info**, **Documentation**, **Configuration** and **Log** at the top.

If it stops with "An unknown error occurred", the download was cut off. Press **Install** again. Don't start the app
yet. The next steps come first, all on this page.

## Step 3: Give AI Manager the key and the token

AI Manager needs two things. They are different, and you need both.

| | What it opens | Who makes it |
|---|---|---|
| **AI Manager key** | AI Manager's own program | Lucas Vecchete, for you |
| **GitHub token** | Your own GitHub account | You, below |

### The AI Manager key

It is one line that starts with `aim_`. It was made for you, so keep it to yourself. Have it ready to copy.

### Make the GitHub token

A token is a password for a program. With it, AI Manager makes a private place on your GitHub account, called
`my-house`, for what it knows about your house.

1. Sign in at <https://github.com>.
2. Open this link: [**Make your GitHub token**](https://github.com/settings/tokens/new?description=AI%20Manager&scopes=repo,read:org,admin:public_key&default_expires_at=none).
   The same link is on the app's **Info** tab, further down. GitHub may ask for your password or a code first.
3. Look at **Expiration**. It has to say **No expiration**. If it shows a date, choose **No expiration**. GitHub warns
   about that. It is all right here, because AI Manager needs the token every day.
4. Check that **repo**, **read:org** and **admin:public_key** have a tick. Change nothing else.
5. Go to the end of the page and press **Generate token**.
6. Copy the token. GitHub shows it only once. Don't save it anywhere: it goes straight into Home Assistant.

![The description of AI Manager on the Info tab. The mark is around the link Make your GitHub token.](pictures/info-token-link.png)

![A drawing of GitHub's page New personal access token (classic). The mark 3 is on Expiration, which says No expiration. The mark 4 is on the ticked repo, two more marks on read:org and admin:public_key. The mark 5 is on the green button Generate token.](pictures/github-new-token.png)

A drawing of GitHub's page. The real one has the same words in the same order.

![GitHub's page after the token is made. A message says to copy it now. A mark is around the copy button, two small squares next to the token.](pictures/github-token-copy.png)

Picture from [GitHub Docs](https://github.com/github/docs), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/),
made smaller. Your page may not have **Configure SSO**.

### Put both into Home Assistant

1. Go back to Home Assistant and press the **Configuration** tab of AI Manager.
2. Paste the key into **AI Manager key**.
3. Paste the token into **GitHub token**.
4. Press **Save**.

![The Configuration tab. The mark 1 is on the tab, the mark 2 on the field AI Manager key, the mark 3 on the field GitHub token, both filled in and shown as dots, and the mark 4 on the button Save.](pictures/configuration.png)

**Done when**: **Save** turns grey and both fields still show dots.

Paste each one whole, with no space before or after it. The key goes into the upper field, the token into the lower one.

## Step 4: Turn Protection mode off

This gives the agents the operating system under Home Assistant. It needs no SSH, and you type no commands.
[Root access](../ai_manager/DOCS.md#root-access-the-systems-shell) says what it means.

1. Press the **Info** tab.
2. Under **Controls**, turn **Protection mode** off.

![The Info tab before the change. The mark 1 is on the tab Info, the mark 2 on the switch Protection mode, the last one under Controls, which is on.](pictures/protection-mode.png)

Home Assistant then shows a red warning at the top of the page: **Protection mode disabled!** You broke nothing. This
is how it has to be. Don't press **Enable** in the warning, since AI Manager does not start with Protection mode on.

![The red warning Protection mode disabled! at the top of the Info tab, with a button Enable that you do not press. A mark is around the warning.](pictures/protection-mode-warning.png)

**Done when**: the switch **Protection mode** is off and the warning is there.

## Step 5: Turn on Auto update and Show in sidebar

On the same **Info** tab, turn **Auto update** and **Show in sidebar** on.

1. Press the switch at **Auto update**.
2. Press the switch at **Show in sidebar**.

![The switches under Controls. The mark 1 is on Auto update and the mark 2 on Show in sidebar, both on.](pictures/auto-update-sidebar.png)

**Done when**: both switches are blue, and **AI Manager** is in Home Assistant's sidebar.

## Step 6: Start AI Manager

1. Press **Start**, at the top of **Controls**. Wait until the page says **Running**.
2. Press **Open Web UI**.

![The Info tab before the start. The mark 1 is on the button Start.](pictures/start.png)

![The Info tab of the running app. The mark 2 is on the button Open Web UI, at the bottom right of the first box.](pictures/open-web-ui.png)

The first start downloads the agents and their tools. It takes about ten minutes. AI Manager's screen has three tabs:
**Chat**, **Admin** and **Terminal**. Under **Admin** you see how long it has been.

![AI Manager's screen with the tab Admin marked. In the middle it says: Setting up AI Manager for the first time. This takes about ten minutes, and a clock counts.](pictures/first-start.png)

**Done when**: under **Admin**, the message about setting up is gone.

If the app does not stay on **Running**, open [When it does not start](#when-it-does-not-start). You can close the
browser while it sets up. The setup goes on.

## Step 7: Sign an agent in

An agent is the AI program that does the work: **Claude Code**, **Codex** or **Antigravity**. You use it with your own
account. One is enough to begin with.

1. Press the **Chat** tab, then **Add an account**. You can also press **Admin**, then **Agent**, to add an account.
2. Press the **+** of your agent.
3. Choose how you pay. A monthly plan has its own line, such as **Claude subscription** or **Google account**. An API
   key has its own line too.
4. Follow what the window says: mostly you open a link, sign in and paste a code back.

![The tab Chat says: Chat needs an AI account. The mark 1 is on the button Add an account.](pictures/chat-needs-account.png)

![The page Agent under Admin, with one plus button for each agent. The mark 2 is on the plus of Claude Code.](pictures/agent-add.png)

![The window Add for Claude Code, with four choices: Claude subscription, Long-lived token, Anthropic API key and Gateway key.](pictures/add-account.png)

**Done when**: your account stands under your agent, and **Chat** opens.

After you sign in with a plan, you can also reach your agents from the maker's own app. This is called remote control.
[What leaves your house](../ai_manager/DOCS.md#what-leaves-your-house) says what it means.

## Step 8: Let your automations ask an agent

An automation is something Home Assistant does by itself, such as turning on a light at night.

1. Open **Automations**: press **Admin**, then **Automations**.
2. Press **Switch on**.
3. Under **Limits**, at **Automations may**, choose **Look and act**.
4. Press **Save**.

![The page Automations. The mark 1 is on Automations in the menu at the left, the mark 2 on the button Switch on.](pictures/automations-switch-on.png)

![The box Limits. The mark 3 is on Automations may, set to Look and act, and the mark 4 on the button Save.](pictures/automations-look-and-act.png)

**Done when**: the button says **Switch off** and **Automations may** says **Look and act**.

**Look and act** means that an automation can let an agent change things, when you write that in the automation.
[Automations that ask an agent](../ai_manager/DOCS.md#automations-that-ask-an-agent) says how.

## Say hello

1. Press the **Chat** tab. Type a question into the large box.
2. Press the arrow to send it.

![The tab Chat with a new session. The mark 1 is around the box with a question typed in it, the mark 2 on the arrow that sends it.](pictures/chat-new-session.png)

Five questions to try:

1. "Which devices in my house are not answering, and why?"
2. "Make an automation that turns on the hall light when the door opens at night. Show it to me before you save it."
3. "My electricity use went up this month. What is using it?"
4. "Back up Home Assistant, then tell me what could break if I update it now."
5. "Make me a simple dashboard for the tablet in the kitchen."

**Done when**: the agent answers about your own house.

If **AI Provider** under the box says **Authentication needed**, choose the agent you signed in.

## When it does not start

Home Assistant tells you why in two places:

- **Notifications**, in Home Assistant's sidebar.
- The app's **Log** tab.

The message names everything that is missing at once. Do what it lists, then press **Start** on the **Info** tab.

| The message is about | What to do |
|---|---|
| The AI Manager key is missing | Paste it into **AI Manager key** on the **Configuration** tab and press **Save**. |
| The key is not whole | Clear the field, copy the whole line, from `aim_` on, paste it and press **Save**. |
| The key does not work | Paste it again. If it still fails, ask the person who sent it for a new one. |
| GitHub did not answer | Check the internet connection of the machine, then press **Start**. |
| GitHub does not accept the token | Copy it again, or make a new one with [the link](#make-the-github-token). Paste it and press **Save**. |
| The key is in the token's field, or the two are swapped | Clear both fields, paste each into its own and press **Save**. |
| A classic token lacks a right | On GitHub, open your tokens, choose this one, tick the right it names and press **Update token**. |
| A fine-grained token lacks a right | On GitHub, edit the token as the message says and save it. |
| Protection mode is on | Turn it off on the **Info** tab, under **Controls**. |

Two more things can go wrong:

- **Home Assistant asks for the GitHub token** when you press **Start**: the field is empty. Fill it and press **Save**.
- **Home Assistant names a port**: another app uses it. [Problems](../ai_manager/DOCS.md#problems) says what to do.

## Where to go from here

The documentation has a chapter on each of these:

- [The first hour](../ai_manager/DOCS.md#the-first-hour)
- [my-house](../ai_manager/DOCS.md#my-house), your private place on GitHub
- [Agents and accounts](../ai_manager/DOCS.md#agents-and-accounts)
- [The ports](../ai_manager/DOCS.md#the-ports), what is open on your home network and how to close it
- [Backup and Restore](../ai_manager/DOCS.md#backup-and-restore)
- [Stopping and removing](../ai_manager/DOCS.md#stopping-and-removing)
- [Problems](../ai_manager/DOCS.md#problems)
