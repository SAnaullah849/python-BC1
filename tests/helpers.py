import os
import sys
import tempfile
import unittest

PROJECT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, PROJECT)

from node import Rejected, create_account, create_block, load_chain, send_coins, stake_coins, start_chain
from utxo import build_state, find_address, get_balance, get_coins
from wallet import find_private_key


class ChainCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.path = os.path.join(self.folder, "chain2.json")
        self.wallet = os.path.join(self.folder, "wallet-A.json")
        self.other_wallet = os.path.join(self.folder, "wallet-B.json")
        start_chain(self.path, self.wallet)

    def add_people(self):
        create_account(self.path, self.wallet, "Alice")
        create_account(self.path, self.wallet, "Bob")
        self.block()

    def block(self):
        return create_block(self.path, self.wallet)[0]

    def data(self):
        return load_chain(self.path)

    def state(self):
        return build_state(self.data()["blocks"])

    def address(self, name):
        return find_address(self.state(), name)

    def key(self, name):
        return find_private_key(self.wallet, self.address(name))

    def coin(self, name, locked=False):
        return get_coins(self.state(), self.address(name), locked)[0]

    def balance(self, name):
        balance = get_balance(self.state(), self.address(name))
        return balance["available"], balance["locked"]

    def send(self, sender, receiver, amount):
        return send_coins(self.path, self.wallet, sender, receiver, amount, "test")

    def stake(self, name, amount):
        return stake_coins(self.path, self.wallet, name, amount)

    def rejected(self, text, function, *values):
        with self.assertRaises(Rejected) as caught:
            function(*values)
        self.assertIn(text, str(caught.exception))
