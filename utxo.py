from transactions import ACCOUNT_NOTE


def empty_state():
    return {"coins": {}, "spent": {}, "names": {}}


def copy_state(state):
    return {
        "coins": dict(state["coins"]),
        "spent": dict(state["spent"]),
        "names": dict(state["names"]),
    }


def coin_key(transaction, output):
    return transaction + ":" + str(output)


def input_key(item):
    return coin_key(item["transaction"], item["output"])


def apply_transaction(state, transaction):
    for item in transaction["inputs"]:
        key = input_key(item)
        del state["coins"][key]
        state["spent"][key] = transaction["id"]
    for i in range(len(transaction["outputs"])):
        output = transaction["outputs"][i]
        state["coins"][coin_key(transaction["id"], i)] = {
            "transaction": transaction["id"],
            "output": i,
            "address": output["address"],
            "amount": output["amount"],
            "locked": output["locked"],
        }
    if transaction["type"] in ["genesis", "faucet"]:
        state["names"][transaction["outputs"][0]["address"]] = transaction["note"][len(ACCOUNT_NOTE):]


def build_state(blocks):
    state = empty_state()
    for block in blocks:
        for transaction in block["transactions"]:
            apply_transaction(state, transaction)
    return state


def get_coins(state, address, locked):
    result = []
    for key in sorted(state["coins"]):
        coin = state["coins"][key]
        if coin["address"] == address and coin["locked"] == locked:
            result.append(coin)
    return result


def add_amounts(coins):
    total = 0
    for coin in coins:
        total = total + coin["amount"]
    return total


def get_balance(state, address):
    available = add_amounts(get_coins(state, address, False))
    locked = add_amounts(get_coins(state, address, True))
    return {"available": available, "locked": locked, "total": available + locked}


def get_stakes(state):
    stakes = {}
    for coin in state["coins"].values():
        if coin["locked"]:
            stakes[coin["address"]] = stakes.get(coin["address"], 0) + coin["amount"]
    return stakes


def total_coins(state):
    return add_amounts(state["coins"].values())


def pending_keys(pending):
    keys = {}
    for transaction in pending:
        for item in transaction["inputs"]:
            keys[input_key(item)] = transaction["id"]
    return keys


def find_address(state, name):
    for address in state["names"]:
        if state["names"][address].lower() == name.strip().lower():
            return address
    return None
