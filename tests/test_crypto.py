import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import rsa
from signatures import sign, verify


class MathTests(unittest.TestCase):
    def test_power_mod(self):
        for base in [0, 1, 2, 7, 123456789]:
            for exponent in [0, 1, 2, 17, 1000]:
                self.assertEqual(rsa.power_mod(base, exponent, 3233), pow(base, exponent, 3233))
        self.assertEqual(rsa.power_mod(5, 0, 1), 0)

    def test_gcd(self):
        self.assertEqual(rsa.gcd(48, 18), 6)
        self.assertEqual(rsa.gcd(17, 3120), 1)
        self.assertEqual(rsa.gcd(0, 5), 5)

    def test_extended_gcd(self):
        divisor, x, y = rsa.extended_gcd(240, 46)
        self.assertEqual(divisor, 2)
        self.assertEqual(240 * x + 46 * y, 2)

    def test_inverse(self):
        self.assertEqual(rsa.inverse_mod(17, 3120), 2753)
        with self.assertRaises(ValueError):
            rsa.inverse_mod(6, 9)

    def test_primes(self):
        found = []
        for number in range(200):
            if rsa.is_prime(number):
                found.append(number)
        expected = []
        for number in range(2, 200):
            if all(number % divisor != 0 for divisor in range(2, number)):
                expected.append(number)
        self.assertEqual(found, expected)

    def test_carmichael_numbers_and_big_numbers(self):
        for number in [561, 1105, 1729, 41041, 825265, 3215031751]:
            self.assertFalse(rsa.is_prime(number))
        self.assertTrue(rsa.is_prime(2 ** 127 - 1))
        self.assertFalse(rsa.is_prime((2 ** 127 - 1) * (2 ** 61 - 1)))


class RsaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.public_key, cls.private_key = rsa.generate_keys()
        cls.other_public, cls.other_private = rsa.generate_keys()

    def test_textbook_example(self):
        public_key, private_key = rsa.make_keys(61, 53, 17)
        self.assertEqual(public_key["n"], 3233)
        self.assertEqual(private_key["d"], 2753)
        self.assertEqual(rsa.encrypt_number(65, public_key), 2790)
        self.assertEqual(rsa.decrypt_number(2790, private_key), 65)

    def test_key_size(self):
        self.assertGreaterEqual(self.public_key["n"].bit_length(), 512)

    def test_keys_are_different(self):
        self.assertNotEqual(self.public_key["n"], self.other_public["n"])

    def test_messages(self):
        for message in ["", "A", "\x00\x00start", "Привет, Астана 😀", "long text " * 100]:
            ciphertext = rsa.encrypt(message, self.public_key)
            for block in ciphertext["blocks"]:
                self.assertLess(block, self.public_key["n"])
            self.assertEqual(rsa.decrypt(ciphertext, self.private_key), message)

    def test_long_message_is_split(self):
        self.assertGreater(len(rsa.encrypt("a" * 500, self.public_key)["blocks"]), 1)

    def test_wrong_key(self):
        ciphertext = rsa.encrypt("secret", self.public_key)
        with self.assertRaises(ValueError):
            rsa.decrypt(ciphertext, self.other_private)

    def test_number_too_big(self):
        with self.assertRaises(ValueError):
            rsa.encrypt_number(self.public_key["n"], self.public_key)

    def test_public_key_text(self):
        text = rsa.public_key_to_text(self.public_key)
        self.assertEqual(rsa.text_to_public_key(text), self.public_key)
        for wrong in ["", "hello", "3.5", "0" + text]:
            with self.assertRaises(ValueError):
                rsa.text_to_public_key(wrong)

    def test_signature(self):
        signature = sign("hello", self.private_key)
        self.assertTrue(verify("hello", signature, self.public_key))
        self.assertFalse(verify("hellO", signature, self.public_key))
        self.assertFalse(verify("hello", signature, self.other_public))

    def test_changed_signature(self):
        signature = sign("hello", self.private_key)
        changed = format(int(signature, 16) ^ 1, "x")
        for wrong in [changed, "", "xyz", None, "0" + signature, "-1"]:
            self.assertFalse(verify("hello", wrong, self.public_key))


if __name__ == "__main__":
    unittest.main()
