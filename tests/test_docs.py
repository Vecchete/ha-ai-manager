"""What people read: the README, the documentation, the app store's page and the changelog."""

import re

import pytest
import yaml

from conftest import APP, ROOT

PAGES = {name: (ROOT / name).read_text(encoding="utf-8")
         for name in ("README.md", "ai_manager/README.md", "ai_manager/DOCS.md", "ai_manager/CHANGELOG.md")}
DOCS = PAGES["ai_manager/DOCS.md"]
TOKEN_LINK = ("https://github.com/settings/tokens/new?description=AI%20Manager&scopes=repo,read:org,admin:public_key"
              "&default_expires_at=none")
ADD_LINK = ("https://my.home-assistant.io/redirect/supervisor_add_addon_repository/"
            "?repository_url=https%3A%2F%2Fgithub.com%2FVecchete%2Fha-ai-manager")


def section(title: str) -> str:
    return DOCS.split(f"\n## {title}\n")[1].split("\n## ")[0]


def test_no_figure_is_left_to_measure():
    """Filled in from a fresh machine before a release, which runs these tests."""
    assert not [name for name, text in PAGES.items() if "<<MEASURE" in text]


def test_the_documentation_answers_in_this_order():
    titles = re.findall(r"^## (.+)$", DOCS, re.M)
    wanted = ["What you need", "What it costs", "What it may do in your house", "What leaves your house", "Install",
              "The GitHub token", "The first hour", "my-house", "Agents and accounts", "Tools of the agents",
              "Automations that ask an agent", "The ports", "Updates", "Backup and Restore",
              "Root access: the system's shell", "Stopping and removing", "Problems"]
    assert [title for title in titles if title in wanted] == wanted
    # What it is and five things to ask come before anything else.
    opening = DOCS.split("\n## ")[0]
    assert len(re.findall(r"^\d\. \"", opening, re.M)) == 5


def test_what_somebody_needs_is_said_before_installing():
    for words in ("2026.12", "64-bit", "AVX", "4 GB works", "8 GB is recommended", "3.5 GB", "20 GB", "GitHub account", "API key"):
        assert words in section("What you need"), words


@pytest.mark.parametrize("name", ["README.md", "ai_manager/README.md", "ai_manager/DOCS.md"])
def test_the_repository_can_be_added_with_one_click(name):
    assert ADD_LINK in PAGES[name]


def test_the_token_is_asked_for_with_the_same_rights_everywhere():
    """The link fills them in, and No expiration. It stands on every page that asks for the token. Home Assistant shows
    the text of a field as it is: nothing in it can be pressed, and an address runs out of the page on a phone. So that
    text says where the link is, on the tab beside it, and stays short: what the rights are for is in the
    documentation."""
    pages, fields = [PAGES["README.md"], DOCS], []
    link = "Make your GitHub token"
    assert f"[**{link}**]({TOKEN_LINK})" in PAGES["ai_manager/README.md"], "the Info tab"
    for language, where in (("en", f"open the Info tab and press {link}"),
                            ("pt-BR", f"abra a aba Info e clique em {link}")):
        translations = yaml.safe_load((APP / "translations" / f"{language}.yaml").read_text(encoding="utf-8"))
        fields.append(translations["configuration"]["github_token"]["description"])
        assert where in fields[-1] and "://" not in fields[-1]
        assert "my-house" in fields[-1] and len(fields[-1]) < 480
    for text in pages:
        assert TOKEN_LINK in text
        for words in ("my-house", "repo", "read:org", "admin:public_key"):
            assert words in text, words
        assert "`workflow`" not in text and ",workflow" not in text


#: What only a person can do, in the order that needs no second start. An installation without one of them is not like
#: the others, so the pages ask for all.
STEPS = [("https://github.com/Vecchete/ha-ai-manager",), ("Install **AI Manager**",),
         ("**AI Manager key**", "GitHub token", "**Configuration** tab", "**Save**"),
         ("**Info** tab", "**Protection mode** off", "operating system"),
         ("**Auto update** and **Show in sidebar** on",), ("Press **Start**", "**Open Web UI**"),
         ("**Google Gemini**", "add your AI account"),
         ("Open **Automations**", "press **Switch on**", "**Look and act**", "press **Save**")]


@pytest.mark.parametrize("text", [PAGES["README.md"].split("\n## Install\n")[1].split("\n## ")[0], section("Install")])
def test_every_step_of_the_installation_is_asked_for(text):
    steps = [" ".join(step.split()) for step in re.findall(r"(?ms)^\d\. (.+?)(?=^\S|\Z)", text)]
    assert len(steps) == len(STEPS) == 8
    for number, (step, wanted) in enumerate(zip(steps, STEPS), 1):
        for words in wanted:
            assert words in step, (number, words)
        assert not re.search(r"(?i)optional|you can also|if you (want|like)", step), number
    said = " ".join(text.split())
    assert "Do all eight steps, in this order. None is optional" in said


def test_other_pages_name_the_steps_by_their_right_number():
    said = " ".join(DOCS.split())
    assert "**Protection mode** off" in STEPS[4 - 1] and "Open **Automations**" in STEPS[8 - 1]
    assert {number for number in re.findall(r"[Ss]tep (\d)", said)} == {"4", "8"}
    assert "**eight steps**" in PAGES["ai_manager/README.md"]


@pytest.mark.parametrize("name", ["README.md", "ai_manager/README.md", "ai_manager/DOCS.md"])
def test_what_protection_mode_off_gives_is_said_before_the_steps(name):
    """Who installs it hands over the machine, and reads that first."""
    said = " ".join(PAGES[name].split())
    before = said if name == "ai_manager/README.md" else said.split("## Install ")[0]
    assert "everything on the machine itself, without asking" in before
    assert "Leave **Protection mode** on" not in said
    if name != "ai_manager/README.md":
        assert "as root" in before and "backup somewhere else" in before


def test_the_refusal_is_said_in_step_4_and_under_problems():
    for text in (PAGES["README.md"].split("\n## Install\n")[1], section("Install")):
        step = " ".join(re.search(r"(?ms)^4\. (.+?)(?=^\S)", text).group(1).split())
        assert "AI Manager does not start while it is on." in step
    problems = " ".join(section("Problems").split())
    for words in ("**The app stops right after its start**, or after an update: Protection mode is on",
                  "AI Manager key", "The app's log says which", "**Info** tab",
                  "**Controls**", "Home Assistant names a port**", "Home Assistant itself refuses to start it"):
        assert words in problems, words
    root = " ".join(section("Root access: the system's shell").split())
    assert "**does not start while Protection mode is on**" in root and "in a notification" in root
    assert "does not start without it" in " ".join(PAGES["ai_manager/README.md"].split())


@pytest.mark.parametrize("name", ["README.md", "ai_manager/README.md", "ai_manager/DOCS.md"])
def test_nothing_says_the_system_can_be_closed_again_or_that_two_ports_are_open(name):
    said = " ".join(PAGES[name].split())
    assert not re.search(r"(?i)protection mode\*\* on|turn protection mode on|to take it back|"
                         r"two (network )?ports|stays closed|ports are closed|system's shell is closed", said)


def test_the_number_of_open_ports_is_the_one_of_config_yaml():
    config = yaml.safe_load((APP / "config.yaml").read_text(encoding="utf-8"))
    count = sum(host is not None for host in config["ports"].values())
    for name in ("README.md", "ai_manager/README.md", "ai_manager/DOCS.md"):
        assert re.findall(r"(\d+) ports", PAGES[name]) == [str(count)], name


def test_every_open_port_stands_in_the_table_of_the_ports():
    config = yaml.safe_load((APP / "config.yaml").read_text(encoding="utf-8"))
    cells = re.findall(r"(?m)^\| ([\d, ]+) \|", section("The ports"))
    listed = [int(port) for cell in cells for port in cell.split(",")]
    assert sorted(listed) == sorted(host for host in config["ports"].values() if host is not None)
    rows = {line.split("|")[1].strip(): line for line in section("The ports").splitlines() if line.startswith("| ")}
    assert "and with the browser run programs in the app" in rows["8110, 8120, 8180, 8220"]
    assert "Kindly Web Search opens web pages through your machine too" in rows["8090, 8190, 8270, 8390"]
    assert "Nothing with your data" in rows["8160, 8320"]


@pytest.mark.parametrize("name", ["README.md", "ai_manager/README.md", "ai_manager/DOCS.md"])
def test_a_link_to_a_chapter_finds_it(name):
    """GitHub makes the address of a heading from its words: lower case, no punctuation, dashes for spaces."""
    there = {re.sub(r"[^\w\- ]", "", title.lower()).replace(" ", "-") for title in re.findall(r"^#+ (.+)$", DOCS, re.M)}
    for anchor in re.findall(r"\]\([^)\s]*DOCS\.md#([^)]+)\)", PAGES[name]):
        assert anchor in there, anchor


def test_the_first_hour_does_not_check_what_the_app_cannot_start_without():
    assert not re.search(r"(?i)step 4|system's shell|root access", section("The first hour"))


def test_the_documentation_shows_what_root_on_the_machine_is_good_for():
    said = " ".join(section("Root access: the system's shell").split())
    assert len(re.findall(r'- "[^"]+\?"', said)) == 5
    for words in ("how long the change lasts and how it goes back", "after your yes", "no lock", "two ways",
                  "system's own bus", "Docker, which needs Protection mode off", "`ai-manager app shell`",
                  "**Terminal**", "`exit` leaves", "erase the machine", "`ai-manager app shell 'cat /etc/os-release'`"):
        assert words in said, words
    assert "system's own bus" in " ".join(section("What the app can reach").split())


PUBLIC = [ROOT / "README.md", APP / "README.md", APP / "DOCS.md", APP / "CHANGELOG.md", APP / "config.yaml",
          *sorted((ROOT / "docs").glob("*.md")), *sorted((APP / "translations").glob("*.yaml"))]


@pytest.mark.parametrize("path", PUBLIC, ids=lambda path: str(path.relative_to(ROOT)))
def test_ssh_is_only_spoken_of_for_git(path):
    """The agents' key for Git and the download of AI Manager's program. The machine under Home Assistant needs none."""
    for line in path.read_text(encoding="utf-8").splitlines():
        assert not re.search(r"22222|authorized_keys", line), line
        if re.search(r"(?i)ssh", line):
            assert re.search(r"(?i)git", line), line


ABOUT_KEY = "https://github.com/Vecchete/ha-ai-manager/blob/main/ai_manager/DOCS.md#the-ai-manager-key"
ABOUT_LINK = f"[About the key]({ABOUT_KEY})"
NEEDS = {"README.md": "## What you need\n", "ai_manager/README.md": "**You need**\n", "ai_manager/DOCS.md": "## What you need\n"}


@pytest.mark.parametrize("name", NEEDS)
def test_the_key_comes_first_among_what_somebody_needs(name):
    first = PAGES[name].split(NEEDS[name])[1].lstrip().split("\n- ")[0]
    said = " ".join(first.split()).replace("**", "")
    assert said == f"- An AI Manager key, sent to you personally. {ABOUT_LINK}."
    assert "An **AI Manager key**, sent to you personally." in first


PRIVATE = ("**AI Manager is private.** The app starts only with an AI Manager key, which Lucas Vecchete gives to people "
           "he knows. Please don't ask for one, and don't install the app without one.")


@pytest.mark.parametrize("name, before", [("README.md", "Five things to ask it:"), ("ai_manager/DOCS.md", "Five things to ask it:"),
                                          ("ai_manager/README.md", "[![Add the repository")])
def test_every_page_says_first_that_ai_manager_is_private(name, before):
    paragraphs = [" ".join(part.split()) for part in PAGES[name].split("\n\n")]
    assert paragraphs.count(PRIVATE) == 1
    at = paragraphs.index(PRIVATE)
    assert paragraphs[at + 1].startswith(before) and not any(part.startswith("## ") for part in paragraphs[:at])


def test_who_gets_a_key_is_told_in_the_documentation():
    """Every link about the key, of the app and of its pages, leads there."""
    told = " ".join(section("The AI Manager key").split())
    for words in ("**Who gets one**: people Lucas Vecchete knows. He makes a key for each of them and sends it "
                  "personally. **Keys can't be requested**, in a GitHub issue or anywhere else. Without one, don't "
                  "install the app: it can't start. **When your key stops working**, tell him, and he sends you a new "
                  "one.", "Never put a key into a GitHub issue", "which everybody can read",
                  "no access to your GitHub account or to your Home Assistant"):
        assert words in told, words
    assert re.search(r"(?m)^## The AI Manager key$", DOCS) and re.search(r"(?m)^## The GitHub token$", DOCS)
    # The README says it where somebody looks for it, without a section of its own.
    assert "## The AI Manager key" not in PAGES["README.md"] and "](#the-ai-manager-key)" not in PAGES["README.md"]
    for name, text in PAGES.items():
        links = re.findall(r"\]\(([^)]*the-ai-manager-key)\)", text)
        assert links and set(links) == {ABOUT_KEY}, name


def test_the_documentation_says_what_the_key_missing_means_and_how_to_change_it():
    key = " ".join(section("The AI Manager key").split())
    assert key.startswith("The app downloads AI Manager and its updates with this key. It is one line that starts with "
                          "`aim_`, and it does not expire. It gives no access")
    assert key.endswith("paste your key, the whole line, and press **Save**. A new install then needs **Start** on the "
                        "**Info** tab. One that runs needs a restart, which ends what your agents are doing: Home "
                        "Assistant asks at once, or press **Restart** on the **Info** tab when no agent is working.")
    for words in ("A new install does not start", "keeps working", "your AI tools still update", "no fixes, nothing new",
                  "**Update** page", "Clear **AI Manager key**", "press **Save**", "when no agent is working"):
        assert words in key, words
    assert "taken back" not in key
    problem = " ".join(section("Problems").split())
    assert "**Home Assistant says that AI Manager can't update itself**" in problem
    assert "AI Manager itself stays at its version" in " ".join(section("Updates").split())


def test_the_two_things_for_github_stand_side_by_side():
    install = section("Install")
    assert ("\n\nThe app needs two things for GitHub. Each has one job, and you need both.\n\n"
            "| | What it is for | Who makes it |\n|---|---|---|\n"
            "| **AI Manager key** | AI Manager's own program and its updates, nothing else | Lucas Vecchete, for you |\n"
            "| **GitHub token** | Your own GitHub account: your private repository `my-house`, and what your agents do "
            "on GitHub | You, in four steps |\n") in install
    assert install.index("8. Open") < install.index("The app needs two things")
    said = " ".join(PAGES["README.md"].split())
    assert ("AI Manager starts only with both. They are two different things: the key opens AI Manager's own program, the "
            "token your own GitHub account. [About the key]") in said


def test_the_license_leaves_the_private_program_out():
    license_ = " ".join(PAGES["README.md"].split("\n## License\n")[1].split())
    assert license_ == ("MIT, for what is in this repository. **AI Manager Service**, the program it downloads, is private "
                        "and not part of that: nobody may copy it or pass it on.")


def test_nothing_says_how_to_get_a_key():
    """No page and no field."""
    said = dict(PAGES)
    for language in ("en", "pt-BR"):
        said[language] = (APP / "translations" / f"{language}.yaml").read_text(encoding="utf-8")
    asking = re.compile(r"(?i)how to get (a key|one\*)|get a key|no key yet|says how to get one|ainda não tem uma chave|"
                        r"como conseguir")
    assert [name for name, text in said.items() if asking.search(" ".join(text.split()))] == []


def test_the_changelog_says_that_keys_cannot_be_requested():
    entry = " ".join(PAGES["ai_manager/CHANGELOG.md"].split("\n## 0.10.1\n")[1].split("\n## ")[0].split())
    assert entry == (
        "- **AI Manager keys can't be requested.** Lucas Vecchete gives them to people he knows. The app's "
        "messages and its documentation say so now. - Your **GitHub token** opens only your own GitHub account. The app "
        "no longer tries it for AI Manager's own program when the key is missing: only the **AI Manager key** opens "
        "that.")


def test_the_changelog_says_what_the_chat_tab_changes():
    entry = " ".join(PAGES["ai_manager/CHANGELOG.md"].split("\n## 0.11.0\n")[1].split("\n## ")[0].split())
    for words in ("New tab **Chat**", "**Chat**, **Admin** and **Terminal**, in this order",
                  "AI Manager opens on Chat, and after that on the tab you pressed last", "Yep Anywhere always runs, and the switch",
                  "If you had turned it off, it starts with this update"):
        assert words in entry, words


def test_the_entry_of_the_version_that_brought_the_key_opens_with_what_to_do():
    entry = " ".join(PAGES["ai_manager/CHANGELOG.md"].split("\n## 0.10.0\n")[1].split("\n## ")[0].split())
    assert entry.startswith(
        "**From this version on AI Manager needs an AI Manager key to update itself.** Everything keeps working and your "
        "AI tools still update, but without a key AI Manager itself stays at its version: no fixes, nothing new. **After "
        "this update**, open the app's **Configuration** tab, paste your key into **AI Manager key** and press **Save**. "
        f"Press **Restart** when no agent is working. {ABOUT_LINK} - ")


@pytest.mark.parametrize("name, words", [
    ("README.md", "press **Save**. AI Manager starts only with both. They are two different things"),
    ("ai_manager/DOCS.md", "press **Save**. AI Manager starts only with both. The next two sections say more about "
                           "each. 4."),
    ("ai_manager/README.md", "The app starts only with the key and the token.")])
def test_it_is_said_that_the_app_needs_both(name, words):
    said = " ".join(PAGES[name].split())
    assert words in said and "without either of them" not in said


def test_the_readme_says_what_the_passwords_are_encrypted_with():
    assert "encrypted with a key that only your machine has" in " ".join(PAGES["README.md"].split())


@pytest.mark.parametrize("name", PAGES)
def test_no_link_leads_to_the_private_repository(name):
    assert not re.search(r"(\]\(|<)https://github\.com/Vecchete/ai-manager-service", PAGES[name])


def test_the_two_projects_say_that_one_is_private():
    assert "private repository" in PAGES["README.md"].split("\n## Two projects\n")[1].split("\n## ")[0]


def test_the_first_hour_starts_in_the_chat_and_names_the_tabs_in_their_order():
    first = " ".join(section("The first hour").split())
    assert "**Say hello.** Open **Chat**, start a new session with an agent" in first
    assert "The **Terminal** is the second way" in first and "three tabs" in first
    assert re.findall(r"(?m)^- \*\*(\w+)\*\*:", section("The first hour")) == ["Chat", "Admin", "Terminal"]
    said = " ".join(PAGES["README.md"].split())
    assert "Now open **Chat**, start a new session with an agent" in said


def test_yep_anywhere_is_not_said_to_have_a_switch():
    ports = " ".join(section("The ports").split())
    for words in ("**Yep Anywhere can't be turned off**", "a microphone at home", "only over https",
                  "If you close the port, **Chat** still works."):
        assert words in ports, words
    assert "Yep Anywhere can be turned off" not in ports


def test_the_chat_has_one_name_beside_the_tab_too():
    """The link of the admin page and the port that reaches it without Home Assistant are called Chat."""
    first = " ".join(section("The first hour").split())
    assert "**Chat**, at the foot of the sidebar, opens the chat alone, in a new browser tab." in first
    row = "| 3401 | Chat (Yep Anywhere): your agents' sessions in a browser or on a phone, without Home Assistant |"
    assert row in section("The ports")
    config = yaml.safe_load((APP / "config.yaml").read_text(encoding="utf-8"))
    assert config["ports_description"]["3400/tcp"].startswith(
        "Chat (Yep Anywhere), your agents' sessions in a browser or on a phone, without Home Assistant. It is open: ")
    portuguese = yaml.safe_load((APP / "translations" / "pt-BR.yaml").read_text(encoding="utf-8"))
    assert portuguese["network"]["3400/tcp"].startswith(
        "Chat (Yep Anywhere), as sessões dos seus agentes no navegador ou no celular, sem o Home Assistant. Está aberto: ")


def test_it_is_said_that_a_new_install_checks_the_token_and_fills_in_git():
    token = " ".join(section("The GitHub token").split())
    for words in ("you have nothing to fill in there", "the name and email of your account, and their SSH key for Git is added",
                  "**A new install checks the token first.**", "An install that already runs is never stopped for it."):
        assert words in token, words
    assert "fills both in at its first start, from your GitHub token" in " ".join(section("Agents and accounts").split())
    assert "GitHub token is refused or lacks a right" in " ".join(section("Problems").split())


def test_the_token_says_what_it_makes_and_what_its_end_means():
    token = section("The GitHub token")
    for words in ("does not start without it", "private repository", "four steps", "14 days before"):
        assert words in token, words


@pytest.mark.parametrize("name, text", [("README.md", PAGES["README.md"]), ("DOCS", section("The ports"))])
def test_the_open_ports_are_said_plainly(name, text):
    said = " ".join(text.split())
    for words in ("without a password" if name == "README.md" else "they ask for no password", "read your saved keys",
                  "hange anything in your Home Assistant", "8765", "3401", "Network", "estart the app"):
        assert words in said, words


@pytest.mark.parametrize("text", [PAGES["README.md"], section("Agents and accounts")])
def test_remote_control_says_whose_servers_and_who_gets_in(text):
    said = " ".join(text.split())
    for words in ("Remote control", "after you sign an agent in", "maker's own app", "servers",
                  "anybody who can get into your account there", "API key"):
        assert words.lower() in said.lower(), words


def test_what_leaves_the_house_names_remote_control():
    assert "account there can reach them" in " ".join(section("What leaves your house").split())


def test_genieacs_says_what_it_is_for_and_where_it_runs():
    said = " ".join(section("Tools of the agents").split())
    for words in ("TR-069", "only matters if you manage such devices", "runs by itself", "AVX", "not a Raspberry Pi"):
        assert words in said, words


@pytest.mark.parametrize("name", PAGES)
def test_nothing_speaks_of_what_the_app_does_not_have(name):
    """Remote control and GenieACS have no switch, there is no card and no set of tools for programmers."""
    assert not re.search(r"(?i)tools for programmers|card with|one card|has (a|its own) switch|switch (it|remote control) off|"
                         r"turn remote control off", " ".join(PAGES[name].split()))


def test_a_new_install_is_said_to_fit_the_memory():
    said = " ".join(section("Tools of the agents").split())
    for words in ("as many as the machine's memory allows", "left off for the memory's sake", "one click"):
        assert words in said, words


def test_removing_says_what_stays_and_what_goes_with_the_app():
    removing = section("Stopping and removing")
    for words in ("export the key", "deleted with the\n   app", "`my-house` repository", "SSH key", "automations"):
        assert words in removing, words


def test_the_backup_page_is_explained():
    for words in ("Backup and Restore", "recovery code", "Unattended backups", "Download a copy"):
        assert words in section("Backup and Restore"), words


@pytest.mark.parametrize("name", PAGES)
def test_nothing_speaks_of_an_older_add_on(name):
    assert not re.search(r"(?i)claude add-on|old add-on|not there yet", PAGES[name])


@pytest.mark.parametrize("name", ["README.md", "ai_manager/README.md", "ai_manager/DOCS.md"])
def test_no_history_and_no_dashes_as_punctuation(name):
    assert not re.search(r"\b0\.[4-7]\b", PAGES[name])
    prose = re.sub(r"(?s)```.*?```", "", PAGES[name])
    assert not re.search(r"\u2014|\u2013| - ", prose)


def test_the_app_stores_page_is_half_a_page():
    assert len(PAGES["ai_manager/README.md"].splitlines()) <= 36
