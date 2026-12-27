from rsa import make_keys, encrypt_number, decrypt_number, generate_keys, encrypt, decrypt
from signatures import sign, verify


def run_rsa_demo():
    public_key, private_key = make_keys(61, 53, 17)
    encrypted = encrypt_number(65, public_key)
    print("Small RSA example")
    print("p = 61, q = 53, n = " + str(public_key["n"]) + ", e = 17, d = " + str(private_key["d"]))
    print("Message:   65")
    print("Encrypted: " + str(encrypted))
    print("Decrypted: " + str(decrypt_number(encrypted, private_key)))
    print()

    public_key, private_key = generate_keys()
    other_public, other_private = generate_keys()
    message = "A long message for a 512-bit key. " * 5
    ciphertext = encrypt(message, public_key)
    print("512-bit RSA")
    print("Message length: " + str(len(message)) + " characters, encrypted blocks: " + str(len(ciphertext["blocks"])))
    print("Right key gives the same message: " + str(decrypt(ciphertext, private_key) == message))
    try:
        decrypt(ciphertext, other_private)
        print("Wrong key: decrypted")
    except ValueError as error:
        print("Wrong key: " + str(error))
    print()

    text = "Alice pays Bob 30"
    signature = sign(text, private_key)
    print("Digital signature")
    print("Right message, right key:   " + str(verify(text, signature, public_key)))
    print("Changed message, right key: " + str(verify("Alice pays Bob 90", signature, public_key)))
    print("Right message, wrong key:   " + str(verify(text, signature, other_public)))


if __name__ == "__main__":
    run_rsa_demo()
