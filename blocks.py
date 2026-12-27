from merkle import merkle_root_synthetic
from rules import check_transaction
from sha256 import sha256_borrowed
from signatures import sign
from stake import select_validator
from transactions import make_genesis_transaction, make_reward_transaction, now_text
from utxo import apply_transaction, build_state, copy_state, get_stakes

ZERO_HASH = "0" * 64


def header_text(block):
    return (str(block["number"]) + "|" + block["time"] + "|" + block["previous_hash"] + "|"
            + block["merkle_root"] + "|" + block["validator"])


def block_hash(block):
    return sha256_borrowed(header_text(block))


def transaction_ids(transactions):
    ids = []
    for transaction in transactions:
        ids.append(transaction["id"])
    return ids


def make_block(number, previous_hash, validator, transactions, private_key):
    block = {
        "number": number,
        "time": now_text(),
        "previous_hash": previous_hash,
        "merkle_root": merkle_root_synthetic(transaction_ids(transactions)),
        "validator": validator,
        "signature": "",
        "transactions": transactions,
    }
    block["hash"] = block_hash(block)
    if private_key is not None:
        block["signature"] = sign(block["hash"], private_key)
    return block


def make_genesis_block(address):
    return make_block(0, ZERO_HASH, address, [make_genesis_transaction(address)], None)


def next_validator(blocks):
    state = build_state(blocks)
    last = blocks[-1]
    return select_validator(get_stakes(state), last["hash"], last["number"] + 1)


def build_next_block(blocks, state, pending, private_key):
    last = blocks[-1]
    number = last["number"] + 1
    validator = select_validator(get_stakes(state), last["hash"], number)
    reward = make_reward_transaction(validator, number)
    transactions = [reward]
    new_state = copy_state(state)
    apply_transaction(new_state, reward)
    dropped = []
    for transaction in pending:
        problem = check_transaction(transaction, new_state, [])
        if problem:
            dropped.append([transaction, problem])
        else:
            transactions.append(transaction)
            apply_transaction(new_state, transaction)
    block = make_block(number, last["hash"], validator, transactions, private_key)
    return block, new_state, dropped
