import copy
import os

from blocks import block_hash, transaction_ids
from merkle import merkle_root_synthetic
from node import load_chain
from storage import read_json, write_json
from transactions import USER_TYPES
from verify import check_chain, error_text

ATTACK_FOLDER = "attacks"


def find_user_transaction(blocks):
    for block in blocks:
        for transaction in block["transactions"]:
            if transaction["type"] in USER_TYPES:
                return block, transaction
    return None, None


def repair_header(block):
    block["merkle_root"] = merkle_root_synthetic(transaction_ids(block["transactions"]))
    block["hash"] = block_hash(block)


def change_amount(blocks):
    block, transaction = find_user_transaction(blocks)
    transaction["outputs"][0]["amount"] = transaction["outputs"][0]["amount"] + 1000


def double_spend(blocks):
    block, transaction = find_user_transaction(blocks)
    last = blocks[-1]
    last["transactions"].append(copy.deepcopy(transaction))
    repair_header(last)


def forge_signature(blocks):
    block, transaction = find_user_transaction(blocks)
    signature = transaction["inputs"][0]["signature"]
    transaction["inputs"][0]["signature"] = format(int(signature, 16) ^ 1, "x")


def change_validator(blocks):
    last = blocks[-1]
    for block in blocks:
        for transaction in block["transactions"]:
            for output in transaction["outputs"]:
                if output["address"] != last["validator"]:
                    last["validator"] = output["address"]
                    repair_header(last)
                    return


ATTACKS = [
    ["Changed amount", "changed-amount.json", change_amount],
    ["Double spending", "double-spending.json", double_spend],
    ["Forged signature", "forged-signature.json", forge_signature],
    ["Wrong validator", "wrong-validator.json", change_validator],
]


def run_attacks(path, folder=ATTACK_FOLDER):
    original = load_chain(path)
    if find_user_transaction(original["blocks"])[1] is None:
        raise ValueError("Confirm at least one transfer or stake before running the attacks")
    if check_chain(original["blocks"])[0]:
        raise ValueError("The original blockchain is not valid, so the attacks would prove nothing")
    os.makedirs(folder, exist_ok=True)
    results = []
    for name, file_name, change in ATTACKS:
        data = copy.deepcopy(original)
        change(data["blocks"])
        copy_path = os.path.join(folder, file_name)
        write_json(copy_path, data)
        error, state = check_chain(read_json(copy_path)["blocks"])
        results.append({"name": name, "file": copy_path, "error": error})
    return results


def print_attacks(results):
    for i in range(len(results)):
        result = results[i]
        print("Attack " + str(i + 1) + ": " + result["name"])
        print("Copy: " + result["file"])
        if result["error"]:
            print("DETECTED. " + error_text(result["error"]))
        else:
            print("NOT DETECTED")
        print()
