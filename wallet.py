import os

from rsa import generate_keys, public_key_to_text
from storage import FileLock, read_json, write_json


def wallet_path(client_name):
    safe_name = ""
    for letter in client_name:
        if letter.isalnum() or letter in "-_":
            safe_name = safe_name + letter
    if safe_name == "":
        raise ValueError("The client name needs at least one letter or number")
    return "wallet-" + safe_name + ".json"


def load_wallet(path):
    if not os.path.exists(path):
        return {"accounts": []}
    return read_json(path)


def add_account(path, name):
    public_key, private_key = generate_keys()
    account = {
        "name": name,
        "address": public_key_to_text(public_key),
        "private_key": {"n": format(private_key["n"], "x"), "d": format(private_key["d"], "x")},
    }
    with FileLock(path):
        wallet = load_wallet(path)
        wallet["accounts"].append(account)
        write_json(path, wallet)
    return account


def find_private_key(path, address):
    for account in load_wallet(path)["accounts"]:
        if account["address"] == address:
            saved = account["private_key"]
            return {"n": int(saved["n"], 16), "d": int(saved["d"], 16)}
    return None


def short_address(address):
    number = address.split(".")[-1]
    return number[:8] + "..." + number[-6:]
