import json
import time

from sha256 import sha256_borrowed
from signatures import sign, verify

FAUCET_AMOUNT = 100
REWARD_AMOUNT = 10
GENESIS_AMOUNT = 50
STARTING_VALIDATOR = "Victor"
SYSTEM_TYPES = ["genesis", "faucet", "reward"]
USER_TYPES = ["transfer", "stake", "unstake"]
ACCOUNT_NOTE = "Account: "


def now_text():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def signing_text(transaction):
    inputs = []
    for item in transaction["inputs"]:
        inputs.append([item["transaction"], item["output"]])
    outputs = []
    for item in transaction["outputs"]:
        outputs.append([item["address"], item["amount"], item["locked"]])
    fields = [transaction["type"], inputs, outputs, transaction["note"], transaction["timestamp"]]
    return json.dumps(fields)


def transaction_id(transaction):
    return sha256_borrowed(signing_text(transaction))


def make_output(address, amount, locked=False):
    return {"address": address, "amount": amount, "locked": locked}


def make_transaction(kind, coins, outputs, note):
    inputs = []
    for coin in coins:
        inputs.append({"transaction": coin["transaction"], "output": coin["output"], "signature": ""})
    transaction = {
        "id": "",
        "type": kind,
        "inputs": inputs,
        "outputs": outputs,
        "note": note,
        "timestamp": now_text(),
    }
    transaction["id"] = transaction_id(transaction)
    return transaction


def sign_transaction(transaction, private_key):
    signature = sign(signing_text(transaction), private_key)
    for item in transaction["inputs"]:
        item["signature"] = signature
    return transaction


def signature_is_valid(transaction, signature, public_key):
    return verify(signing_text(transaction), signature, public_key)


def make_genesis_transaction(address):
    return make_transaction("genesis", [], [make_output(address, GENESIS_AMOUNT, True)], ACCOUNT_NOTE + STARTING_VALIDATOR)


def make_faucet_transaction(address, name):
    return make_transaction("faucet", [], [make_output(address, FAUCET_AMOUNT)], ACCOUNT_NOTE + name)


def make_reward_transaction(address, block_number):
    return make_transaction("reward", [], [make_output(address, REWARD_AMOUNT)], "Reward for block " + str(block_number))
