from blocks import build_next_block, make_genesis_block
from rsa import generate_keys, public_key_to_text
from transactions import make_faucet_transaction, make_output, make_transaction, sign_transaction
from utxo import build_state, get_coins, get_stakes
from verify import check_chain

STAKES = [["Validator A", 50], ["Validator B", 30], ["Validator C", 20]]


def add_block(blocks, state, pending, keys):
    draft, new_state, dropped = build_next_block(blocks, state, pending, None)
    if dropped:
        raise ValueError("The experiment made a wrong transaction: " + dropped[0][1])
    block, new_state, dropped = build_next_block(blocks, state, pending, keys[draft["validator"]])
    blocks.append(block)
    return new_state


def run_experiment(block_count=100):
    keys = {}
    addresses = []
    for i in range(len(STAKES)):
        public_key, private_key = generate_keys()
        address = public_key_to_text(public_key)
        keys[address] = private_key
        addresses.append(address)

    blocks = [make_genesis_block(addresses[0])]
    state = build_state(blocks)
    faucets = []
    for i in range(1, len(STAKES)):
        faucets.append(make_faucet_transaction(addresses[i], STAKES[i][0]))
    state = add_block(blocks, state, faucets, keys)

    stakes = []
    for i in range(1, len(STAKES)):
        amount = STAKES[i][1]
        coin = None
        for item in get_coins(state, addresses[i], False):
            if item["amount"] == 100:
                coin = item
        outputs = [make_output(addresses[i], amount, True), make_output(addresses[i], 100 - amount)]
        transaction = make_transaction("stake", [coin], outputs, "Stake")
        stakes.append(sign_transaction(transaction, keys[addresses[i]]))
    state = add_block(blocks, state, stakes, keys)

    first = len(blocks)
    for i in range(block_count):
        state = add_block(blocks, state, [], keys)

    error, checked_state = check_chain(blocks)
    locked = get_stakes(checked_state)
    total = sum(locked.values())
    rows = []
    for i in range(len(STAKES)):
        count = 0
        for block in blocks[first:]:
            if block["validator"] == addresses[i]:
                count = count + 1
        stake = locked[addresses[i]]
        rows.append({
            "name": STAKES[i][0],
            "stake": stake,
            "stake_percent": stake * 100 / total,
            "blocks": count,
            "block_percent": count * 100 / block_count,
        })
    return {"blocks": block_count, "rows": rows, "error": error}


def print_experiment(result):
    print("Blocks created after setup: " + str(result["blocks"]))
    print()
    print("Validator     Stake   Stake %   Blocks   Blocks %   Difference")
    for row in result["rows"]:
        difference = row["block_percent"] - row["stake_percent"]
        print(row["name"].ljust(12) + str(row["stake"]).rjust(7) + format(row["stake_percent"], ".1f").rjust(10)
              + str(row["blocks"]).rjust(9) + format(row["block_percent"], ".1f").rjust(11)
              + format(difference, "+.1f").rjust(13))
    print()
    if result["error"]:
        print("The experiment blockchain is NOT valid")
    else:
        print("The experiment blockchain passed full verification")


if __name__ == "__main__":
    print("Proof of Stake experiment")
    print_experiment(run_experiment())
