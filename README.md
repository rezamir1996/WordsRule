# WordsRule

The amount in words has to be the amount in figures.

A promissory note, a cheque, a settlement letter, a deed of release and a payment direction all
print the money twice: `1,500` in figures and `one thousand five hundred` in words. The second
printing exists exactly to catch the first one being altered, and its whole purpose is that a
human reads the words. Nobody does. A digit moved on the figures side is invisible unless
someone spells the amount out and compares it.

Which of the two governs when they disagree is not a fact about the document. It is a rule of
the policy that holds the paper, so it is an argument of the write call:

```
check(case_id, text, governs)     governs is words or digits
```

One deployment polices a note where the words prevail and a schedule where the figures do,
with no setup transaction in between.

## What the model does and what code does

The model answers two narrow questions about one numbered document:

1. which sentence spells the amount out in words?
2. which sentence states the amount in figures?

It never converts words to figures, never adds up, never judges whether the two agree and
never explains itself. Everything after the reading is contract code:

| step | code | what it does |
|---|---|---|
| 1 | `_sentences` | numbers the sentences; a document that cannot be numbered in full is refused, never trimmed |
| 2 | `_parse_words` | reads the spelled amount with a real word parser over units, tens, hundred and the scales |
| 3 | `_parse_figures` | reads the figures sentence as one whole amount, canonicalising `1,500` to `1500` |
| 4 | `check` | compares the two readings and applies the policy to choose the amount that governs |
| 5 | `delta_of` | stores the signed difference, so the size of the mistake is visible |

## The finding, in one table

The spelled side is not a string that looks like a number. It is language, and the language has
several correct spellings of the same number, plus a few things that are not the same number at
all:

| spelled in the document | figure in the document | same amount | why |
|---|---|---|---|
| `one thousand five hundred` | `1,500` | yes | the plain form |
| `fifteen hundred` | `1,500` | yes | a normal short form of the same number |
| `one hundred and fifty thousand` | `1,500` | no | two orders of magnitude apart, and the `and` is not padding |
| `one thousand five hundred cents` | `1,500` | refused | a fractional marker, so the amount is not whole |
| `one hundred hundred` | `10,000` | refused | a scale cannot repeat |

A contract that compared the two printings as strings would call `fifteen hundred` a mismatch,
which is a false refusal on a perfectly good note. A contract that read only the figures side
would never find the altered digit at all.

## Verdicts

| verdict | meaning |
|---|---|
| `AGREE` | the spelled amount and the amount in figures are the same number |
| `DISAGREE` | both were read and they are different numbers |
| `NO_WORDS` | no sentence spells an amount out |
| `NO_DIGITS` | no sentence states an amount in figures |
| `UNUSABLE` | the reading could not be turned into sentence numbers, a compared sentence carried letters outside ascii, the spelled amount held two amounts or a fractional marker, the figures sentence carried a decimal or more than one amount, either amount was negative, or either amount was beyond a trillion |

`is_consistent` is true only for `AGREE`. It is false for an unknown case and for every other
verdict, so a consumer that reads one boolean cannot certify a note whose two printings it could
not read.

## The policy is not the fact

The verdict says whether the two printings agree. The policy says which one the paper runs on.
Those are two different outputs, and both are stored:

```
v2  DISAGREE   words 150000   figures 1500   governs words    effective 150000
v3  DISAGREE   words 150000   figures 1500   governs digits   effective 1500
```

The same document, the same two readings, the same difference of 148,500, and a different
effective amount, because the deployment was told a different rule. `source_of` records which
printing supplied it, and `both` when the two agree.

## What it refuses, on purpose

It never divides. The only arithmetic in the contract is the subtraction that produces the
difference, so there is no denominator anywhere that could carry a sign or a rounding rule.
Both amounts must be non negative whole numbers, because the words side has no sign convention
and a negative amount spelled out is not something this contract will guess at. A decimal in
either printing is refused rather than rounded away. A fractional marker in the spelled amount
makes the whole case `UNUSABLE`. An amount this contract cannot read is not an amount it will
certify as equal.

## Deploy

```
contract file : contracts/words_rule.py
class name    : WordsRule
constructor   : site_label, 3 to 64 characters
```

## Write method

```
check(case_id: str, text: str, governs: str) -> str
```

`case_id` is 2 to 32 characters of letters, digits, `-`, `_` or `.`, and is written once.
`governs` is `words` or `digits`, anything else is `BAD_GOVERNS`. `text` is 20 to 4000
characters and 60 sentences at most.

## Read methods

| method | returns |
|---|---|
| `is_consistent(case_id)` | the single boolean a downstream contract should read |
| `verdict_of(case_id)` | one of the five verdicts, `""` for an unknown case |
| `words_of(case_id)` | the amount as the words read it |
| `digits_of(case_id)` | the amount as the figures read it |
| `effective_of(case_id)` | the amount the policy says governs |
| `governs_of(case_id)` | the policy this case was written under |
| `source_of(case_id)` | which printing supplied the effective amount: `words`, `digits` or `both` |
| `delta_of(case_id)` | words minus figures, signed |
| `inputs_of(case_id)` | `w3:150000|d2:1500`, both amounts with the sentences they came from |
| `counts_of(case_id)` | `150000,1500,148500`, both amounts and the absolute difference |
| `unit_count_of(case_id)` / `unit_text(case_id, n)` | how many sentences, and one of them |
| `text_of(case_id)` | the document as stored |
| `case_count()` / `config()` / `site_name()` | deployment state |

## Honest limits

It reads whole amounts only. A note stated in cents, or carrying a fractional part in either
printing, is refused rather than rounded. It understands English numbers up to a trillion, and
a spelled amount in another language is `NO_WORDS` because no run of keywords is found. The
parser accepts the ordinary short forms (`fifteen hundred`) but not a bare scale word, and a
sentence holding two spelled amounts is refused rather than guessed at. Only one pair of
printings is read per case.

## Why this is deterministic

Two validators can word their reading differently and still agree, because what crosses the
boundary is a canonical signal the contract builds itself, `OK:w=3|d=2`. Disagreement is a
reading that names a different sentence for either slot. The parsing and the comparison then
run in contract code with no model involved, so the same two sentences give the same two
amounts on every machine.

## Test

```
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python scripts/prepare_test_sdk.py
.venv/bin/pytest tests/direct -q
```

50 direct mode tests: the word parser over units, tens, scales, short forms, repeated scales
and fractional markers, the figure parser over commas, decimals, negatives, two amounts and the
trillion cap, agreement, disagreement in both directions, the policy choosing between the two
printings, the signed difference, every refusal path, the validator accepting an agreeing
reading and rejecting four kinds of disagreeing one, and the views after a check. No network,
no Studio, the GenVM runs in memory.

## License

MIT
