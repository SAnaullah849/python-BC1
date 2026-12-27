from rsa import power_mod
from sha256 import sha256_borrowed


def hash_number(message, n):
    return int(sha256_borrowed(message), 16) % n


def sign(message, private_key):
    number = hash_number(message, private_key["n"])
    signature = power_mod(number, private_key["d"], private_key["n"])
    return format(signature, "x")


def verify(message, signature, public_key):
    try:
        number = int(signature, 16)
    except (ValueError, TypeError):
        return False
    if number < 0 or number >= public_key["n"]:
        return False
    if format(number, "x") != signature:
        return False
    recovered = power_mod(number, public_key["e"], public_key["n"])
    return recovered == hash_number(message, public_key["n"])
