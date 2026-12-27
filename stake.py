from sha256 import sha256_borrowed


def get_seed(previous_hash, block_number):
    return int(sha256_borrowed(previous_hash + str(block_number)), 16)


def select_validator(stakes, previous_hash, block_number):
    total = sum(stakes.values())
    if total <= 0:
        raise ValueError("There are no locked coins, so no validator can be selected")
    ticket = get_seed(previous_hash, block_number) % total
    cumulative = 0
    for address in sorted(stakes):
        cumulative = cumulative + stakes[address]
        if cumulative > ticket:
            return address
