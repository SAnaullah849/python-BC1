from rsa import text_to_public_key
from transactions import ACCOUNT_NOTE, FAUCET_AMOUNT, GENESIS_AMOUNT, REWARD_AMOUNT, STARTING_VALIDATOR
from transactions import SYSTEM_TYPES, USER_TYPES, signature_is_valid, transaction_id
from utxo import get_stakes, input_key, pending_keys


def check_name(name, names):
    if name.strip() != name or name == "":
        return "the account name is empty or has extra spaces"
    if len(name) > 20 or not name.isprintable():
        return "the account name must be at most 20 normal characters"
    for old_name in names:
        if old_name.lower() == name.lower():
            return "the account name " + name + " is already used"
    return None


def check_fields(transaction):
    if not isinstance(transaction, dict):
        return "the transaction is not an object"
    for field in ["id", "type", "note", "timestamp"]:
        if not isinstance(transaction.get(field), str):
            return "missing or wrong field " + field
    if transaction["type"] not in SYSTEM_TYPES + USER_TYPES:
        return "unknown transaction type"
    if not isinstance(transaction.get("inputs"), list) or not isinstance(transaction.get("outputs"), list):
        return "inputs and outputs must be lists"
    for item in transaction["inputs"]:
        if not isinstance(item, dict) or not isinstance(item.get("transaction"), str):
            return "wrong input"
        if type(item.get("output")) is not int or not isinstance(item.get("signature"), str):
            return "wrong input"
    if len(transaction["outputs"]) == 0:
        return "there are no outputs"
    for item in transaction["outputs"]:
        if not isinstance(item, dict) or not isinstance(item.get("address"), str):
            return "wrong output"
        if type(item.get("locked")) is not bool or "amount" not in item:
            return "wrong output"
    return None


def check_amount(amount):
    if type(amount) is not int:
        return "the amount must be a whole number"
    if amount == 0:
        return "the amount cannot be zero"
    if amount < 0:
        return "the amount cannot be negative"
    return None


def check_common(transaction):
    problem = check_fields(transaction)
    if problem:
        return problem
    for output in transaction["outputs"]:
        problem = check_amount(output["amount"])
        if problem:
            return problem
    if transaction_id(transaction) != transaction["id"]:
        return "wrong transaction ID, the contents were changed"
    return None


def check_inputs(transaction, state, pending):
    if len(transaction["inputs"]) == 0:
        return "there are no inputs"
    waiting = pending_keys(pending)
    used = []
    for item in transaction["inputs"]:
        key = input_key(item)
        if key in used:
            return "the same input is used twice in one transaction"
        used.append(key)
        if key in state["spent"]:
            return "double spending, an input was already spent"
        if key not in state["coins"]:
            return "an input does not exist"
        if key in waiting:
            return "an input is already used by a waiting transaction"
    return None


def check_owner(transaction, state, sender):
    if sender is None:
        sender = state["coins"][input_key(transaction["inputs"][0])]["address"]
    for item in transaction["inputs"]:
        if state["coins"][input_key(item)]["address"] != sender:
            return "an input does not belong to the sender"
    public_key = text_to_public_key(sender)
    for item in transaction["inputs"]:
        if not signature_is_valid(transaction, item["signature"], public_key):
            return "wrong transaction signature"
    return None


def check_locks(transaction, state, pending):
    sender = state["coins"][input_key(transaction["inputs"][0])]["address"]
    kind = transaction["type"]
    for item in transaction["inputs"]:
        locked = state["coins"][input_key(item)]["locked"]
        if kind == "unstake" and not locked:
            return "unstake can only use locked coins"
        if kind != "unstake" and locked:
            return "a " + kind + " cannot spend locked coins"
    locked_outputs = 0
    for output in transaction["outputs"]:
        if output["address"] not in state["names"]:
            return "the receiver has no confirmed account"
        if kind != "transfer" and output["address"] != sender:
            return "a " + kind + " can only return coins to the sender"
        if output["locked"]:
            locked_outputs = locked_outputs + 1
    if kind == "stake" and locked_outputs == 0:
        return "a stake must lock some coins"
    if kind != "stake" and locked_outputs > 0:
        return "a " + kind + " cannot create locked coins"
    if kind == "unstake":
        return check_last_stake(transaction, state, pending)
    return None


def check_last_stake(transaction, state, pending):
    locked = sum(get_stakes(state).values())
    for other in pending + [transaction]:
        if other["type"] == "unstake":
            for item in other["inputs"]:
                coin = state["coins"].get(input_key(item))
                if coin is not None:
                    locked = locked - coin["amount"]
    if locked <= 0:
        return "the system would have no locked coins left"
    return None


def check_sum(transaction, state):
    incoming = 0
    for item in transaction["inputs"]:
        incoming = incoming + state["coins"][input_key(item)]["amount"]
    outgoing = 0
    for output in transaction["outputs"]:
        outgoing = outgoing + output["amount"]
    if incoming != outgoing:
        return "inputs give " + str(incoming) + " coins but outputs give " + str(outgoing)
    return None


def check_user_transaction(transaction, state, pending, sender=None):
    problem = check_common(transaction)
    if problem:
        return problem
    if transaction["type"] not in USER_TYPES:
        return "this transaction type is created by the system"
    problem = check_inputs(transaction, state, pending)
    if problem:
        return problem
    problem = check_owner(transaction, state, sender)
    if problem:
        return problem
    problem = check_locks(transaction, state, pending)
    if problem:
        return problem
    return check_sum(transaction, state)


def check_system_transaction(transaction, kind, amount, locked):
    problem = check_common(transaction)
    if problem:
        return problem
    if transaction["type"] != kind:
        return "expected a " + kind + " transaction"
    if len(transaction["inputs"]) != 0:
        return "a " + kind + " transaction cannot have inputs"
    if len(transaction["outputs"]) != 1:
        return "a " + kind + " transaction must have one output"
    if transaction["outputs"][0]["amount"] != amount or transaction["outputs"][0]["locked"] != locked:
        return "a " + kind + " transaction must give exactly " + str(amount) + " coins"
    return None


def check_new_account(transaction, state):
    address = transaction["outputs"][0]["address"]
    try:
        text_to_public_key(address)
    except ValueError:
        return "the account address is not a public key"
    if address in state["names"]:
        if state["names"][address] == STARTING_VALIDATOR:
            return "the starting validator cannot use the faucet"
        return "this account already used the faucet"
    if not transaction["note"].startswith(ACCOUNT_NOTE):
        return "the account name is missing"
    return check_name(transaction["note"][len(ACCOUNT_NOTE):], state["names"].values())


def check_genesis(transaction, state):
    problem = check_system_transaction(transaction, "genesis", GENESIS_AMOUNT, True)
    if problem:
        return problem
    if transaction["note"] != ACCOUNT_NOTE + STARTING_VALIDATOR:
        return "the starting validator must be " + STARTING_VALIDATOR
    return check_new_account(transaction, state)


def check_faucet(transaction, state):
    problem = check_system_transaction(transaction, "faucet", FAUCET_AMOUNT, False)
    if problem:
        return problem
    return check_new_account(transaction, state)


def check_reward(transaction, validator, block_number):
    problem = check_system_transaction(transaction, "reward", REWARD_AMOUNT, False)
    if problem:
        return problem
    if transaction["outputs"][0]["address"] != validator:
        return "the reward must go to the validator of the block"
    if transaction["note"] != "Reward for block " + str(block_number):
        return "the reward note has a wrong block number"
    return None


def check_transaction(transaction, state, pending, sender=None):
    problem = check_fields(transaction)
    if problem:
        return problem
    if transaction["type"] == "faucet":
        return check_faucet(transaction, state)
    return check_user_transaction(transaction, state, pending, sender)
