from blocks import ZERO_HASH, block_hash, transaction_ids
from merkle import merkle_root_synthetic
from rsa import text_to_public_key
from rules import check_fields, check_genesis, check_reward, check_transaction
from signatures import verify
from stake import select_validator
from transactions import FAUCET_AMOUNT, GENESIS_AMOUNT, REWARD_AMOUNT
from utxo import apply_transaction, empty_state, get_stakes, total_coins


def make_error(number, kind, reason, transaction=None):
    return {"block": number, "transaction": transaction, "type": kind, "reason": reason}


def error_text(error):
    text = "Block " + str(error["block"]) + ": " + error["type"]
    if error["transaction"]:
        text = text + "\n  Transaction: " + error["transaction"]
    return text + "\n  Reason: " + error["reason"]


def check_block_fields(block, number):
    if not isinstance(block, dict):
        return make_error(number, "wrong block", "the block is not an object")
    if type(block.get("number")) is not int:
        return make_error(number, "wrong block number", "the number is missing")
    for field in ["time", "previous_hash", "merkle_root", "validator", "signature", "hash"]:
        if not isinstance(block.get(field), str):
            return make_error(number, "wrong block", "missing or wrong field " + field)
    if not isinstance(block.get("transactions"), list) or len(block["transactions"]) == 0:
        return make_error(number, "wrong block", "there are no transactions")
    for transaction in block["transactions"]:
        problem = check_fields(transaction)
        if problem:
            return make_error(number, "wrong transaction", problem)
    return None


def check_header(block, number, previous_hash):
    if block["number"] != number:
        return make_error(number, "wrong block number", "expected " + str(number) + ", found " + str(block["number"]))
    if block["previous_hash"] != previous_hash:
        return make_error(number, "wrong previous hash", "it does not match the hash of the block before")
    if merkle_root_synthetic(transaction_ids(block["transactions"])) != block["merkle_root"]:
        return make_error(number, "wrong Merkle root", "the list of transactions was changed")
    if block_hash(block) != block["hash"]:
        return make_error(number, "wrong block hash", "the block header was changed")
    return None


def check_validator(block, state):
    number = block["number"]
    if number == 0:
        if block["validator"] != block["transactions"][0]["outputs"][0]["address"]:
            return make_error(0, "wrong validator", "the starting validator must receive the locked coins")
        return None
    selected = select_validator(get_stakes(state), block["previous_hash"], number)
    if block["validator"] != selected:
        found = state["names"].get(block["validator"], "an unknown account")
        return make_error(number, "wrong validator", "expected " + state["names"][selected] + ", found " + found)
    return None


def check_block_transactions(block, state):
    number = block["number"]
    for i in range(len(block["transactions"])):
        transaction = block["transactions"][i]
        if number == 0 and i > 0:
            problem = "the first block can only have the genesis transaction"
        elif number == 0:
            problem = check_genesis(transaction, state)
        elif i == 0:
            problem = check_reward(transaction, block["validator"], number)
        else:
            problem = check_transaction(transaction, state, [])
        if problem:
            return make_error(number, "wrong transaction", problem, transaction["id"])
        apply_transaction(state, transaction)
    return None


def check_block_signature(block):
    if block["number"] == 0:
        if block["signature"] != "":
            return make_error(0, "wrong signature", "the first block has no signature")
        return None
    if not verify(block["hash"], block["signature"], text_to_public_key(block["validator"])):
        return make_error(block["number"], "wrong signature", "the selected validator did not sign this block")
    return None


def check_supply(number, state):
    accounts = len(state["names"]) - 1
    expected = GENESIS_AMOUNT + FAUCET_AMOUNT * accounts + REWARD_AMOUNT * number
    found = total_coins(state)
    if found != expected:
        return make_error(number, "wrong total coins", "expected " + str(expected) + ", found " + str(found))
    return None


def check_block(block, number, previous_hash, state):
    error = check_block_fields(block, number)
    if not error:
        error = check_header(block, number, previous_hash)
    if not error:
        error = check_validator(block, state)
    if not error:
        error = check_block_transactions(block, state)
    if not error:
        error = check_block_signature(block)
    if not error:
        error = check_supply(number, state)
    return error


def check_chain(blocks):
    state = empty_state()
    if not isinstance(blocks, list) or len(blocks) == 0:
        return make_error(0, "wrong block", "there is no genesis block"), state
    previous_hash = ZERO_HASH
    for number in range(len(blocks)):
        error = check_block(blocks[number], number, previous_hash, state)
        if error:
            return error, state
        previous_hash = blocks[number]["hash"]
    return None, state
