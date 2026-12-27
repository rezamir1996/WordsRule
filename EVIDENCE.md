# WordsRule evidence

Everything below was read back from the deployed contract on GenLayer Studio, not copied from a
local run.

## Deployment

```
contract address : 0x1603D1AEC60FC5B00F830B21e80021f69Dc9D213
owner            : 0x74b60694EfBBCF6B5F78240Ed61139282b4C17A9
class name       : WordsRule
constructor arg  : site_label = notes
deploy tx        : 0xb0620dc94fe2a063c0f685112f50d088ecb2abaece505ee4be9714e02d558df9
status           : FINALIZED
```

The calldata decodes to `args -> ["notes"]`. The contract code stored with the transaction is
25221 bytes with CRLF line endings, which is the repository file at 24519 bytes plus one
carriage return per line. Content is the same code the direct mode tests run against.

## State right after deployment

```
config()     -> notes|0 cases
case_count() -> 0
```

## Three checks, three verdicts

Each check was a separate write transaction from the owner account and each one is FINALIZED.
The first two are different documents; the second and third are the same document under two
different policies.

| case | tx | policy | words | figures | verdict | `is_consistent` | effective | source | delta |
|---|---|---|---|---|---|---|---|---|---|
| `v1` | `0x703302526151bef520beb0e9dab00cf9a5cc5ca22d266f60e7812379b7c42e02` | `words` | `1500` | `1500` | `AGREE` | `true` | `1500` | `both` | `0` |
| `v2` | `0xbf0af7d7d93656c38a0d32f14141aa540584e68f819e5e4403072cf1bf55398e` | `words` | `150000` | `1500` | `DISAGREE` | `false` | `150000` | `words` | `148500` |
| `v3` | `0xb15ffe44d7daf8c95c6ea0ea9a7b89f104fba1f0101a9ac6522767eca6194549` | `digits` | `150000` | `1500` | `DISAGREE` | `false` | `1500` | `digits` | `148500` |

### `v1`: the two printings agree

```
This promissory note is issued in London. The sum payable is 1,500. In words the same amount
reads one thousand five hundred. This note is not negotiable.
```

```
verdict_of(v1)    -> AGREE
is_consistent(v1) -> True
words_of(v1)      -> 1500
digits_of(v1)     -> 1500
effective_of(v1)  -> 1500
source_of(v1)     -> both
governs_of(v1)    -> words
delta_of(v1)      -> 0
inputs_of(v1)     -> w3:1500|d2:1500
counts_of(v1)     -> 1500,1500,0
```

The words sentence carries prose around the amount, and the parser still reads it: the run of
quantity words inside the sentence is `one thousand five hundred`, and the sentence numbers in
`inputs_of` are the two sentences the reading named.

### `v2` and `v3`: the same note, two policies

```
This promissory note is issued in London. The sum payable is 1,500. In words the same amount
reads one hundred and fifty thousand. This note is not negotiable.
```

```
v2  verdict DISAGREE   words 150000   digits 1500   effective 150000   source words    delta 148500
v3  verdict DISAGREE   words 150000   digits 1500   effective 1500     source digits   delta 148500
```

Two orders of magnitude apart on the page, and the document says which reading the paper runs
on only through the policy that holds it. `v2` stores the words as the governing amount because
the policy named the words; `v3` stores the figures because the policy named the figures. The
verdict is the same fact in both cases and the effective amount is the policy's decision, kept
in separate views so the two are never confused.

Read back exactly:

```
verdict_of(v2)     -> DISAGREE      verdict_of(v3)     -> DISAGREE
words_of(v2)       -> 150000        words_of(v3)       -> 150000
digits_of(v2)      -> 1500          digits_of(v3)      -> 1500
effective_of(v2)   -> 150000        effective_of(v3)   -> 1500
source_of(v2)      -> words         source_of(v3)      -> digits
governs_of(v3)     -> digits        delta_of(v3)       -> 148500
counts_of(v2)      -> 150000,1500,148500
```

### Deployment state after the three checks

```
case_count() -> 3
config()     -> notes|3 cases
```

Each case keeps its own policy, both amounts, the effective amount, the source and the signed
difference, so a later reader can re-derive every verdict from the contract alone.

## No denominator anywhere

The contract divides nothing. The only arithmetic it performs is `spelled - figures`, the
subtraction behind `delta_of`, so there is no denominator that could carry a sign or a rounding
rule into a verdict. Both amounts must be non negative whole numbers; a decimal, a negative or a
sentence holding two amounts makes the case `UNUSABLE` rather than being rounded or guessed.

That is verified in the direct mode suite rather than asserted: `test_a_decimal_in_the_figures_is_unusable`,
`test_a_negative_amount_in_the_figures_is_unusable`,
`test_two_amounts_in_the_figure_sentence_are_unusable`,
`test_a_fractional_marker_makes_the_amount_unreadable` and
`test_an_amount_beyond_a_trillion_is_refused` all assert the refusal, not a corrected number.

## How to reproduce

Reads, no transaction:

```
python scripts/read_state.py 0x1603D1AEC60FC5B00F830B21e80021f69Dc9D213 verdict_of v2
python scripts/read_state.py 0x1603D1AEC60FC5B00F830B21e80021f69Dc9D213 words_of v2
python scripts/read_state.py 0x1603D1AEC60FC5B00F830B21e80021f69Dc9D213 digits_of v2
python scripts/read_state.py 0x1603D1AEC60FC5B00F830B21e80021f69Dc9D213 effective_of v3
python scripts/read_state.py 0x1603D1AEC60FC5B00F830B21e80021f69Dc9D213 delta_of v3
```

The contract is also readable in the explorer with no script, at
`https://explorer-studio.genlayer.com/address/0x1603D1AEC60FC5B00F830B21e80021f69Dc9D213`.

Any of the three transactions can be verified independently at
`https://explorer-studio.genlayer.com/tx/<hash>`.

## Deterministic boundary

The model reading is not the compared value. Both leader and validators run the same prompt,
each builds its own canonical signal from what it located, `OK:w=3|d=2`, and only that string
crosses the boundary. A validator that names a different sentence for either slot, or a reading
that should be `UNUSABLE`, rejects.

The parsing never involves a model. `_parse_words` walks the run of quantity words with a fixed
vocabulary and a fixed scale order, and `_parse_figures` accepts one whole non negative figure.
Same two sentences, same two amounts, same verdict, on every machine.

## Local checks on the same files

```
50 passed in 23.47s           pytest tests/direct -q
Lint passed (3 checks)        genvm-lint check contracts/words_rule.py
No type errors found          genvm-lint typecheck contracts/words_rule.py
Methods: 17 (16 view, 1 write)
```

Repository files at the time of the run: `contracts/words_rule.py` 24519 bytes,
`tests/direct/test_words_rule.py` 17205 bytes, both ASCII only.
