import sys

from attacks import print_attacks, run_attacks
from blocks import next_validator, transaction_ids
from experiment import print_experiment, run_experiment
from merkle import merkle_proof_synthetic, verify_proof_synthetic
from node import CHAIN_FILE, Rejected, create_account, create_block, load_chain, send_coins, stake_coins
from node import start_chain, unstake_coins
from rsa import text_to_public_key
from signatures import verify
from transactions import ACCOUNT_NOTE, GENESIS_AMOUNT, STARTING_VALIDATOR
from utxo import build_state, find_address, get_balance, get_coins, get_stakes, input_key, total_coins
from verify import check_chain, error_text
from wallet import find_private_key, load_wallet, short_address, wallet_path

VIEW_AUTHOR = "View: virtual assistant"


def load_all():
    data = load_chain(CHAIN_FILE)
    return data, build_state(data["blocks"])


def ask_amount(text):
    value = input(text).strip()
    try:
        return int(value)
    except ValueError:
        try:
            return float(value)
        except ValueError:
            raise Rejected("the amount must be a whole number")


def account_name(state, address):
    return state["names"].get(address, short_address(address))


def show_menu(client_name):
    data, state = load_all()
    print()
    print("=== My Blockchain 2: Proof of Stake ===")
    print("Client: " + client_name + "   file: " + CHAIN_FILE + "   blocks: " + str(len(data["blocks"]))
          + "   waiting: " + str(len(data["pending"])))
    print(" 1. Create account          8. Verify blockchain")
    print(" 2. Show accounts           9. Explore blocks")
    print(" 3. Show balances          10. Search transactions")
    print(" 4. Send coins             11. View wallet")
    print(" 5. Stake coins            12. Proof of Stake experiment")
    print(" 6. Unstake coins          13. Attack demonstrations")
    print(" 7. Create block           14. Exit")
    print(VIEW_AUTHOR)


def screen_create_account(wallet_file):
    name = input("Account name: ").strip()
    transaction = create_account(CHAIN_FILE, wallet_file, name)
    print("Account " + name + " created. Its keys are in " + wallet_file)
    print("Address: " + short_address(transaction["outputs"][0]["address"]))
    print("The faucet transaction of 100 coins is waiting. Create a block to confirm it.")


def screen_accounts():
    data, state = load_all()
    print("Accounts")
    number = 0
    for address in state["names"]:
        number = number + 1
        balance = get_balance(state, address)
        print()
        print(str(number) + ". " + state["names"][address] + "   " + short_address(address))
        print("   Available: " + str(balance["available"]) + "   Locked: " + str(balance["locked"])
              + "   Total: " + str(balance["total"]))
        print("   History:")
        for line in account_history(data, state, address):
            print("     " + line)
    for transaction in data["pending"]:
        if transaction["type"] == "faucet":
            print()
            print("Waiting for a block: " + transaction["note"][len(ACCOUNT_NOTE):])


def account_history(data, state, address):
    owners = coin_owners(data)
    rewards = 0
    lines = []
    for transaction, number in all_transactions(data):
        before = 0
        for item in transaction["inputs"]:
            coin = owners.get(input_key(item))
            if coin and coin["address"] == address:
                before = before + coin["amount"]
        after = 0
        for output in transaction["outputs"]:
            if output["address"] == address:
                after = after + output["amount"]
        if before == 0 and after == 0:
            continue
        if transaction["type"] == "reward" and number is not None:
            rewards = rewards + 1
            continue
        lines.append(place_text(number).ljust(9) + " " + transaction["type"].ljust(8) + " "
                     + format(after - before, "+d").rjust(5) + "  " + transaction["id"][:12] + "  " + transaction["note"])
    if rewards > 0:
        lines.append("Rewards   " + str(rewards) + " blocks, " + format(rewards * 10, "+d") + " coins")
    return lines


def place_text(number):
    if number is None:
        return "Waiting"
    return "Block " + str(number)


def all_transactions(data):
    result = []
    for block in data["blocks"]:
        for transaction in block["transactions"]:
            result.append([transaction, block["number"]])
    for transaction in data["pending"]:
        result.append([transaction, None])
    return result


def coin_owners(data):
    owners = {}
    for transaction, number in all_transactions(data):
        for i in range(len(transaction["outputs"])):
            owners[transaction["id"] + ":" + str(i)] = transaction["outputs"][i]
    return owners


def screen_balances():
    data, state = load_all()
    print("Account".ljust(21) + "Address".ljust(20) + "Available".rjust(10) + "Locked".rjust(8) + "Total".rjust(8))
    for address in state["names"]:
        balance = get_balance(state, address)
        print(state["names"][address].ljust(21) + short_address(address).ljust(20) + str(balance["available"]).rjust(10)
              + str(balance["locked"]).rjust(8) + str(balance["total"]).rjust(8))
    print("All coins in the system: " + str(total_coins(state)))


def screen_send(wallet_file):
    sender = input("From account: ").strip()
    receiver = input("To account: ").strip()
    amount = ask_amount("Amount: ")
    note = input("Note: ").strip()
    transaction = send_coins(CHAIN_FILE, wallet_file, sender, receiver, amount, note)
    print("Transfer added to the waiting list.")
    print("Transaction ID: " + transaction["id"])


def screen_stake(wallet_file):
    name = input("Account: ").strip()
    amount = ask_amount("Amount to lock: ")
    transaction = stake_coins(CHAIN_FILE, wallet_file, name, amount)
    print("Stake added to the waiting list.")
    print("Transaction ID: " + transaction["id"])


def screen_unstake(wallet_file):
    data, state = load_all()
    name = input("Account: ").strip()
    address = find_address(state, name)
    if address is None:
        raise Rejected("there is no confirmed account called " + name)
    coins = get_coins(state, address, True)
    if len(coins) == 0:
        raise Rejected(name + " has no locked coins")
    for i in range(len(coins)):
        print("  " + str(i + 1) + ". " + str(coins[i]["amount"]) + " locked coins, transaction "
              + coins[i]["transaction"][:12])
    choice = input("Which stake: ").strip()
    if not choice.isdecimal() or int(choice) < 1 or int(choice) > len(coins):
        raise Rejected("there is no stake with this number")
    transaction = unstake_coins(CHAIN_FILE, wallet_file, name, coins[int(choice) - 1])
    print("Unstake added to the waiting list.")
    print("Transaction ID: " + transaction["id"])


def screen_create_block(wallet_file):
    block, dropped = create_block(CHAIN_FILE, wallet_file)
    data, state = load_all()
    print("Block " + str(block["number"]) + " created")
    print("Validator:    " + account_name(state, block["validator"]) + " (reward 10 coins)")
    print("Transactions: " + str(len(block["transactions"])))
    print("Block hash:   " + block["hash"])
    print("Signature:    " + block["signature"][:32] + "...")
    for transaction, problem in dropped:
        print("Removed from the waiting list: " + transaction["id"][:12] + ", " + problem)


def screen_verify():
    data = load_chain(CHAIN_FILE)
    error, state = check_chain(data["blocks"])
    if error:
        print("Blockchain is NOT valid")
        print(error_text(error))
        return
    accounts = len(state["names"]) - 1
    after = len(data["blocks"]) - 1
    print("Blockchain is valid")
    print("Checked blocks: " + str(len(data["blocks"])) + ", from the first block with an empty coin list")
    print("Total coins: " + str(GENESIS_AMOUNT) + " + 100 x " + str(accounts) + " accounts + 10 x " + str(after)
          + " blocks = " + str(total_coins(state)))


def signature_status(block):
    if block["number"] == 0:
        return "not needed for the first block"
    try:
        if verify(block["hash"], block["signature"], text_to_public_key(block["validator"])):
            return "valid"
    except ValueError:
        pass
    return "NOT valid"


def screen_blocks():
    data, state = load_all()
    last = len(data["blocks"]) - 1
    choice = input("Block number from 0 to " + str(last) + ", or Enter for the list: ").strip()
    if choice == "":
        for block in data["blocks"]:
            print("Block " + str(block["number"]).ljust(5) + block["time"] + "   " + account_name(state, block["validator"]).ljust(12)
                  + str(len(block["transactions"])) + " transactions   " + block["hash"][:16])
        return
    if not choice.isdecimal() or int(choice) > last:
        raise Rejected("there is no block with this number")
    block = data["blocks"][int(choice)]
    print("Block " + str(block["number"]))
    print("  Time:          " + block["time"])
    print("  Hash:          " + block["hash"])
    print("  Previous hash: " + block["previous_hash"])
    print("  Merkle root:   " + block["merkle_root"])
    print("  Validator:     " + account_name(state, block["validator"]) + " (" + short_address(block["validator"]) + ")")
    print("  Signature:     " + signature_status(block))
    print("  Transactions:")
    owners = coin_owners(data)
    for transaction in block["transactions"]:
        print("    " + transaction["type"].ljust(8) + "  " + transaction["id"])
        print("              " + movement_text(transaction, state, owners))


def sender_name(transaction, state, owners):
    if len(transaction["inputs"]) == 0:
        return "system"
    coin = owners.get(input_key(transaction["inputs"][0]))
    if coin is None:
        return "unknown"
    return account_name(state, coin["address"])


def movement_text(transaction, state, owners):
    parts = []
    for output in transaction["outputs"]:
        text = str(output["amount"]) + " to " + account_name(state, output["address"])
        if output["locked"]:
            text = text + " (locked)"
        parts.append(text)
    return sender_name(transaction, state, owners) + ": " + ", ".join(parts)


def screen_transactions():
    data, state = load_all()
    owners = coin_owners(data)
    text = input("Transaction ID or its beginning, or Enter for the list: ").strip().lower()
    found = []
    for transaction, number in all_transactions(data):
        if transaction["id"].startswith(text):
            found.append([transaction, number])
    if text == "":
        for transaction, number in found:
            if transaction["type"] != "reward":
                print(place_text(number).ljust(10) + transaction["type"].ljust(9) + transaction["id"][:16] + "  "
                      + movement_text(transaction, state, owners))
        print("Reward transactions are not in this list. Open a block to see them.")
        return
    if len(found) == 0:
        raise Rejected("there is no transaction with this ID")
    if len(found) > 1:
        raise Rejected(str(len(found)) + " transactions start like this, write more of the ID")
    show_transaction(found[0][0], found[0][1], data, state, owners)


def show_transaction(transaction, number, data, state, owners):
    print("Transaction " + transaction["id"])
    print("  Type:     " + transaction["type"])
    print("  Time:     " + transaction["timestamp"])
    print("  Note:     " + transaction["note"])
    print("  Sender:   " + sender_name(transaction, state, owners))
    print("  Inputs:")
    if len(transaction["inputs"]) == 0:
        print("    none, the system created these coins")
    for item in transaction["inputs"]:
        coin = owners.get(input_key(item))
        amount = "unknown"
        if coin:
            amount = str(coin["amount"])
        print("    " + amount + " coins from " + item["transaction"][:16] + ", output " + str(item["output"]))
    print("  Outputs:")
    for i in range(len(transaction["outputs"])):
        output = transaction["outputs"][i]
        lock = "available"
        if output["locked"]:
            lock = "locked"
        print("    " + str(i) + ": " + str(output["amount"]) + " coins to " + account_name(state, output["address"]) + ", " + lock)
    if number is None:
        print("  Block:    none yet")
        print("  Status:   Waiting")
        return
    print("  Block:    " + str(number))
    print("  Status:   Confirmed")
    block = data["blocks"][number]
    ids = transaction_ids(block["transactions"])
    proof = merkle_proof_synthetic(ids, ids.index(transaction["id"]))
    if verify_proof_synthetic(transaction["id"], proof, block["merkle_root"]):
        print("  Merkle proof: valid, " + str(len(proof)) + " steps")
    else:
        print("  Merkle proof: NOT valid")


def screen_wallet(wallet_file):
    data, state = load_all()
    print("Wallet file: " + wallet_file)
    accounts = load_wallet(wallet_file)["accounts"]
    if len(accounts) == 0:
        print("This wallet has no accounts yet.")
    for account in accounts:
        status = "not on this blockchain, or still waiting"
        if account["address"] in state["names"]:
            balance = get_balance(state, account["address"])
            status = "available " + str(balance["available"]) + ", locked " + str(balance["locked"])
        print("  " + account["name"] + "   " + short_address(account["address"]) + "   " + status)
    print("Private keys stay in this file and are never shown.")
    print()
    stakes = get_stakes(state)
    total = sum(stakes.values())
    print("Validators:")
    for address in sorted(stakes):
        print("  " + account_name(state, address) + ": " + str(stakes[address]) + " locked, "
              + format(stakes[address] * 100 / total, ".1f") + "%")
    validator = next_validator(data["blocks"])
    here = "this wallet can create the block"
    if find_private_key(wallet_file, validator) is None:
        here = "another client must create the block"
    print("Next validator: " + account_name(state, validator) + ", " + here)


def screen_experiment():
    print("Creating 100 signed blocks...")
    print_experiment(run_experiment())


def screen_attacks():
    print_attacks(run_attacks(CHAIN_FILE))
    print("Only the copies were changed. The original file was not touched.")


def run_screen(choice, wallet_file):
    if choice == "1":
        screen_create_account(wallet_file)
    elif choice == "2":
        screen_accounts()
    elif choice == "3":
        screen_balances()
    elif choice == "4":
        screen_send(wallet_file)
    elif choice == "5":
        screen_stake(wallet_file)
    elif choice == "6":
        screen_unstake(wallet_file)
    elif choice == "7":
        screen_create_block(wallet_file)
    elif choice == "8":
        screen_verify()
    elif choice == "9":
        screen_blocks()
    elif choice == "10":
        screen_transactions()
    elif choice == "11":
        screen_wallet(wallet_file)
    elif choice == "12":
        screen_experiment()
    elif choice == "13":
        screen_attacks()
    else:
        print("Unknown command.")


def main():
    if len(sys.argv) > 1:
        client_name = sys.argv[1].strip()
    else:
        client_name = input("Client name: ").strip()
    wallet_file = wallet_path(client_name)
    if start_chain(CHAIN_FILE, wallet_file):
        print("New blockchain created. The key of " + STARTING_VALIDATOR + " is in " + wallet_file)

    while True:
        show_menu(client_name)
        choice = input("> ").strip()
        if choice in ["14", "0"]:
            break
        print()
        try:
            run_screen(choice, wallet_file)
        except Rejected as error:
            print("Rejected: " + str(error) + ".")
        except (ValueError, KeyError, IndexError, TypeError, AttributeError) as error:
            print("This action failed: " + str(error))
        print(VIEW_AUTHOR)


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        print()
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError) as error:
        sys.exit("Check " + CHAIN_FILE + " before restarting. " + str(error))
