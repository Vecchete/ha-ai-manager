# AI Manager

Ask in your own words, and an AI agent does the job in your Home Assistant. It finds why a device stopped answering,
writes an automation, builds a dashboard or checks what an update could break.

AI Manager runs **Claude Code**, **Codex** and **Antigravity** next to Home Assistant, with your own account. It keeps
what it knows about your house in a private repository, `my-house`, on your GitHub account.

**AI Manager is private.** The app starts only with an AI Manager key, which Lucas Vecchete gives to people he knows.
Please don't ask for one, and don't install the app without one.

[![Add the repository to my Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FVecchete%2Fha-ai-manager)

[**Make your GitHub token**](https://github.com/settings/tokens/new?description=AI%20Manager&scopes=repo,read:org,admin:public_key&default_expires_at=none):
GitHub opens with everything filled in. Press **Generate token** at the end of the page, copy the token and paste it
into the **Configuration** tab.

The installation has **eight steps**, and only you can do them:
[step by step, with pictures](https://github.com/Vecchete/ha-ai-manager/blob/main/docs/step-by-step.md), also for an AI chat that helps you.

**You need**

- An **AI Manager key**, sent to you personally.
  [About the key](https://github.com/Vecchete/ha-ai-manager/blob/main/ai_manager/DOCS.md#the-ai-manager-key).
- Home Assistant OS with Home Assistant 2026.12 or newer, on a 64-bit machine. A PC or virtual machine needs a
  processor with AVX.
- 4 GB of memory works, without the heavy tools. 8 GB is recommended.
- A free GitHub account, and a token of it. The app starts only with the key and the token.
- A Claude plan (Pro or higher), a ChatGPT plan (Plus or higher), a Google account, or an API key of one of them.

**Before you install, know this.** The agents can do everything an administrator can, and everything on the machine
itself, without asking first: turning **Protection mode** off for this app is a step of the installation, and the app
does not start without it. What they read while they work goes to the maker of the agent. 20 ports are open on your home
network without a password, and you can close them. AI Manager costs nothing, the maker charges what it charges.

The **Documentation** tab says what the app may do and how to remove it.
