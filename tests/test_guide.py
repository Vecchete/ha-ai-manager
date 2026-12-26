"""The public step by step with its pictures, and the page for an AI assistant that helps somebody with the setup."""

import re
import struct

import pytest
import yaml

from conftest import APP, ROOT
from test_boot import aim_boot as BOOT
from test_docs import STEPS, TOKEN_LINK

DOCS_FOLDER = ROOT / "docs"
PICTURES = DOCS_FOLDER / "pictures"
PAGES = {name: (DOCS_FOLDER / name).read_text(encoding="utf-8") for name in ("step-by-step.md", "for-ai-assistants.md")}
GUIDE, ASSISTANT = PAGES["step-by-step.md"], PAGES["for-ai-assistants.md"]
RAW = "https://raw.githubusercontent.com/Vecchete/ha-ai-manager/main/"
PICTURE = re.compile(r"!\[([^\]]*)\]\(pictures/([^)]+)\)")


def anchors(text: str) -> set[str]:
    """The addresses GitHub gives the headings."""
    prose = re.sub(r"(?s)```.*?```", "", text)
    return {re.sub(r"[^\w\- ]", "", title.lower()).replace(" ", "-") for title in re.findall(r"^#+ (.+)$", prose, re.M)}


@pytest.mark.parametrize("name, mark", [("step-by-step.md", "##"), ("for-ai-assistants.md", "###")])
def test_the_nine_steps_stand_in_order_with_what_they_ask_for(name, mark):
    parts = re.split(rf"(?m)^{mark} Step (\d): .+$", PAGES[name])
    numbers, bodies = parts[1::2], parts[2::2]
    assert numbers == [str(number) for number in range(1, len(STEPS) + 1)]
    if name == "step-by-step.md":
        for number, (body, wanted) in enumerate(zip(bodies, STEPS), 1):
            said = " ".join(body.split("\n## ")[0].split())
            for words in wanted:
                # A beginner has never heard of it.
                if words != "needs no SSH":
                    assert words.lower() in said.lower(), (number, words)
            assert "**Done when**: " in body, number


def test_the_app_can_link_to_the_part_about_the_token():
    assert re.search(r"(?m)^### Make the GitHub token$", GUIDE)


def test_every_picture_is_there_is_named_and_says_what_it_shows():
    named = PICTURE.findall(GUIDE)
    assert sorted(path for _alt, path in named) == sorted(path.name for path in PICTURES.iterdir())
    for alt, path in named:
        assert len(alt.split()) >= 8, path


def test_the_pictures_are_small():
    total = 0
    for path in PICTURES.iterdir():
        data = path.read_bytes()
        width = struct.unpack(">I", data[16:20])[0]
        assert data[:8] == b"\x89PNG\r\n\x1a\n" and data[25] == 3, f"{path.name}: a PNG with a palette"
        assert width <= 1000 and len(data) < 150_000, path.name
        total += len(data)
    assert total < 1_600_000


@pytest.mark.parametrize("name", PAGES)
def test_every_link_inside_the_pages_arrives(name):
    for target in re.findall(r"\]\(([^)\s]+)\)", PAGES[name]):
        if "://" in target:
            continue
        file, _, anchor = target.partition("#")
        there = (DOCS_FOLDER / file).resolve() if file else DOCS_FOLDER / name
        assert there.is_file(), target
        if anchor:
            assert anchor in anchors(there.read_text(encoding="utf-8")), target


@pytest.mark.parametrize("text", [GUIDE.split("\n## Step 9:")[1].split("\n## Say hello")[0],
                                  ASSISTANT.split("\n### Step 9:")[1].split("\n## ")[0]], ids=["guide", "assistant"])
def test_the_last_step_says_how_the_computer_gets_in(text):
    for words in ("ssh-keygen -t ed25519", "cat ~/.ssh/id_ed25519.pub", "**SSH key of your computer**", "**Save**",
                  "ssh root@homeassistant.local -p 22222", "`CONFIG`", "authorized_keys", "ha os import"):
        assert words in text, words


def test_the_guide_covers_every_computer_and_the_way_back():
    step = GUIDE.split("\n## Step 9:")[1].split("\n## Say hello")[0]
    for words in ("PowerShell", "Mac", "Linux", "Could not resolve hostname", "Connection refused", "Permission denied",
                  "Command completed successfully.", "**Restart AI Manager?**", "Everything on the stick is deleted",
                  "FAT32 or exFAT", "clear"):
        assert words in step, words


def test_the_assistant_never_asks_for_the_private_key():
    said = " ".join(ASSISTANT.split())
    assert "Never ask for the private key" in said and "make a new pair" in said


def test_the_text_to_paste_leads_to_a_file_that_is_there():
    addresses = re.findall(rf"{re.escape(RAW)}(\S+)", GUIDE)
    assert addresses == ["docs/for-ai-assistants.md"] and (ROOT / addresses[0]).is_file()


@pytest.mark.parametrize("name", PAGES)
def test_the_token_is_made_with_the_link_that_fills_it_in(name):
    assert TOKEN_LINK in PAGES[name]
    assert set(re.findall(r"https://github\.com/settings/tokens/new[^\s)>]*", PAGES[name])) == {TOKEN_LINK}


def test_the_assistant_knows_every_option():
    for option in yaml.safe_load((APP / "config.yaml").read_text(encoding="utf-8"))["schema"]:
        assert f"`{option}`" in ASSISTANT, option


#: Every reason a new install does not start, with the words the pages have for it.
KEY_CASES = {"no key": "key is missing|No AI Manager key", "wrong shape": "not whole|not a whole key",
             "refused": "key does not work|refuses the AI Manager key", "not reached": "GitHub did not answer"}
TOKEN_CASES = {"refused": "does not accept the token|refuses the token", "key in the field": "swapped",
               "classic": "classic token lacks", "fine-grained": "fine-grained token lacks"}


def stops() -> str:
    return ASSISTANT.split("\n## What stops a start\n")[1].split("\n## ")[0]


@pytest.mark.parametrize("name", PAGES)
def test_both_pages_name_every_reason_that_stops_a_start(name):
    said = stops() if name == "for-ai-assistants.md" else GUIDE.split("\n## When it does not start\n")[1]
    assert set(KEY_CASES) == set(BOOT.NO_SERVICE)
    for why, words in (*KEY_CASES.items(), *TOKEN_CASES.items()):
        assert re.search(words, said), why
    assert "Protection mode is on" in said


def test_the_rights_a_message_can_name_are_in_the_page_for_the_assistant():
    assert set(BOOT.RIGHT_NAMES) == {"classic", "fine-grained"}
    for kind, names in BOOT.RIGHT_NAMES.items():
        for right in names:
            assert names[right] in stops(), (kind, right)
            assert BOOT.start_message(None, (kind, (right,)), False)[1]
    for why in ("refused", "key in the field"):
        assert BOOT.start_message("", (why, ()), True)[1]
    for why in KEY_CASES:
        assert BOOT.key_message(why, "aim_short")[1]


def test_the_assistant_page_stays_short_and_complete():
    assert len(ASSISTANT.splitlines()) <= 250
    for words in ("Answer in the language the person writes in", "Never ask for the key, the token or a password",
                  "Never advise to turn Protection mode on", "https://github.com/settings/tokens",
                  "https://github.com/Vecchete/ha-ai-manager/issues"):
        assert words in " ".join(ASSISTANT.split()), words


@pytest.mark.parametrize("name", PAGES)
def test_nothing_of_the_program_that_is_private_is_named(name):
    assert not re.search(r"ai-manager-service|/data/app|(?<![\w/-])ai-manager [a-z]", PAGES[name])


@pytest.mark.parametrize("name", PAGES)
def test_no_history_no_dashes_and_no_exclamation(name):
    prose = re.sub(r"(?s)```.*?```", "", PAGES[name])
    prose = re.sub(r"\]\([^)]*\)|<https?:[^>]*>|`[^`]*`", "", prose)
    assert not re.search(r"(?i)no longer|used to\b|—|–| - |;", prose)
    # Home Assistant's own words may have one.
    assert not re.search(r"(?<!disabled)(?<!desabilitado)!(?!\[)", prose)
