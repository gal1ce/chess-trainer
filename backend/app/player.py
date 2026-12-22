"""Who the player is: name and chess.com accounts (title and photo: people.py, own.py), asked on the first start (Setup) and changed in Settings."""
import re

from . import db, people, tasks

LONGEST = 32


def check_setting(key: str, value) -> None:
    """Refuse what the app could not show or use (raises ValueError)."""
    if key == "player_name" and not (isinstance(value, str) and value == value.strip() and len(value) <= LONGEST and value.isprintable()):
        raise ValueError(f"A name has up to {LONGEST} characters.")
    if key == "accounts" and not (isinstance(value, list) and all(isinstance(a, str) and people.NAME.fullmatch(a.lower()) for a in value)):
        raise ValueError("A chess.com username has only letters, numbers, - and _.")
    if key == "main_account":
        raise ValueError("The main account is the first one of your accounts.")
    if key == "country" and not (isinstance(value, str) and re.fullmatch(r"|none|[A-Z]{2}", value)):
        raise ValueError("A country is a code of two letters.")
    if key in ("setup_done", "claude_on") and not isinstance(value, bool):
        raise ValueError(f"{key} is true or false.")


def accounts_changed(before: list[str]) -> None:
    """The first one is the main account. The games of a new one are fetched right away; another order alone fetches nothing."""
    names = db.get_setting("accounts")
    db.set_setting("main_account", names[0] if names else "")
    if set(names) != set(before):
        tasks.sync_all()
