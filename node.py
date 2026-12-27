import os

from blocks import build_next_block, make_genesis_block, next_validator
from rules import check_name, check_transaction
from storage import FileLock, read_json, write_json
from transactions import ACCOUNT_NOTE, STARTING_VALIDATOR, make_faucet_transaction, make_output, make_transaction
from transactions import sign_transaction
from utxo import add_amounts, build_state, coin_key, find_address, get_coins, pending_keys
from verify import check_chain, error_text
from wallet import add_account, find_private_key

CHAIN_FILE = "chain2.json"


class Rejected(Exception):
    pass


def start_chain(path, wallet_file):
    with FileLock(path):
        if os.path.exists(path):
            return False
        account = add_account(wallet_file, STARTING_VALIDATOR)
        write_json(path, {"blocks": [make_genesis_block(account["address"])], "pending": []})
        return True


def load_chain(path):
    with FileLock(path):
        return read_json(path)


def account_address(state, name):
    address = find_address(state, name)
    if address is None:
        raise Rejected("there is no confirmed account called " + name)
    return address


def wallet_key(wallet_file, address, name):
    private_key = find_private_key(wallet_file, address)
    if private_key is None:
        raise Rejected("this wallet does not have the private key of " + name)
    return private_key


def used_names(data):
    names = list(build_state(data["blocks"])["names"].values())
    for transaction in data["pending"]:
        if transaction["type"] == "faucet":
            names.append(transaction["note"][len(ACCOUNT_NOTE):])
    return names


def create_account(path, wallet_file, name):
    with FileLock(path):
        data = read_json(path)
        problem = check_name(name, used_names(data))
        if problem:
            raise Rejected(problem)
        account = add_account(wallet_file, name)
        transaction = make_faucet_transaction(account["address"], name)
        data["pending"].append(transaction)
        write_json(path, data)
        return transaction


def add_pending(path, data, transaction, sender):
    state = build_state(data["blocks"])
    problem = check_transaction(transaction, state, data["pending"], sender)
    if problem:
        raise Rejected(problem)
    data["pending"].append(transaction)
    write_json(path, data)


def submit_transaction(path, transaction, sender=None):
    with FileLock(path):
        add_pending(path, read_json(path), transaction, sender)


def choose_coins(state, pending, address, amount):
    waiting = pending_keys(pending)
    coins = get_coins(state, address, False)
    available = add_amounts(coins)
    locked = add_amounts(get_coins(state, address, True))
    if amount > available:
        reason = "not enough coins, " + str(amount) + " needed but only " + str(available) + " available"
        if locked > 0:
            reason = reason + " (" + str(locked) + " locked)"
        raise Rejected(reason)
    chosen = []
    total = 0
    for coin in coins:
        if total < amount and coin_key(coin["transaction"], coin["output"]) not in waiting:
            chosen.append(coin)
            total = total + coin["amount"]
    if total < amount:
        raise Rejected("some coins are used by a waiting transaction, create a block first")
    return chosen, total


def send_coins(path, wallet_file, sender_name, receiver_name, amount, note):
    return spend(path, wallet_file, "transfer", sender_name, receiver_name, amount, note)


def stake_coins(path, wallet_file, name, amount):
    return spend(path, wallet_file, "stake", name, name, amount, "Stake")


def spend(path, wallet_file, kind, sender_name, receiver_name, amount, note):
    with FileLock(path):
        data = read_json(path)
        state = build_state(data["blocks"])
        sender = account_address(state, sender_name)
        private_key = wallet_key(wallet_file, sender, sender_name)
        receiver = account_address(state, receiver_name)
        coins = []
        total = 0
        if type(amount) is int and amount > 0:
            coins, total = choose_coins(state, data["pending"], sender, amount)
        outputs = [make_output(receiver, amount, kind == "stake")]
        if coins and total > amount:
            outputs.append(make_output(sender, total - amount))
        transaction = make_transaction(kind, coins, outputs, note)
        sign_transaction(transaction, private_key)
        add_pending(path, data, transaction, sender)
        return transaction


def unstake_coins(path, wallet_file, name, coin):
    with FileLock(path):
        data = read_json(path)
        sender = account_address(build_state(data["blocks"]), name)
        private_key = wallet_key(wallet_file, sender, name)
        transaction = make_transaction("unstake", [coin], [make_output(sender, coin["amount"])], "Unstake")
        sign_transaction(transaction, private_key)
        add_pending(path, data, transaction, sender)
        return transaction


def create_block(path, wallet_file):
    with FileLock(path):
        data = read_json(path)
        error, state = check_chain(data["blocks"])
        if error:
            raise Rejected("the blockchain is not valid. " + error_text(error))
        validator = next_validator(data["blocks"])
        name = state["names"][validator]
        private_key = find_private_key(wallet_file, validator)
        if private_key is None:
            raise Rejected("the selected validator is " + name + ", but this wallet does not have the private key of "
                           + name + ". Create the block in the client that has it")
        block, new_state, dropped = build_next_block(data["blocks"], state, data["pending"], private_key)
        data["blocks"].append(block)
        data["pending"] = []
        write_json(path, data)
        return block, dropped
