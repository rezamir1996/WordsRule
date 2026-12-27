"""Direct-mode tests for WordsRule. No network, no Studio: the GenVM runs in memory.

ASCII only.
"""

import pytest

PROMPT = r"(?s).*You are reading one note that states the same amount.*"


# s1 framing / s2 figures / s3 words / s4 closing
AGREE = (
    "This promissory note is issued in London. "
    "The sum payable is 1,500. "
    "In words the same amount reads one thousand five hundred. "
    "This note is not negotiable."
)

SHORT_WORDS = (
    "This promissory note is issued in London. "
    "The sum payable is 1,500. "
    "In words the same amount reads one hundred and fifty thousand. "
    "This note is not negotiable."
)

FIFTEEN_HUNDRED = (
    "This promissory note is issued in London. "
    "The sum payable is 1,500. "
    "In words the same amount reads fifteen hundred. "
    "This note is not negotiable."
)

NO_WORDS = (
    "This promissory note is issued in London. "
    "The sum payable is 1,500. "
    "This note is not negotiable."
)


def _helpers():
    """Load the pure helpers without the GenVM, so the parsing is tested directly."""
    import pathlib

    source = pathlib.Path("contracts/words_rule.py").read_text()
    head = source.split("# ------------------------------------------------------------------- contract")[0]
    head = head.split("from genlayer import *")[1]
    namespace = {}
    exec(compile(head, "words_rule_helpers", "exec"), namespace)
    return namespace


def _run(direct_deploy, label="notes"):
    return direct_deploy("contracts/words_rule.py", label)


def _say(words, figures):
    return '{"words": ' + str(words) + ', "figures": ' + str(figures) + "}"


def _words_value(text):
    helpers = _helpers()
    tokens = helpers["_words_tokens"](helpers["_fold"](text))
    return helpers["_parse_words"](tokens)


# -------------------------------------------------------------- the word parser
def test_a_plain_spelled_amount_is_read():
    value, status = _words_value("one thousand five hundred")

    assert (value, status) == (1500, "ok")
    assert _words_value("one hundred and fifty thousand") == (150000, "ok")
    assert _words_value("nine hundred ninety nine") == (999, "ok")


def test_the_informal_short_forms_are_read_as_the_same_number():
    assert _words_value("fifteen hundred") == (1500, "ok")
    assert _words_value("one thousand five hundred") == (1500, "ok")
    assert _words_value("twelve hundred fifty") == (1250, "ok")


def test_the_scales_run_downwards():
    assert _words_value("one million two hundred thousand") == (1200000, "ok")
    assert _words_value("two million three hundred and forty five thousand six hundred") == (
        2345600,
        "ok",
    )
    assert _words_value("one thousand million") == (0, "bad")


def test_a_scale_never_stands_on_its_own():
    assert _words_value("thousand") == (0, "bad")
    assert _words_value("million one hundred") == (0, "bad")
    assert _words_value("one hundred hundred") == (0, "bad")


def test_prose_around_the_amount_is_not_a_defect():
    assert _words_value("in words the same amount reads one thousand five hundred") == (
        1500,
        "ok",
    )
    assert _words_value("fifteen hundred exactly on signing") == (1500, "ok")


def test_two_spelled_amounts_in_one_sentence_are_unreadable():
    assert _words_value("one thousand five hundred plus five hundred more") == (0, "bad")


def test_a_fractional_marker_makes_the_amount_unreadable():
    assert _words_value("one thousand five hundred cents") == (0, "bad")
    assert _words_value("one thousand point five") == (0, "bad")


def test_currency_words_and_filler_are_not_quantities():
    assert _words_value("one thousand five hundred dollars only") == (1500, "ok")
    assert _words_value("one thousand and five hundred euros") == (1500, "ok")


def test_zero_is_an_amount_but_silence_is_not():
    assert _words_value("zero") == (0, "ok")
    assert _words_value("") == (0, "empty")
    assert _words_value("the amount is stated below") == (0, "empty")


def test_a_figure_inside_the_spelled_sentence_is_left_out_of_the_reading():
    assert _words_value("one thousand five hundred (1,500)") == (1500, "ok")


# ---------------------------------------------------------------- the figure side
def test_a_whole_amount_is_read_and_canonicalised():
    parse_figures = _helpers()["_parse_figures"]

    assert parse_figures("the sum payable is 1,500") == (1500, "ok")
    assert parse_figures("the sum payable is 1500") == (1500, "ok")
    assert parse_figures("the sum payable is 0") == (0, "ok")


def test_a_decimal_is_refused_rather_than_rounded():
    parse_figures = _helpers()["_parse_figures"]

    assert parse_figures("the sum payable is 1,500.00") == (0, "bad")
    assert parse_figures("the sum payable is 1500.5") == (0, "bad")


def test_a_negative_amount_is_refused():
    parse_figures = _helpers()["_parse_figures"]

    assert parse_figures("the sum payable is -1,500") == (0, "bad")


def test_two_amounts_in_one_sentence_are_not_a_reading():
    parse_figures = _helpers()["_parse_figures"]

    assert parse_figures("the sum payable is 1,500 out of 2,000") == (0, "bad")
    assert parse_figures("no amount here") == (0, "empty")


def test_an_amount_beyond_a_trillion_is_refused():
    parse_figures = _helpers()["_parse_figures"]

    assert parse_figures("the sum is 1,000,000,000,001") == (0, "bad")
    assert parse_figures("the sum is 1,000,000,000,000") == (1000000000000, "ok")


# ------------------------------------------------------------------- the verdicts
def test_the_two_printings_that_agree_are_a_match(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(3, 2))

    assert gate.check("k1", AGREE, "words") == "AGREE"
    assert gate.is_consistent("k1") is True
    assert gate.verdict_of("k1") == "AGREE"
    assert gate.words_of("k1") == "1500"
    assert gate.digits_of("k1") == "1500"
    assert gate.effective_of("k1") == "1500"
    assert gate.source_of("k1") == "both"
    assert gate.governs_of("k1") == "words"
    assert gate.delta_of("k1") == "0"
    assert gate.inputs_of("k1") == "w3:1500|d2:1500"
    assert gate.counts_of("k1") == "1500,1500,0"
    assert gate.unit_count_of("k1") == 4


def test_the_same_note_under_a_words_policy_governs_by_the_words(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(3, 2))

    assert gate.check("k2", SHORT_WORDS, "words") == "DISAGREE"
    assert gate.is_consistent("k2") is False
    assert gate.words_of("k2") == "150000"
    assert gate.digits_of("k2") == "1500"
    assert gate.effective_of("k2") == "150000"
    assert gate.source_of("k2") == "words"
    assert gate.delta_of("k2") == "148500"
    assert gate.counts_of("k2") == "150000,1500,148500"


def test_the_same_note_under_a_digits_policy_governs_by_the_figures(direct_vm,
                                                                   direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(3, 2))

    assert gate.check("k3", SHORT_WORDS, "digits") == "DISAGREE"
    assert gate.is_consistent("k3") is False
    assert gate.effective_of("k3") == "1500"
    assert gate.source_of("k3") == "digits"
    assert gate.governs_of("k3") == "digits"
    assert gate.delta_of("k3") == "148500"


def test_the_difference_keeps_its_sign(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(3, 2))
    text = SHORT_WORDS.replace("one hundred and fifty thousand", "fifteen")

    assert gate.check("k4", text, "words") == "DISAGREE"
    assert gate.words_of("k4") == "15"
    assert gate.digits_of("k4") == "1500"
    assert gate.delta_of("k4") == "-1485"
    assert gate.counts_of("k4") == "15,1500,1485"
    assert gate.effective_of("k4") == "15"


def test_the_short_form_and_the_long_form_are_the_same_amount(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(3, 2))

    assert gate.check("k5", FIFTEEN_HUNDRED, "words") == "AGREE"
    assert gate.is_consistent("k5") is True
    assert gate.counts_of("k5") == "1500,1500,0"


def test_a_note_with_no_spelled_amount_is_not_a_match(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(0, 2))

    assert gate.check("k6", NO_WORDS, "words") == "NO_WORDS"
    assert gate.is_consistent("k6") is False
    assert gate.words_of("k6") == ""
    assert gate.effective_of("k6") == ""
    assert gate.inputs_of("k6") == "w0|d2"


def test_a_note_with_no_figure_is_not_a_match(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(3, 0))

    assert gate.check("k7", AGREE, "words") == "NO_DIGITS"
    assert gate.is_consistent("k7") is False
    assert gate.digits_of("k7") == ""
    assert gate.inputs_of("k7") == "w3|d0"


def test_a_word_sentence_with_no_number_word_is_no_words(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2))

    assert gate.check("k8", AGREE, "words") == "NO_WORDS"


def test_a_figure_sentence_with_no_figure_is_no_digits(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(3, 4))

    assert gate.check("k9", AGREE, "words") == "NO_DIGITS"


def test_a_spelled_amount_with_a_fractional_marker_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(3, 2))
    text = SHORT_WORDS.replace("one hundred and fifty thousand", "one hundred fifty cents")

    assert gate.check("l1", text, "words") == "UNUSABLE"
    assert gate.is_consistent("l1") is False


def test_a_words_sentence_with_no_number_word_is_not_a_reading(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(3, 2))
    text = SHORT_WORDS.replace("one hundred and fifty thousand", "roughly a lot")

    assert gate.check("l1b", text, "words") == "NO_WORDS"


def test_two_spelled_amounts_in_the_words_sentence_are_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(3, 2))
    text = SHORT_WORDS.replace(
        "one hundred and fifty thousand", "one thousand five hundred plus five hundred"
    )

    assert gate.check("l1c", text, "words") == "UNUSABLE"


def test_a_decimal_in_the_figures_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(3, 2))
    text = AGREE.replace("1,500", "1,500.00")

    assert gate.check("l2", text, "words") == "UNUSABLE"


def test_a_negative_amount_in_the_figures_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(3, 2))
    text = AGREE.replace("1,500", "-1,500")

    assert gate.check("l3", text, "words") == "UNUSABLE"


def test_two_amounts_in_the_figure_sentence_are_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(3, 2))
    text = AGREE.replace("is 1,500.", "is 1,500 of 2,000.")

    assert gate.check("l4", text, "words") == "UNUSABLE"


def test_letters_outside_ascii_in_a_compared_sentence_are_unusable(direct_vm,
                                                                  direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(3, 2))
    text = AGREE.replace("one thousand five hundred", "one thousand five hundred \u00e9xactly")

    assert gate.check("l5", text, "words") == "UNUSABLE"


def test_prose_instead_of_findings_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, "The note states an amount twice and the two agree.")

    assert gate.check("l6", AGREE, "words") == "UNUSABLE"
    assert gate.counts_of("l6") == "0,0,0"


def test_a_slot_given_as_text_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, '{"words": "3", "figures": 2}')

    assert gate.check("l7", AGREE, "words") == "UNUSABLE"


def test_a_sentence_outside_the_document_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(3, 9))

    assert gate.check("l8", AGREE, "words") == "UNUSABLE"


def test_a_missing_slot_is_read_as_no_sentence(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, '{"figures": 2}')

    assert gate.check("l9", AGREE, "words") == "NO_WORDS"


def test_a_negative_slot_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, '{"words": 3, "figures": -2}')

    assert gate.check("m1", AGREE, "words") == "UNUSABLE"


def test_both_printings_in_one_sentence_are_read_from_it(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(2, 2))
    text = (
        "This promissory note is issued in London. "
        "The sum payable is 1,500 (one thousand five hundred) in total. "
        "This note is not negotiable."
    )

    assert gate.check("m2", text, "words") == "AGREE"
    assert gate.inputs_of("m2") == "w2:1500|d2:1500"


# ---------------------------------------------------------------------- refusals
def test_an_unknown_case_fails_closed(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    assert gate.is_consistent("never-seen") is False
    assert gate.verdict_of("never-seen") == ""
    assert gate.words_of("never-seen") == ""
    assert gate.digits_of("never-seen") == ""
    assert gate.effective_of("never-seen") == ""
    assert gate.delta_of("never-seen") == ""
    assert gate.counts_of("never-seen") == ""
    assert gate.unit_count_of("never-seen") == 0
    assert gate.unit_text("never-seen", 1) == ""


def test_only_two_policies_are_accepted(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_GOVERNS"):
        gate.check("n1", AGREE, "figures")
    with direct_vm.expect_revert("BAD_GOVERNS"):
        gate.check("n2", AGREE, "Words")


def test_a_text_outside_the_limits_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_TEXT"):
        gate.check("n3", "too short", "words")
    with direct_vm.expect_revert("BAD_TEXT"):
        gate.check("n4", "The sum payable is 1,500. " * 300, "words")


def test_a_document_the_contract_cannot_number_in_full_is_refused(direct_vm,
                                                                 direct_deploy):
    gate = _run(direct_deploy)
    many = "The sum payable is 1,500. " * 61
    with direct_vm.expect_revert("TOO_MANY_UNITS"):
        gate.check("n5", many, "words")


def test_a_case_id_with_spaces_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_CASE_ID"):
        gate.check("two words", AGREE, "words")


def test_a_case_is_checked_once(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(3, 2))
    gate.check("n6", AGREE, "words")
    with direct_vm.expect_revert("CASE_EXISTS"):
        gate.check("n6", AGREE, "words")


def test_a_site_label_outside_the_limits_is_refused(direct_deploy):
    with pytest.raises(Exception):
        direct_deploy("contracts/words_rule.py", "xy")


def test_the_contract_reports_its_own_state(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(3, 2))
    assert gate.site_name() == "notes"
    assert gate.case_count() == 0
    assert gate.config() == "notes|0 cases"

    gate.check("n7", AGREE, "words")

    assert gate.case_count() == 1
    assert gate.config() == "notes|1 cases"
    assert gate.text_of("n7") == AGREE
    assert gate.unit_text("n7", 3) == "in words the same amount reads one thousand five hundred"
    assert gate.unit_text("n7", 99) == ""


# -------------------------------------------------------------------- validators
def test_validator_agrees_on_the_derived_signal(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(3, 2))
    gate.check("p1", AGREE, "words")
    assert direct_vm.run_validator() is True


def test_validator_rejects_a_slot_the_leader_changed(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(3, 2))
    gate.check("p2", AGREE, "words")
    assert direct_vm.run_validator(leader_result={"signal": "OK:w=2|d=3"}) is False


def test_validator_rejects_a_reading_reported_as_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(3, 2))
    gate.check("p3", AGREE, "words")
    assert direct_vm.run_validator(leader_result={"signal": "UNUSABLE"}) is False


def test_validator_rejects_a_payload_without_a_signal(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(3, 2))
    gate.check("p4", AGREE, "words")
    assert direct_vm.run_validator(leader_result={"words": 3}) is False


def test_validator_rejects_a_leader_that_errored(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(3, 2))
    gate.check("p5", AGREE, "words")
    assert direct_vm.run_validator(leader_error=RuntimeError("boom")) is False
