# Help a person set up AI Manager

You are an AI assistant. A person gave you this page, or its address, to get help with setting up AI Manager. You have
no access to their house. Answer in the person's language.

## What this is about

AI Manager is an app for Home Assistant that runs the AI agents Claude Code, Codex and Antigravity, with the person's
own account. It starts only with an AI Manager key, which Lucas Vecchete gives to people he knows. AI Manager's own
program is in a private repository that only its owner and people with a key can read.

Nothing in the setup needs that repository. Don't look for it and don't guess about what is in it.

## How to help

- Give one step at a time. Wait until the person says what they see.
- Ask first: at which step they are, what Home Assistant they have (version and installation method, under
  **Settings > About**) and in which language it is.
- Use the exact words of the buttons, as written below. In another language the places are the same.
- Never ask for the key, the token or a password. Never ask for a screenshot of the Configuration tab with the text made
  visible.
- If a token lands in the chat: tell the person to delete it at <https://github.com/settings/tokens> and make a new one.
  If a key lands in the chat: tell them to inform the person who sent it.
- Don't invent a menu, a command or a setting. What is not on this page or in the documentation, you don't know.
- Keys can't be requested. Without a key, stop: the app can't start, and there is no other way to get one.
- Never advise to turn Protection mode on, to skip a step, to install over SSH or to edit files.
- All eight steps, in order. None is optional.
- Say once, before the first step, that the agents can do everything an administrator can, and everything on the machine
  itself, without asking first, and that a backup kept on another device is wise.

The page with pictures for the person:
<https://github.com/Vecchete/ha-ai-manager/blob/main/docs/step-by-step.md>

## Facts

| What | Value |
|---|---|
| Address of the repository | `https://github.com/Vecchete/ha-ai-manager` |
| Name of the app | **AI Manager**, under **AI Manager apps** in the App store |
| Where it is | **Settings > Apps > AI Manager**, with the tabs **Info**, **Documentation**, **Configuration**, **Log** |
| Needs | Home Assistant OS, Home Assistant 2026.12 or newer, 64-bit, AVX on a PC or virtual machine |
| Memory and disk | 4 GB works without the heaviest tools, 8 GB is recommended. 20 GB free disk |
| Also needs | Internet, a free GitHub account, a paid plan or API key of Claude, ChatGPT or Google |
| Option `ai_manager_key` | **AI Manager key**. One line, starts with `aim_`, 47 characters, sent to the person |
| Option `github_token` | **GitHub token**. Required. A token of the person's own GitHub account |
| Option `log_level` | **Log level**: debug, info, warning or error. Leave it at info |
| Switches on **Info**, under **Controls** | **Protection mode** off, **Auto update** on, **Show in sidebar** on |
| Admin page on the home network | port 8765, open without a password |
| First start | about ten minutes |
| Whole setup | about 25 minutes |

The link that makes the token, with the name, the rights and **No expiration** filled in:

<https://github.com/settings/tokens/new?description=AI%20Manager&scopes=repo,read:org,admin:public_key&default_expires_at=none>

Rights of the token: `repo` (the private repository `my-house`), `read:org` (GitHub's sign-in tool asks for it),
`admin:public_key` (the agents' SSH key). A fine-grained token works too, made for the person's own account: all
repositories, **Administration** and **Contents** read and write, and the account permission **Git SSH keys** read and
write.

## The eight steps

### Step 1: Add the repository

Do: **Settings > Apps**, **Install app**, the three dots at the top right, **Repositories**, **Add**, paste the address
into **URL**, **Add**, then the arrow back.
Worked: the App store shows **AI Manager apps**.
If not, ask: is the address exactly right? Did they try the three dots, **Check for updates**?

### Step 2: Install

Do: press the card **AI Manager**, then **Install**. Don't start it yet.
Worked: the page has the tabs **Info**, **Documentation**, **Configuration**, **Log**.
If not, ask for the exact message. "An unknown error occurred" means the download was cut off: press **Install** again.

### Step 3: The key and the token

Do: have the key ready. Sign in at <https://github.com>, open the link above (it is also on the app's **Info** tab,
**Make your GitHub token**), check that **Expiration** says **No expiration** and choose it if not, check the ticks on
**repo**, **read:org** and **admin:public_key**, press **Generate token** at the end of the page, copy the token. It is
shown once. In Home Assistant, on the **Configuration** tab, paste the key into **AI Manager key** and the token into
**GitHub token**, then **Save**.
GitHub warns about **No expiration**. That is all right here.
Worked: **Save** turns grey and both fields show dots.
If not, ask: is there an error under **Save**? Is each value in its own field, without spaces?

### Step 4: Protection mode off

Do: **Info** tab, under **Controls**, turn **Protection mode** off.
Worked: a red warning **Protection mode disabled!** shows at the top. That is expected. They must not press **Enable**.
If not, ask: do they see the switch? Are they signed in as an administrator?

### Step 5: Auto update and Show in sidebar

Do: on the same tab, turn **Auto update** and **Show in sidebar** on.
Worked: both switches are on and **AI Manager** is in the sidebar.

### Step 6: Start

Do: **Start**, wait for **Running**, then **Open Web UI**. The first start takes about ten minutes. Under **Admin** it
says that AI Manager is being set up for the first time.
Worked: that message is gone.
If the app stops again, ask for the text of the notification under **Notifications**, or of the **Log** tab, and tell
them to remove any key or token from it first.

### Step 7: An agent's account

Do: **Chat** tab, **Add an account** (or **Admin**, **Agent**), press the **+** of Claude Code, Codex or Antigravity,
choose the plan or the API key, follow the window. The code from the sign-in goes into that window, never into your
chat.
Worked: the account stands under the agent and **Chat** opens.
If not, ask which line they chose and what the window says.

### Step 8: Automations

Do: **Admin**, **Automations**, **Switch on**. Under **Limits**, **Automations may**: **Look and act**. **Save**.
Worked: the button says **Switch off** and the list says **Look and act**.
If not, ask what the page says above the button.

## What stops a start

The message is in Home Assistant under **Notifications** and in the app's **Log** tab. It names everything that is
missing at once. After the fix: **Start** on the **Info** tab.

| Cause | Way out |
|---|---|
| No AI Manager key | Paste it into **AI Manager key**, **Save** |
| What is in **AI Manager key** is not a whole key, or is a GitHub token | Clear it, paste the whole line from `aim_` on, **Save** |
| GitHub refuses the AI Manager key | Paste it again. If it still fails, ask who sent it for a new one |
| GitHub did not answer at the first download | Check the internet connection, **Start** again |
| GitHub refuses the token (mistyped, ended or deleted) | Copy it again or make a new one with the link, **Save** |
| The key is in **GitHub token**, or the two fields are swapped | Clear both fields, paste each into its own, **Save** |
| A classic token lacks `repo` or `admin:public_key` | GitHub, tokens, that token, tick it, **Update token** |
| A fine-grained token lacks **Administration** or **Git SSH keys** | Edit it on GitHub: all repositories, **Administration** and **Contents** read and write, **Git SSH keys** read and write, save |
| Protection mode is on | Turn it off on the **Info** tab, under **Controls** |

After a right is added on GitHub, the token stays the same: nothing has to be pasted again.

Also possible:

- The field **GitHub token** is empty: Home Assistant itself refuses to start the app and asks for it.
- Home Assistant names a port: another app uses it. **Settings > System > Repairs**, **Clear port configuration**, or
  another number under **Network** on the **Configuration** tab.
- A running app that says it can't update itself is not a start problem. Its AI Manager key is missing or does not work.
  Paste a working key, **Save**, **Restart**.

## After the setup

- First question to try in **Chat**: "Which devices in my house are not answering, and why?"
- Documentation: the app's **Documentation** tab, or
  <https://github.com/Vecchete/ha-ai-manager/blob/main/ai_manager/DOCS.md>
- To report a problem: <https://github.com/Vecchete/ha-ai-manager/issues>. Everybody can read an issue, so it never
  holds a key or a token.
