import os
import sys
import tempfile

from attacks import print_attacks, run_attacks
from experiment import print_experiment, run_experiment
from node import CHAIN_FILE, Rejected, create_account, create_block, load_chain, send_coins, stake_coins, start_chain
from utxo import build_state, find_address, get_balance
from verify import check_chain, error_text

FIRST = "wallet-Client1.json"
SECOND = "wallet-Client2.json"


def show_balances():
    state = build_state(load_chain(CHAIN_FILE)["blocks"])
    for address in state["names"]:
        balance = get_balance(state, address)
        print("  " + state["names"][address] + ": " + str(balance["available"]) + " available, "
              + str(balance["locked"]) + " locked")


def expect(name, available, locked):
    state = build_state(load_chain(CHAIN_FILE)["blocks"])
    balance = get_balance(state, find_address(state, name))
    if balance["available"] != available or balance["locked"] != locked:
        sys.exit("Wrong balance of " + name + ": " + str(balance))


def next_block():
    try:
        block, dropped = create_block(CHAIN_FILE, FIRST)
        client = "Client1"
    except Rejected as error:
        print("Client1 rejected: " + str(error))
        block, dropped = create_block(CHAIN_FILE, SECOND)
        client = "Client2"
    names = build_state(load_chain(CHAIN_FILE)["blocks"])["names"]
    print("Block " + str(block["number"]) + " created by " + client + ", validator " + names[block["validator"]])
    return names[block["validator"]]


def try_send(wallet_file, sender, receiver, amount):
    print(sender + " tries to send " + str(amount))
    try:
        send_coins(CHAIN_FILE, wallet_file, sender, receiver, amount, "Too much")
    except Rejected as error:
        print("  Rejected: " + str(error))
        return
    sys.exit("This transfer should be rejected")


def run_demo():
    start_chain(CHAIN_FILE, FIRST)
    print("New blockchain")
    show_balances()
    expect("Victor", 0, 50)

    print("Client1 creates Alice, Client2 creates Bob")
    create_account(CHAIN_FILE, FIRST, "Alice")
    create_account(CHAIN_FILE, SECOND, "Bob")
    next_block()
    show_balances()
    expect("Alice", 100, 0)
    expect("Bob", 100, 0)
    expect("Victor", 10, 50)

    print("Alice sends 30 to Bob")
    send_coins(CHAIN_FILE, FIRST, "Alice", "Bob", 30, "Lunch")
    next_block()
    show_balances()
    expect("Alice", 70, 0)
    expect("Bob", 130, 0)
    expect("Victor", 20, 50)

    try_send(FIRST, "Alice", "Bob", 500)
    print("Bob stakes 50")
    stake_coins(CHAIN_FILE, SECOND, "Bob", 50)
    next_block()
    show_balances()
    expect("Bob", 80, 50)
    try_send(SECOND, "Bob", "Alice", 130)

    print("More blocks until both validators were selected")
    selected = []
    while len(selected) < 5 or "Bob" not in selected or "Victor" not in selected:
        selected.append(next_block())
    show_balances()

    error, state = check_chain(load_chain(CHAIN_FILE)["blocks"])
    if error:
        sys.exit(error_text(error))
    print("Blockchain is valid")
    print()

    results = run_attacks(CHAIN_FILE)
    print_attacks(results)
    for result in results:
        if result["error"] is None:
            sys.exit("An attack was not detected")
    print_experiment(run_experiment())
    print()
    print("Demonstration finished")


if __name__ == "__main__":
    folder = tempfile.mkdtemp(prefix="blockchain-demo-")
    os.chdir(folder)
    print("Demonstration files: " + folder)
    run_demo()
