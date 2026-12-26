# Set up AI Manager, step by step

AI Manager is an app for Home Assistant. It puts an AI agent to work on your house: you ask in your own words, and the
agent does the job. The setup takes about 25 minutes, most of it waiting. Nothing is lost if you stop in between and go
on later.

The pictures show Home Assistant in English. In another language the places are the same.

## Let an AI help you

Copy this and paste it into ChatGPT, Claude, Gemini or another AI chat:

```
Help me set up AI Manager in my Home Assistant, one step at a time.
Read this page first and follow it:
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
- **A machine that can run it**: Home Assistant Green, a Raspberry Pi 4 or 5, or a mini PC. Some small PCs with an Intel
  Celeron or Pentium processor, such as the J4125 or the N5105, can't run Claude Code. The technical word for what they
  lack is AVX. If your Home Assistant runs in a virtual machine, set that machine's processor type to **host**.
- **Memory**: 4 GB works, without the heaviest tools. 8 GB is better. Look under **Settings > System > Hardware**, at
  **Memory**. The second number is what your machine has.
- **20 GB of free disk space**. Look under **Settings > System > Storage**.
- Internet, all the time.
- A free **GitHub account**. GitHub is a website that keeps files. Make one at <https://github.com/signup>.
- **An account for the AI**: a **Claude** plan (Pro or higher), a **ChatGPT** plan (Plus or higher), or a **Google**
  account. The Google account works without a paid plan, with a limit for each week. An API key of one of them works too.
  That is a password for programs, and every use of it is billed. AI Manager itself costs nothing.
  [What it costs](../ai_manager/DOCS.md#what-it-costs) says more.
- A computer is easier than a phone, because you copy long lines.
- **Your own computer**, with Windows, macOS or Linux, for the last step.

Know this before you start:

- **The agents can do everything an administrator can, and everything on the machine itself, without asking you first.**
  [What it may do in your house](../ai_manager/DOCS.md#what-it-may-do-in-your-house) says more.
- What they read while they work goes to the maker of the agent: Anthropic, OpenAI or Google.
  [What leaves your house](../ai_manager/DOCS.md#what-leaves-your-house) says more.
- Make a backup of Home Assistant first and download it to your computer.
  [Home Assistant's own page](https://www.home-assistant.io/common-tasks/general/backups/) shows how.
- You can take AI Manager away again at any time. [Stopping and removing](../ai_manager/DOCS.md#stopping-and-removing)
  says how.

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

**Done when**: the page shows the tabs **Info**, **Documentation**, **Configuration** and **Log** at the top. **Don't
press Start yet.** The next three steps come first, all on this page.

If it stops with "An unknown error occurred", the download was cut off. Press **Install** again.

## Step 3: Give AI Manager the key and the token

AI Manager needs two things. They are different, and you need both.

| | What it opens | Who makes it |
|---|---|---|
| **AI Manager key** | AI Manager's own program | Lucas Vecchete, for you |
| **GitHub token** | Your own GitHub account | You, below |

### The AI Manager key

It is one line that starts with `aim_`. It was made for you, so keep it to yourself.

1. In Home Assistant, press the **Configuration** tab of AI Manager.
2. Copy your key, the whole line, and paste it into **AI Manager key**.

Leave this page open and don't press **Save** yet. The token has to be there too.

### Make the GitHub token

A token is a password for a program. With it, AI Manager makes a private place on your GitHub account, called
`my-house`, for what it knows about your house.

1. Sign in at <https://github.com>, in another tab of your browser.
2. Open this link there: [**Make your GitHub token**](https://github.com/settings/tokens/new?description=AI%20Manager&scopes=repo,read:org,admin:public_key&default_expires_at=none).
   GitHub may ask for your password or a code once more.
3. Look at **Expiration**. It has to say **No expiration**. If it shows a date, choose **No expiration**. GitHub warns
   about that. It is all right here, because AI Manager needs the token every day.
4. Check that **repo**, **read:org** and **admin:public_key** have a tick. Change nothing else.
5. Go to the end of the page and press **Generate token**.
6. Copy the token: press the two small squares next to it. GitHub shows it only once, so paste it now, as the next lines
   say.

![A drawing of GitHub's page New personal access token (classic). The mark 3 is on Expiration, which says No expiration. The mark 4 is on the ticked repo, two more marks on read:org and admin:public_key. The mark 5 is on the green button Generate token.](pictures/github-new-token.png)

A drawing of GitHub's page. The real one has the same words in the same order.

![GitHub's page after the token is made. A message says to copy it now. A mark is around the copy button, two small squares next to the token.](pictures/github-token-copy.png)

Picture from [GitHub Docs](https://github.com/github/docs), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/),
made smaller. Your page may not have **Configure SSO**.

### Put the token into Home Assistant

Go back to the **Configuration** tab in Home Assistant, where your key already is.

3. Paste the token into **GitHub token**. Leave **SSH key of your computer** empty. That is step 9.
4. Press **Save**.

![The Configuration tab. The mark 1 is on the tab, the mark 2 on the field AI Manager key, the mark 3 on the field GitHub token, both filled in and shown as dots, and the mark 4 on the button Save. The field SSH key of your computer is empty.](pictures/configuration.png)

**Done when**: **Save** turns grey and both fields still show dots.

The key goes into the first field, the token into the second, each one whole. Did the token get lost on the way? Make
a new one with the same link, and delete the lost one at <https://github.com/settings/tokens>.

## Step 4: Turn Protection mode off

This opens the machine itself to the agents: the operating system under Home Assistant, which they need for their work.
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
2. Press **Open Web UI**. It opens with **Setting up AI Manager**. Wait there.

![The Info tab before the start. The mark 1 is on the button Start.](pictures/start.png)

![The Info tab of the running app. The mark 2 is on the button Open Web UI, at the bottom right of the first box.](pictures/open-web-ui.png)

The first start downloads the agents and their tools. It takes about ten minutes.

![AI Manager's screen, open on the tab Admin. It says Setting up AI Manager. Two lines show what is being done, and a clock counts.](pictures/welcome-setup.png)

**Done when**: the page says **Add your AI account**. It goes there by itself.

You can close the browser while it sets up. The setup goes on, and **AI Manager** in the sidebar brings you back.

If the page says **Not installed**, it also says why, and AI Manager tries again by itself. If the app does not stay on
**Running**, open [When it does not start](#when-it-does-not-start).

## Step 7: Add your AI account

An agent is the AI program that does the work. You use it with your own account. One is enough to begin with.

| You have | Press | Then choose |
|---|---|---|
| A Claude plan, Pro or higher | **Claude** | **Claude subscription** |
| A ChatGPT plan, Plus or higher | **ChatGPT** | **ChatGPT** |
| A Google account | **Google Gemini** | **Google account** |
| An API key | the one that made it | the line with **API key** in its name |

1. Press the line of the account you have.
2. Choose the line from the table. The other lines are for special cases.
3. Follow what the window says: mostly you open a link, sign in, copy a code and paste it back.

**With ChatGPT**, turn a switch on first, or ChatGPT does not take the code: in your
[ChatGPT security settings](https://chatgpt.com/#settings/Security), **Enable device code sign-in for Codex, Excel,
PowerPoint, and Word**. Once is enough. With an account from work or school, its administrator does it.

![The page Add your AI account, with a line each for Claude, ChatGPT and Google Gemini. The mark 1 is on the line of Claude.](pictures/welcome-account.png)

![The window Add for Claude, with four choices: Claude subscription, Long-lived token, Anthropic API key and Gateway key. The mark 2 is on Claude subscription.](pictures/add-account.png)

**Done when**: the page says **AI Manager is ready**. **Chat** is open from now on.

![The page AI Manager is ready. Your account stands in its line, and below are the buttons Open Admin and Open Chat.](pictures/welcome-ready.png)

More accounts can be added at any time: press **Admin**, then **Agent**, then the **+** of the agent.

After you sign in with a plan, you can also reach your agents from the maker's own app. This is called remote control.
[What leaves your house](../ai_manager/DOCS.md#what-leaves-your-house) says what it means.

## Step 8: Let your automations ask an agent

An automation is something Home Assistant does by itself, such as turning on a light at night.

1. Open **Automations**: press **Open Admin**, or the tab **Admin**, and then **Automations**.
2. Press **Switch on**.
3. Under **Limits**, at **Automations may**, choose **Look and act**.
4. Press **Save**.

![The page Automations. The mark 1 is on Automations in the menu at the left, the mark 2 on the button Switch on.](pictures/automations-switch-on.png)

![The box Limits. The mark 3 is on Automations may, set to Look and act, and the mark 4 on the button Save.](pictures/automations-look-and-act.png)

**Done when**: the button says **Switch off** and **Automations may** says **Look and act**.

By itself this changes nothing in your house. **Look and act** means that an automation can let an agent change things,
when you write that in the automation.
[Automations that ask an agent](../ai_manager/DOCS.md#automations-that-ask-an-agent) says how.

## Step 9: Let your computer in with SSH

SSH is a command line on the machine itself, as its highest user, from your computer. It is the way in when Home
Assistant's page does not open. Your computer shows who it is with a key: a pair of files, of which only the public one
leaves your computer.

### Make the key on your computer

1. Open a terminal. On Windows it is **PowerShell**, on a Mac **Terminal**, on Linux a terminal.
2. Type `ssh-keygen -t ed25519` and press Enter. Press Enter at every question. If it says that the file already
   exists, type `n` and press Enter: you have a key.
3. Type `cat ~/.ssh/id_ed25519.pub` and press Enter. Copy the whole line it shows. It starts with `ssh-ed25519`.

### Give it to AI Manager

4. In Home Assistant, open **Settings > Apps > AI Manager** and press the **Configuration** tab.
5. Paste the line into **SSH key of your computer**. Several computers go in one after another.
6. Press **Save**.
7. Home Assistant asks **Restart AI Manager?** Press **Restart**. If an agent is at work, press **Cancel**, and press
   **Restart** on the **Info** tab when it is done.

![The Configuration tab of AI Manager. The mark 4 is on the tab, the mark 5 on the field SSH key of your computer with a public key in it, and the mark 6 on the button Save.](pictures/ssh-key-field.png)

![The window Restart AI Manager? of Home Assistant. The mark 7 is on the button Restart, next to Cancel.](pictures/ssh-restart.png)

### Try it

8. In the terminal of your computer, type `ssh root@homeassistant.local -p 22222` and press Enter.
9. The first time, it asks whether to go on. Type `yes` and press Enter.

**Done when**: the line ends in `#`. You are on the machine. Type `exit` to leave.

| If it says | What to do |
|---|---|
| `Could not resolve hostname` | Use the machine's address in place of `homeassistant.local`, such as `ssh root@192.0.2.7 -p 22222`. **Settings > System > Network** shows the address, and so does your router's list of devices. |
| `Connection refused` | AI Manager is still starting. Wait a minute and try again. A notification **AI Manager: the SSH key** says when something in the field is wrong. |
| `Permission denied` | The line in the field is not the key of this computer. Copy it again as above, paste it, **Save**, **Restart**. |

The field takes the public key only, from the file whose name ends in `.pub`. The other file is your private key. It
stays on your computer.

### By hand, in Home Assistant OS

This is how Home Assistant itself does it. Use it when AI Manager does not run, or when you want to know how it works.
You need a USB stick, and the key from above.

1. **Everything on the stick is deleted.** Format it FAT32 or exFAT, with the name `CONFIG`, in capitals, as your row
   says.

   | Your computer | How to format the stick |
   |---|---|
   | Windows | In File Explorer, right-click the stick, **Format**, choose the file system, type `CONFIG` as the volume label, **Start** |
   | Mac | In **Disk Utility**, choose the stick, **Erase**, name it `CONFIG`, format **MS-DOS (FAT)** or **ExFAT** |
   | Linux | In **Disks**, choose the stick and format it as FAT with the name `CONFIG` |

2. Put your public key on the stick, in a file called `authorized_keys`, with nothing after the name. Type the line of
   your computer. On Windows, put the letter of the stick in place of `D:`. On Linux, put the place where it shows the
   stick.

   | Your computer | The line |
   |---|---|
   | Windows (PowerShell) | `copy ~/.ssh/id_ed25519.pub D:\authorized_keys` |
   | Mac | `cp ~/.ssh/id_ed25519.pub /Volumes/CONFIG/authorized_keys` |
   | Linux | `cp ~/.ssh/id_ed25519.pub /media/$USER/CONFIG/authorized_keys` |

3. Eject the stick and plug it into the machine that runs Home Assistant. A virtual machine needs the stick passed
   through to it.
4. Open the command line of Home Assistant OS. Either install the app **Terminal & SSH** under **Settings > Apps**,
   press **Start** and then **Open Web UI**. Or use a keyboard and a screen on the machine, which shows `ha >`.
5. Type `ha os import` and press Enter. It says "Command completed successfully.", which means only that it ran. Your
   login is the proof: try it as above. Then pull the stick out.

![The window of the app Terminal & SSH. The mark 5 is on the command ha os import. Its answer stands below.](pictures/ssh-import.png)

What is on the stick replaces every key the system had, so one stick holds all of them, one per line. A stick without
the file takes all keys away and stops SSH. AI Manager puts the keys of its field back at its next start.

### Take a computer's access away

To take it away, clear **SSH key of your computer**, press **Save** and then **Restart**.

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

If it says **Authentication needed** further down, at **AI Provider**, choose the agent you signed in there.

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
- [SSH](../ai_manager/DOCS.md#ssh-the-machines-command-line-from-your-computer) from your computer to the machine
- [Backup and Restore](../ai_manager/DOCS.md#backup-and-restore)
- [Stopping and removing](../ai_manager/DOCS.md#stopping-and-removing)
- [Problems](../ai_manager/DOCS.md#problems)
