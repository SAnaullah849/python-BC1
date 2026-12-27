import copy
import os
import subprocess
import sys
import unittest

from helpers import PROJECT, ChainCase
from attacks import repair_header, run_attacks
from experiment import run_experiment
from node import create_account, create_block, stake_coins
from blocks import block_hash
from sha256 import sha256_borrowed
from signatures import sign
from stake import get_seed, select_validator
from transactions import make_output, make_reward_transaction, make_transaction, sign_transaction, transaction_id
from utxo import get_stakes, total_coins
from verify import check_chain, error_text
from wallet import find_private_key


class ProofOfStakeTests(ChainCase):
    def test_genesis(self):
        blocks = self.data()["blocks"]
        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0]["signature"], "")
        self.assertEqual(self.balance("Victor"), (0, 50))
        self.assertIsNone(check_chain(blocks)[0])

    def test_seed_and_ticket(self):
        self.assertEqual(get_seed("abc", 7), int(sha256_borrowed("abc7"), 16))
        stakes = {"c": 20, "a": 50, "b": 30}
        for number in range(200):
            ticket = get_seed("abc", number) % 100
            expected = "a"
            if ticket >= 80:
                expected = "c"
            elif ticket >= 50:
                expected = "b"
            self.assertEqual(select_validator(stakes, "abc", number), expected)

    def test_order_does_not_matter(self):
        first = {"a": 50, "b": 30, "c": 20}
        second = {"c": 20, "b": 30, "a": 50}
        for number in range(50):
            self.assertEqual(select_validator(first, "x", number), select_validator(second, "x", number))

    def test_no_stake(self):
        with self.assertRaises(ValueError):
            select_validator({}, "x", 1)

    def test_new_stake_counts_from_next_block(self):
        self.add_people()
        self.stake("Bob", 100)
        block = self.block()
        self.assertEqual(block["validator"], self.address("Victor"))
        self.assertEqual(get_stakes(self.state())[self.address("Bob")], 100)

    def test_validator_key_is_needed(self):
        before = self.data()
        self.rejected("selected validator is Victor", create_block, self.path, self.other_wallet)
        self.assertEqual(self.data(), before)

    def test_reward(self):
        self.block()
        self.block()
        self.assertEqual(self.balance("Victor"), (20, 50))

    def test_experiment(self):
        result = run_experiment(100)
        self.assertIsNone(result["error"])
        self.assertEqual(sum(row["blocks"] for row in result["rows"]), 100)
        self.assertEqual([row["stake_percent"] for row in result["rows"]], [50, 30, 20])

    def test_selection_follows_stake(self):
        counts = {"a": 0, "b": 0, "c": 0}
        for number in range(3000):
            chosen = select_validator({"a": 50, "b": 30, "c": 20}, "fixed", number)
            counts[chosen] = counts[chosen] + 1
        self.assertAlmostEqual(counts["a"] / 30, 50, delta=4)
        self.assertAlmostEqual(counts["b"] / 30, 30, delta=4)
        self.assertAlmostEqual(counts["c"] / 30, 20, delta=4)


class VerificationTests(ChainCase):
    def setUp(self):
        super().setUp()
        self.add_people()
        self.send("Alice", "Bob", 30)
        self.block()
        self.block()
        self.blocks = self.data()["blocks"]

    def sign_again(self, number):
        block = self.blocks[number]
        repair_header(block)
        block["signature"] = sign(block["hash"], find_private_key(self.wallet, block["validator"]))

    def fails(self, number, text):
        error = check_chain(self.blocks)[0]
        self.assertIsNotNone(error)
        self.assertEqual(error["block"], number)
        self.assertIn(text, error_text(error))
        return error

    def test_valid(self):
        error, state = check_chain(self.blocks)
        self.assertIsNone(error)
        self.assertEqual(total_coins(state), 50 + 100 * 2 + 10 * 3)

    def test_block_number(self):
        self.blocks[1]["number"] = 5
        self.fails(1, "wrong block number")

    def test_previous_hash(self):
        self.blocks[2]["previous_hash"] = "ab" * 32
        self.fails(2, "wrong previous hash")

    def test_merkle_root(self):
        self.blocks[2]["merkle_root"] = "ab" * 32
        self.fails(2, "wrong Merkle root")

    def test_block_hash(self):
        self.blocks[2]["time"] = "2020-01-01 00:00:00"
        self.fails(2, "wrong block hash")

    def test_block_signature(self):
        self.blocks[3]["signature"] = "123"
        self.assertTrue(error_text(self.fails(3, "wrong signature")).startswith("Block 3: wrong signature"))

    def test_genesis_signature(self):
        self.blocks[0]["signature"] = "1"
        self.fails(0, "no signature")

    def test_wrong_validator(self):
        self.blocks[3]["validator"] = self.address("Alice")
        self.sign_again(3)
        self.fails(3, "expected Victor, found Alice")

    def test_transaction_signature(self):
        transaction = self.blocks[2]["transactions"][1]
        transaction["inputs"][0]["signature"] = "123"
        error = self.fails(2, "wrong transaction signature")
        self.assertEqual(error["transaction"], transaction["id"])

    def test_double_spend_signed_by_validator(self):
        self.blocks[3]["transactions"].append(copy.deepcopy(self.blocks[2]["transactions"][1]))
        self.sign_again(3)
        self.fails(3, "double spending")

    def test_locked_coins(self):
        coin = self.coin("Victor", True)
        transfer = make_transaction("transfer", [coin], [make_output(self.address("Alice"), 50)], "")
        self.blocks[3]["transactions"].append(sign_transaction(transfer, self.key("Victor")))
        self.sign_again(3)
        self.fails(3, "cannot spend locked coins")

    def test_last_stake(self):
        coin = self.coin("Victor", True)
        unstake = make_transaction("unstake", [coin], [make_output(self.address("Victor"), 50)], "")
        self.blocks[3]["transactions"].append(sign_transaction(unstake, self.key("Victor")))
        self.sign_again(3)
        self.fails(3, "no locked coins left")

    def test_wrong_reward_amount(self):
        reward = self.blocks[3]["transactions"][0]
        reward["outputs"][0]["amount"] = 1000
        reward["id"] = transaction_id(reward)
        self.sign_again(3)
        self.fails(3, "exactly 10 coins")

    def test_reward_to_other_account(self):
        self.blocks[3]["transactions"][0] = make_reward_transaction(self.address("Alice"), 3)
        self.sign_again(3)
        self.fails(3, "must go to the validator")

    def test_missing_and_second_reward(self):
        original = copy.deepcopy(self.blocks)
        self.blocks[2]["transactions"].pop(0)
        self.sign_again(2)
        self.fails(2, "expected a reward")
        self.blocks = original
        self.blocks[3]["transactions"].append(make_reward_transaction(self.address("Victor"), 3))
        self.sign_again(3)
        self.fails(3, "created by the system")

    def test_wrong_faucet_amount(self):
        faucet = self.blocks[1]["transactions"][1]
        faucet["outputs"][0]["amount"] = 200
        faucet["id"] = transaction_id(faucet)
        self.sign_again(1)
        self.fails(1, "exactly 100 coins")

    def test_second_faucet(self):
        faucet = copy.deepcopy(self.blocks[1]["transactions"][1])
        self.blocks[3]["transactions"].append(faucet)
        self.sign_again(3)
        self.fails(3, "already used the faucet")

    def test_wrong_genesis_amount(self):
        genesis = self.blocks[0]["transactions"][0]
        genesis["outputs"][0]["amount"] = 60
        genesis["id"] = transaction_id(genesis)
        repair_header(self.blocks[0])
        self.fails(0, "exactly 50 coins")

    def test_broken_data(self):
        for wrong in [None, [], {}, [None], [{}], [{"number": 0}]]:
            self.assertIsNotNone(check_chain(wrong)[0])
        for field in list(self.blocks[2]):
            broken = copy.deepcopy(self.blocks)
            del broken[2][field]
            self.assertEqual(check_chain(broken)[0]["block"], 2)
        for field in ["id", "type", "inputs", "outputs", "note", "timestamp"]:
            broken = copy.deepcopy(self.blocks)
            broken[2]["transactions"][1][field] = None
            self.assertEqual(check_chain(broken)[0]["block"], 2)

    def test_no_block_on_broken_chain(self):
        from storage import read_json, write_json
        data = read_json(self.path)
        data["blocks"][1]["time"] = "changed"
        write_json(self.path, data)
        self.rejected("not valid", create_block, self.path, self.wallet)

    def test_attacks(self):
        with open(self.path, "rb") as file:
            before = file.read()
        results = run_attacks(self.path, os.path.join(self.folder, "attacks"))
        reasons = ["wrong transaction ID", "double spending", "wrong transaction signature", "wrong validator"]
        for i in range(4):
            self.assertIn(reasons[i], error_text(results[i]["error"]))
            self.assertTrue(os.path.exists(results[i]["file"]))
        with open(self.path, "rb") as file:
            self.assertEqual(file.read(), before)


class ClientTests(ChainCase):
    def client(self, name, answers):
        text = "\n".join(answers) + "\n14\n"
        result = subprocess.run([sys.executable, "-B", os.path.join(PROJECT, "client.py"), name], input=text,
                                capture_output=True, text=True, cwd=self.folder, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_two_clients(self):
        self.client("A", ["1", "Alice"])
        output = self.client("B", ["1", "Bob", "7"])
        self.assertIn("selected validator is Victor", output)
        self.client("A", ["7", "4", "Alice", "Bob", "30", "Lunch", "7"])
        first = self.client("A", ["3"])
        second = self.client("B", ["3", "8"])
        for output in [first, second]:
            self.assertRegex(output, r"Alice .* 70 +0 +70")
            self.assertRegex(output, r"Bob .* 130 +0 +130")
        self.assertIn("Blockchain is valid", second)

    def test_every_screen(self):
        self.add_people()
        transaction = self.send("Alice", "Bob", 30)
        waiting = self.client("A", ["10", transaction["id"]])
        self.assertIn("Status:   Waiting", waiting)
        self.block()
        confirmed = self.client("A", ["10", transaction["id"][:20]])
        self.assertIn("Status:   Confirmed", confirmed)
        self.assertIn("Merkle proof: valid", confirmed)
        answers = ["2", "3", "5", "Bob", "20", "7", "6", "Bob", "1", "8", "9", "", "9", "2", "10", "", "11", "12", "13",
                   "99", "", "4", "Alice", "Bob", "abc", "9", "77", "4", "Alice", "Bob", "2.5", ""]
        output = self.client("A", answers)
        self.assertNotIn("This action failed", output)
        self.assertNotIn("NOT DETECTED", output)
        self.assertEqual(output.count("DETECTED."), 4)
        self.assertEqual(output.count("whole number"), 2)
        last_lines = output.split("=== My Blockchain 2")
        for part in last_lines[1:]:
            self.assertIn("View: virtual assistant", part)

    def test_clients_at_the_same_time(self):
        code = ("import sys; sys.path.insert(0, sys.argv[1]); from node import *;"
                "[create_account(sys.argv[2], sys.argv[3], sys.argv[4] + str(i)) for i in range(5)]")
        running = []
        for name in ["A", "B", "C", "D"]:
            wallet = os.path.join(self.folder, "wallet-" + name + ".json")
            running.append(subprocess.Popen([sys.executable, "-B", "-c", code, PROJECT, self.path, wallet, name]))
        for process in running:
            self.assertEqual(process.wait(timeout=60), 0)
        self.assertEqual(len(self.data()["pending"]), 20)
        self.block()
        error, state = check_chain(self.data()["blocks"])
        self.assertIsNone(error)
        self.assertEqual(len(state["names"]), 21)

    def test_blocks_at_the_same_time(self):
        code = ("import sys; sys.path.insert(0, sys.argv[1]); from node import *;"
                "[create_block(sys.argv[2], sys.argv[3]) for i in range(5)]")
        running = []
        for i in range(3):
            running.append(subprocess.Popen([sys.executable, "-B", "-c", code, PROJECT, self.path, self.wallet]))
        for process in running:
            self.assertEqual(process.wait(timeout=60), 0)
        blocks = self.data()["blocks"]
        self.assertEqual(len(blocks), 16)
        self.assertIsNone(check_chain(blocks)[0])


if __name__ == "__main__":
    unittest.main()
