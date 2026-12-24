"""What people read: the README, the documentation, the app store's page and the changelog."""

import re

import pytest
import yaml

from conftest import APP, ROOT

PAGES = {name: (ROOT / name).read_text(encoding="utf-8")
         for name in ("README.md", "ai_manager/README.md", "ai_manager/DOCS.md", "ai_manager/CHANGELOG.md")}
DOCS = PAGES["ai_manager/DOCS.md"]
TOKEN_LINK = "https://github.com/settings/tokens/new?description=AI%20Manager&scopes=repo,read:org,admin:public_key"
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
    """The link fills them in. It stands on every page that asks for the token."""
    texts = [PAGES["README.md"], DOCS]
    for language in ("en", "pt-BR"):
        translations = yaml.safe_load((APP / "translations" / f"{language}.yaml").read_text(encoding="utf-8"))
        texts.append(translations["configuration"]["github_token"]["description"])
    for text in texts:
        assert TOKEN_LINK in text
        for words in ("my-house", "repo", "read:org", "admin:public_key"):
            assert words in text, words
        assert "`workflow`" not in text and ",workflow" not in text


#: What only a person can do, in the order that needs no second start. An installation without one of them is not like
#: the others, so the pages ask for all.
STEPS = [("https://github.com/Vecchete/ha-ai-manager",), ("Install **AI Manager**",),
         ("GitHub token", "**Configuration** tab", "**Save**"),
         ("**Info** tab", "**Protection mode** off", "operating system", "needs no SSH"),
         ("**Auto update** and **Show in sidebar** on",), ("Press **Start**", "**Open Web UI**"),
         ("**Agent**", "add an account"),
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


def test_the_way_with_an_ssh_key_is_complete():
    """The words of Home Assistant 2026.12's screens and of its operating system, followed on a real machine."""
    root = section("Root access: the system's shell")
    assert root.index("**Protection mode** off") < root.index("### With an SSH key instead"), "the easier way comes first"
    said = " ".join(root.split("### With an SSH key instead")[1].split())
    for words in ("**Copy key** under **SSH key**", "**Make key** first", "`CONFIG`, in capitals", "`authorized_keys`",
                  "replaces every key", "**More options** and **Reboot system**", "`ha os import`", "port 22222",
                  "Take the stick out", "To take it back", "has no `authorized_keys`"):
        assert words in said, words


@pytest.mark.parametrize("name", ["README.md", "ai_manager/README.md", "ai_manager/DOCS.md"])
def test_a_link_to_a_chapter_finds_it(name):
    """GitHub makes the address of a heading from its words: lower case, no punctuation, dashes for spaces."""
    there = {re.sub(r"[^\w\- ]", "", title.lower()).replace(" ", "-") for title in re.findall(r"^#+ (.+)$", DOCS, re.M)}
    for anchor in re.findall(r"\]\([^)\s]*DOCS\.md#([^)]+)\)", PAGES[name]):
        assert anchor in there, anchor


def test_the_token_says_what_it_makes_and_what_its_end_means():
    token = section("The GitHub token")
    for words in ("does not start without it", "private repository", "four steps", "14 days before"):
        assert words in token, words


@pytest.mark.parametrize("name, text", [("README.md", PAGES["README.md"]), ("DOCS", section("The ports"))])
def test_the_open_ports_are_said_plainly(name, text):
    said = " ".join(text.split())
    for words in ("without a password" if name == "README.md" else "neither asks for a password", "read your saved keys",
                  "change anything in your Home Assistant", "8765", "3401", "Network", "restart the app"):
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
    assert len(PAGES["ai_manager/README.md"].splitlines()) <= 30
