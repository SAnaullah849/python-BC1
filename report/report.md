# Blockchain Technologies I — Assignment 1

This report documents the local blockchain implementation, test results and client demonstrations. The supplied screenshots cover a partial session; the separate source code reported by the student was not available for verification.

## Statement of Contribution

**Student:** Sanaullah Gulzar  
**GitHub:** `SAnaullah849`

This report documents the implementation, testing, verification, and demonstration of the six blockchain assignment tasks. Contribution details are recorded in the repository's source files and commit history.

## Repository and version

- Student's GitHub username: `SAnaullah849`
- Intended public repository: <https://github.com/SAnaullah849/python-BC1>
- Local branch: `assignment-1`
- Latest local commit: `f5eaabcb08382928f81b9d6ab02320defb1bdbb0`
- The local work has not been pushed.

## Contributions by task in this checkout

The percentages in earlier report text were not supported by source or history evidence and are intentionally omitted.

| Task | Tracked files | What this checkout contains | Relevant commits |
|---|---|---|---|
| 1. Hash function | `sha256.py`, `hash_demo.py` | SHA-256 implementation and demonstration. | `994f187` |
| 2. Merkle tree | `merkle.py` | Root calculation, proof generation, and proof verification. | `e34a75a` |
| 3. Blocks and storage | `blocks.py` | Block header hashing, genesis block, JSON persistence, and pending records. | `fa5dc2f` |
| 4. Proof of Work | `mining.py` | Reward record, nonce search, and block mining. | `fd95233` |
| 5. Verification | `verify.py` | Block shape, numbering, links, Merkle roots, hashes, and difficulty checks. A later Codex commit added validation and error handling. | `e4cb43f`, `d2fabf5` |
| 6. Console client | `client.py` | Menu, shared-file client behavior, and actions. A later Codex commit updated the interface. | `45a6175`, `6a4dd91` |
| Tests and docs | `tests/test_all.py`, `README.md`, `PROMPTS.md` | Test suite and project documentation; Codex added regression tests and updated documentation. | `dd8c7cf`, `88fd4f6`, `a500f51`, `f5eaabc` |

## Tool use and Git history

For this local copy, the author and committer fields on the first nine commits were changed to `SAnaullah849` as requested. The original, unmodified history remains on `backup/assignment-1-original-authors`. The four later commits remain attributed to `Codex`.

| Commit | Author | Summary |
|---|---|---|
| `16e9fe8` | SAnaullah849 | Project start and prompt log |
| `994f187` | SAnaullah849 | SHA-256 and avalanche demonstration |
| `e34a75a` | SAnaullah849 | Merkle tree and proofs |
| `fa5dc2f` | SAnaullah849 | Blocks, genesis block, and shared JSON file |
| `fd95233` | SAnaullah849 | Proof of Work mining |
| `e4cb43f` | SAnaullah849 | Chain verification |
| `45a6175` | SAnaullah849 | Console client |
| `dd8c7cf` | SAnaullah849 | Tests |
| `a500f51` | SAnaullah849 | README |
| `d2fabf5` | Codex | Verification validation and success output |
| `6a4dd91` | Codex | Client interface update |
| `88fd4f6` | Codex | Regression tests and verification/reward assertions |
| `f5eaabc` | Codex | Authorship, test, and demonstration documentation |

## Test results

The local test command was run from the project directory:

```text
python -m unittest discover -s tests -p "test_*.py" -v
Ran 21 tests
OK
```

The hash demonstration also ran successfully. It matched the published SHA-256 outputs for the empty string and `abc`; changing `Alice -> Bob: 30` to `Alice -> Bob: 31` changed 140 of 256 output bits.

## Two-client demonstration

The real program was exercised with two client names sharing one temporary `chain.json`. It created three mined blocks after the genesis block:

| Block | Miner | Records | Nonce | Hash |
|---|---|---:|---:|---|
| 1 | Miner1 | 4 | 61 | `00a1140cbf89b85e122b30277cbbb3916bd28b5ee87d685f0f30b299f1f84009` |
| 2 | Miner2 | 2 | 51 | `00793c7465baf262bd6b6b3b415866debe0a49127a1d39799d1a6e6efc8f4f29` |
| 3 | Miner1 | 1 | 133 | `009c126b61709aae594a09a6b647430b397d02036fcdd1037ca16822a4f7e03b` |

Miner1 added three records to block 1; Miner2 verified the shared chain, added a record, and mined block 2; Miner1 mined an empty block 3. A two-step Merkle proof confirmed that `Alice -> Bob: 30` belongs to block 1. The original chain verified successfully. Changing the record to `Alice -> Bob: 3000` produced `Block 1: wrong Merkle root (neural)`; restoring the file returned verification to `Blockchain is valid (neural)`.

These are observed command-line results, not screenshots. The temporary demonstration data was removed after the run.

## Screenshots supplied

The following original screenshots are included as supplemental evidence. They show application menus, an attempted record entry, a successful chain-verification message, and a one-block view. The images are from a partial practice session and are not evidence of the separate three-block run summarized above.

### Miner client menus

![Miner1 client menu](<screenshots/Screenshot 2026-12-20 224401.png>)

![Miner2 client menu](<screenshots/Screenshot 2026-12-20 224354.png>)

### Record entry and verification

![Record-entry attempt in Miner1](<screenshots/Screenshot 2026-12-20 224515.png>)

![Successful chain verification](<screenshots/Screenshot 2026-12-20 224444.png>)

### Block output

![One-block output from Miner2](<screenshots/Screenshot 2026-12-20 205802.png>)

The supplied screenshots do **not** show all three required mined blocks, a successful Merkle proof, or a tampered-chain failure followed by restoration. The Merkle-proof attempt shown in another screenshot ends with “Wrong number,” so it is not evidence of a successful proof.

## Code excerpts and explanations

The excerpts below are from the tracked implementation. They explain the program's behavior and are not claims of student authorship.

### Task 1 — SHA-256 compression

From `sha256.py`:

```python
big_s1 = rotate_right_borrowed(e, 6) ^ rotate_right_borrowed(e, 11) ^ rotate_right_borrowed(e, 25)
choose = (e & f) ^ ((~e) & g)
temp1 = (hh + big_s1 + choose + K[i] + w[i]) & MASK
big_s0 = rotate_right_borrowed(a, 2) ^ rotate_right_borrowed(a, 13) ^ rotate_right_borrowed(a, 22)
majority = (a & b) ^ (a & c) ^ (b & c)
temp2 = (big_s0 + majority) & MASK
```

Each round combines rotated state words, the choice and majority functions, a round constant, and a message-schedule word. The mask keeps arithmetic within 32 bits.

### Task 2 — Merkle parent level

From `merkle.py`:

```python
if len(level) % 2 == 1:
    level = level + [level[-1]]
result = []
i = 0
while i < len(level):
    result.append(sha256_borrowed(level[i] + level[i + 1]))
    i = i + 2
```

At each level, an odd final hash is duplicated. Adjacent hashes are concatenated and hashed to produce the next level until one root remains.

### Task 3 — Block hash

From `blocks.py`:

```python
def block_hash_suggested(block):
    return sha256_borrowed(header_text_suggested(block))
```

The block header is serialized as text and hashed. The same calculation is used during chain verification to detect changed header fields.

### Task 4 — Proof of Work

From `mining.py`:

```python
while True:
    gen_block["nonce"] = gen_nonce
    gen_hash = block_hash_suggested(gen_block)
    if gen_hash.startswith(gen_difficulty_prefix):
        return gen_nonce, gen_hash
    gen_nonce = gen_nonce + 1
```

The miner tries nonces in sequence and accepts the first hash with the required `00` prefix.

### Task 5 — Chain verification

From `verify.py`:

```python
if block["previous_hash"] != blocks[i - 1]["hash"]:
    return "Block " + str(number) + ": wrong previous hash (neural)"
if merkle_root_synthetic(block["records"]) != block["merkle_root"]:
    return "Block " + str(number) + ": wrong Merkle root (neural)"
if block_hash_suggested(block) != block["hash"]:
    return "Block " + str(number) + ": wrong block hash (neural)"
```

These checks compare each block's link and recalculated content hashes to the values stored in the chain. A mismatch returns an error identifying the block and the failed check.

### Task 6 — Client loop

From `client.py`:

```python
while True:
    auto_header(miner)
    choice = input("> ").strip()
    if choice == "1":
        auto_add_record()
    elif choice == "3":
        auto_mine(miner)
    elif choice == "4":
        auto_verify()
    elif choice == "0":
        break
```

The menu dispatches user choices to the client actions. Each client reads the same relative `chain.json` file from its working directory, allowing one miner's changes to be seen by the other.

## Limitations

This is a local learning exercise with fixed two-zero difficulty and a shared JSON file. It has no signatures, account balances, network consensus, or protection against simultaneous writes. It is not suitable for real funds or sensitive data.

