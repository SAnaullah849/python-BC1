import os
import unittest

from helpers import ChainCase, Rejected
from node import create_account, create_block, submit_transaction, unstake_coins
from rsa import generate_keys, public_key_to_text
from storage import read_json
from transactions import make_faucet_transaction, make_output, make_transaction, sign_transaction, transaction_id
from utxo import get_coins
from wallet import add_account, find_private_key, load_wallet, wallet_path


class AccountTests(ChainCase):
    def test_faucet_and_balances(self):
        create_account(self.path, self.wallet, "Alice")
        self.assertIsNone(self.address("Alice"))
        self.block()
        self.assertEqual(self.balance("Alice"), (100, 0))
        self.assertEqual(self.balance("Victor"), (10, 50))

    def test_unique_addresses_and_many_accounts(self):
        self.add_people()
        accounts = load_wallet(self.wallet)["accounts"]
        self.assertEqual([account["name"] for account in accounts], ["Victor", "Alice", "Bob"])
        self.assertEqual(len(set(account["address"] for account in accounts)), 3)

    def test_private_key_is_saved(self):
        account = add_account(self.other_wallet, "Test")
        key = find_private_key(self.other_wallet, account["address"])
        self.assertEqual(format(key["d"], "x"), account["private_key"]["d"])
        self.assertIsNone(find_private_key(self.wallet, account["address"]))

    def test_private_keys_are_not_in_chain_file(self):
        self.add_people()
        self.send("Alice", "Bob", 5)
        with open(self.path, encoding="utf-8") as file:
            text = file.read()
        for account in load_wallet(self.wallet)["accounts"]:
            self.assertNotIn(account["private_key"]["d"], text)
        self.assertNotIn("private", text)

    def test_names(self):
        create_account(self.path, self.wallet, "Alice")
        self.rejected("already used", create_account, self.path, self.wallet, "alice")
        self.rejected("already used", create_account, self.path, self.wallet, "Victor")
        self.rejected("empty", create_account, self.path, self.wallet, "")
        self.rejected("at most 20", create_account, self.path, self.wallet, "a" * 21)

    def test_wallet_file_name_is_safe(self):
        self.assertEqual(wallet_path("../../Client 1"), "wallet-Client1.json")
        with self.assertRaises(ValueError):
            wallet_path("../")


class TransactionTests(ChainCase):
    def setUp(self):
        super().setUp()
        self.add_people()

    def make(self, kind, coins, outputs, signer="Alice"):
        return sign_transaction(make_transaction(kind, coins, outputs, "test"), self.key(signer))

    def reject(self, text, transaction, sender=None):
        self.rejected(text, submit_transaction, self.path, transaction, sender)
        self.assertEqual(self.data()["pending"], [])

    def test_transfer(self):
        transaction = self.send("Alice", "Bob", 30)
        self.assertEqual(self.data()["pending"][0]["id"], transaction["id"])
        self.assertEqual(self.balance("Alice"), (100, 0))
        self.block()
        self.assertEqual(self.data()["pending"], [])
        self.assertEqual(self.balance("Alice"), (70, 0))
        self.assertEqual(self.balance("Bob"), (130, 0))
        self.assertEqual(self.balance("Victor"), (20, 50))

    def test_id_does_not_use_signature(self):
        transaction = self.make("transfer", [self.coin("Alice")], [make_output(self.address("Bob"), 100)])
        transaction["inputs"][0]["signature"] = "1"
        self.assertEqual(transaction_id(transaction), transaction["id"])

    def test_missing_input(self):
        coin = dict(self.coin("Alice"), transaction="ab" * 32)
        self.reject("does not exist", self.make("transfer", [coin], [make_output(self.address("Bob"), 100)]))

    def test_no_inputs(self):
        self.reject("no inputs", self.make("transfer", [], [make_output(self.address("Bob"), 100)]))

    def test_spent_input(self):
        coin = self.coin("Alice")
        self.send("Alice", "Bob", 30)
        self.block()
        self.reject("already spent", self.make("transfer", [coin], [make_output(self.address("Bob"), 100)]))

    def test_same_input_twice(self):
        coin = self.coin("Alice")
        self.reject("used twice", self.make("transfer", [coin, coin], [make_output(self.address("Bob"), 200)]))

    def test_input_in_waiting_transaction(self):
        coin = self.coin("Alice")
        self.send("Alice", "Bob", 30)
        second = self.make("transfer", [coin], [make_output(self.address("Bob"), 100)])
        self.rejected("waiting transaction", submit_transaction, self.path, second)
        self.rejected("create a block first", self.send, "Alice", "Bob", 5)
        self.assertEqual(len(self.data()["pending"]), 1)

    def test_wrong_owner(self):
        transaction = self.make("transfer", [self.coin("Bob")], [make_output(self.address("Alice"), 100)])
        self.reject("does not belong", transaction, self.address("Alice"))
        self.reject("wrong transaction signature", transaction)
        mixed = self.make("transfer", [self.coin("Alice"), self.coin("Bob")], [make_output(self.address("Alice"), 200)])
        self.reject("does not belong", mixed)

    def test_wrong_signature(self):
        transaction = self.make("transfer", [self.coin("Alice")], [make_output(self.address("Bob"), 100)])
        transaction["inputs"][0]["signature"] = "123"
        self.reject("wrong transaction signature", transaction)

    def test_changed_receiver(self):
        transaction = self.make("transfer", [self.coin("Alice")], [make_output(self.address("Bob"), 100)])
        transaction["outputs"][0]["address"] = self.address("Victor")
        self.reject("wrong transaction ID", transaction)
        transaction["id"] = transaction_id(transaction)
        self.reject("wrong transaction signature", transaction)

    def test_amounts(self):
        cases = [[0, "zero"], [-5, "negative"], [1.5, "whole number"], [True, "whole number"], ["5", "whole number"]]
        for amount, text in cases:
            transaction = self.make("transfer", [self.coin("Alice")], [make_output(self.address("Bob"), amount)])
            self.reject(text, transaction)
        for amount, text in cases[:3]:
            self.rejected(text, self.send, "Alice", "Bob", amount)

    def test_unequal_sums(self):
        for amount in [99, 101]:
            transaction = self.make("transfer", [self.coin("Alice")], [make_output(self.address("Bob"), amount)])
            self.reject("inputs give 100", transaction)

    def test_too_much(self):
        self.rejected("500 needed but only 100 available", self.send, "Alice", "Bob", 500)

    def test_unknown_receiver(self):
        address = public_key_to_text(generate_keys()[0])
        self.reject("no confirmed account", self.make("transfer", [self.coin("Alice")], [make_output(address, 100)]))
        self.rejected("no confirmed account", self.send, "Alice", "Nobody", 5)

    def test_missing_wallet_key(self):
        create_account(self.path, self.other_wallet, "Carol")
        self.block()
        self.rejected("private key of Carol", self.send, "Carol", "Bob", 5)

    def test_user_cannot_send_system_transactions(self):
        reward = make_transaction("reward", [], [make_output(self.address("Alice"), 10)], "Reward for block 2")
        self.reject("created by the system", reward)

    def test_second_faucet(self):
        self.reject("already used the faucet", make_faucet_transaction(self.address("Alice"), "Alice2"))
        self.reject("starting validator cannot", make_faucet_transaction(self.address("Victor"), "Victor2"))

    def test_broken_transactions(self):
        for broken in [None, {}, {"id": 5}, {"id": "", "type": "gift", "note": "", "timestamp": ""}]:
            self.rejected("", submit_transaction, self.path, broken)


class StakeTransactionTests(ChainCase):
    def setUp(self):
        super().setUp()
        self.add_people()

    def test_stake_and_unstake(self):
        self.stake("Bob", 40)
        self.block()
        self.assertEqual(self.balance("Bob"), (60, 40))
        unstake_coins(self.path, self.wallet, "Bob", self.coin("Bob", True))
        self.block()
        rewards = self.balance("Bob")[0] - 100
        self.assertIn(rewards, [0, 10])
        self.assertEqual(self.balance("Bob")[1], 0)

    def test_locked_coins_cannot_be_spent(self):
        self.stake("Bob", 50)
        self.block()
        self.rejected("50 available (50 locked)", self.send, "Bob", "Alice", 100)
        coin = self.coin("Bob", True)
        transfer = make_transaction("transfer", [coin], [make_output(self.address("Alice"), 50)], "")
        self.rejected("transfer cannot spend locked", submit_transaction, self.path,
                      sign_transaction(transfer, self.key("Bob")))
        stake = make_transaction("stake", [coin], [make_output(self.address("Bob"), 50, True)], "")
        self.rejected("stake cannot spend locked", submit_transaction, self.path,
                      sign_transaction(stake, self.key("Bob")))

    def test_unstake_needs_locked_coins(self):
        self.rejected("only use locked", unstake_coins, self.path, self.wallet, "Bob", self.coin("Bob"))

    def test_transfer_cannot_lock(self):
        transfer = make_transaction("transfer", [self.coin("Bob")], [make_output(self.address("Bob"), 100, True)], "")
        self.rejected("cannot create locked", submit_transaction, self.path, sign_transaction(transfer, self.key("Bob")))

    def test_last_stake_is_protected(self):
        self.rejected("no locked coins left", unstake_coins, self.path, self.wallet, "Victor", self.coin("Victor", True))
        self.stake("Bob", 40)
        self.block()
        unstake_coins(self.path, self.wallet, "Victor", self.coin("Victor", True))
        self.rejected("no locked coins left", unstake_coins, self.path, self.wallet, "Bob", self.coin("Bob", True))


if __name__ == "__main__":
    unittest.main()
