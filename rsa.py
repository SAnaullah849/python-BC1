import secrets

from sha256 import sha256_borrowed

KEY_BITS = 512
PUBLIC_EXPONENT = 65537
CHECK_SIZE = 8
SMALL_PRIMES = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47]


def power_mod(base, exponent, modulus):
    result = 1 % modulus
    base = base % modulus
    while exponent > 0:
        if exponent % 2 == 1:
            result = (result * base) % modulus
        base = (base * base) % modulus
        exponent = exponent // 2
    return result


def gcd(a, b):
    while b != 0:
        rest = a % b
        a = b
        b = rest
    return a


def extended_gcd(a, b):
    old_r = a
    r = b
    old_x = 1
    x = 0
    old_y = 0
    y = 1
    while r != 0:
        quotient = old_r // r
        old_r, r = r, old_r - quotient * r
        old_x, x = x, old_x - quotient * x
        old_y, y = y, old_y - quotient * y
    return old_r, old_x, old_y


def inverse_mod(number, modulus):
    divisor, x, y = extended_gcd(number % modulus, modulus)
    if divisor != 1:
        raise ValueError("These numbers have no modular inverse")
    return x % modulus


def is_prime(number, rounds=40):
    if number < 2:
        return False
    for prime in SMALL_PRIMES:
        if number == prime:
            return True
        if number % prime == 0:
            return False

    odd_part = number - 1
    twos = 0
    while odd_part % 2 == 0:
        odd_part = odd_part // 2
        twos = twos + 1

    for i in range(rounds):
        witness = secrets.randbelow(number - 3) + 2
        value = power_mod(witness, odd_part, number)
        if value == 1 or value == number - 1:
            continue
        composite = True
        for j in range(twos - 1):
            value = (value * value) % number
            if value == number - 1:
                composite = False
                break
        if composite:
            return False
    return True


def random_prime(bits):
    while True:
        number = secrets.randbits(bits)
        number = number | (1 << (bits - 1)) | (1 << (bits - 2)) | 1
        if is_prime(number):
            return number


def make_keys(p, q, e):
    n = p * q
    phi = (p - 1) * (q - 1)
    d = inverse_mod(e, phi)
    return {"n": n, "e": e}, {"n": n, "d": d}


def generate_keys(bits=KEY_BITS):
    while True:
        p = random_prime(bits // 2)
        q = random_prime(bits // 2)
        if p == q:
            continue
        if gcd(PUBLIC_EXPONENT, (p - 1) * (q - 1)) != 1:
            continue
        return make_keys(p, q, PUBLIC_EXPONENT)


def encrypt_number(number, public_key):
    if number < 0 or number >= public_key["n"]:
        raise ValueError("The number must be smaller than the modulus")
    return power_mod(number, public_key["e"], public_key["n"])


def decrypt_number(number, private_key):
    if number < 0 or number >= private_key["n"]:
        raise ValueError("The number must be smaller than the modulus")
    return power_mod(number, private_key["d"], private_key["n"])


def block_size(n):
    size = (n.bit_length() - 1) // 8
    if size < 1:
        raise ValueError("The modulus is too small")
    return size


def checksum(data):
    return sha256_borrowed(data)[:CHECK_SIZE].encode("ascii")


def encrypt(message, public_key):
    data = message.encode("utf-8")
    data = checksum(data) + data
    size = block_size(public_key["n"])
    blocks = []
    start = 0
    while start < len(data):
        part = data[start:start + size]
        number = int.from_bytes(part, "big")
        blocks.append(encrypt_number(number, public_key))
        start = start + size
    return {"length": len(data), "blocks": blocks}


def decrypt(ciphertext, private_key):
    size = block_size(private_key["n"])
    left = ciphertext["length"]
    data = b""
    try:
        for block in ciphertext["blocks"]:
            part_size = min(size, left)
            number = decrypt_number(block, private_key)
            data = data + number.to_bytes(part_size, "big")
            left = left - part_size
        text = data[CHECK_SIZE:].decode("utf-8")
    except (ValueError, OverflowError):
        raise ValueError("Decryption failed: wrong key or damaged message")
    if left != 0 or checksum(data[CHECK_SIZE:]) != data[:CHECK_SIZE]:
        raise ValueError("Decryption failed: wrong key or damaged message")
    return text


def public_key_to_text(public_key):
    return format(public_key["e"], "x") + "." + format(public_key["n"], "x")


def text_to_public_key(text):
    parts = text.split(".")
    if len(parts) != 2:
        raise ValueError("Wrong public key")
    public_key = {"n": int(parts[1], 16), "e": int(parts[0], 16)}
    if public_key["n"].bit_length() < KEY_BITS or public_key["e"] < 3:
        raise ValueError("Wrong public key")
    if public_key_to_text(public_key) != text:
        raise ValueError("Wrong public key")
    return public_key
