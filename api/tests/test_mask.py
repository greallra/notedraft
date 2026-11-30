import pytest

from notedraft.mask import mask_phi, unmask

# --- Client name ---


def test_masks_client_name_everywhere_any_case():
    masked, mapping = mask_phi("45 min w/ Jamie. jamie mands 8/10. JAMIE's mom present.", "Jamie")
    assert masked == "45 min w/ [CLIENT]. [CLIENT] mands 8/10. [CLIENT]'s mom present."
    assert mapping == {"[CLIENT]": "Jamie"}


def test_name_only_matches_whole_words():
    masked, _ = mask_phi("Al also played with Alan.", "Al")
    assert masked == "[CLIENT] also played with Alan."


def test_name_with_regex_characters_and_spaces_is_safe():
    masked, _ = mask_phi("Worked with Mary-Kate today.", " Mary-Kate ")
    assert masked == "Worked with [CLIENT] today."


def test_empty_client_name_masks_no_name():
    masked, mapping = mask_phi("Session with Jamie.", "  ")
    assert masked == "Session with Jamie."
    assert "[CLIENT]" not in mapping


def test_name_not_in_text_is_not_in_mapping():
    _, mapping = mask_phi("No names here.", "Jamie")
    assert mapping == {}


# --- Dates ---


@pytest.mark.parametrize(
    "date",
    [
        "3/5/2024",
        "03/05/24",
        "3-5-2024",
        "03.05.2024",
        "2024-03-05",
        "March 5",
        "March 5, 2024",
        "Mar 5th 2024",
        "Sept. 12",
        "5 March 2024",
        "5th of March",
        "March 2024",
        "May 3",
        "december 1",
    ],
)
def test_masks_dates(date):
    masked, mapping = mask_phi(f"DOB {date}, seen today.", "")
    assert masked == "DOB [DATE_1], seen today."
    assert mapping == {"[DATE_1]": date}


@pytest.mark.parametrize(
    "text",
    [
        "mands 8/10 independent",
        "tacts 6/10, 3/4 prompted",
        "45 min session, 3 units",
        "she may 2 more trials",
        "ran 10:30-11:15",
    ],
)
def test_leaves_session_data_alone(text):
    masked, mapping = mask_phi(text, "")
    assert masked == text
    assert mapping == {}


# --- Phones, emails, IDs ---


@pytest.mark.parametrize(
    "phone",
    ["555-123-4567", "(555) 123-4567", "555.123.4567", "555 123 4567", "+1 555 123 4567", "1-555-123-4567", "555-1234"],
)
def test_masks_phones(phone):
    masked, mapping = mask_phi(f"Mom's cell: {phone}.", "")
    assert masked == "Mom's cell: [PHONE_1]."
    assert mapping == {"[PHONE_1]": phone}


def test_masks_emails():
    masked, mapping = mask_phi("Send to jamie.smith+aba@example.co.uk please", "Jamie")
    assert masked == "Send to [EMAIL_1] please"
    assert mapping == {"[EMAIL_1]": "jamie.smith+aba@example.co.uk"}  # name inside the email isn't double-masked


@pytest.mark.parametrize("id_", ["12345678", "A1234567", "MRN0042319"])
def test_masks_long_ids(id_):
    masked, mapping = mask_phi(f"Member ID {id_}.", "")
    assert masked == "Member ID [ID_1]."
    assert mapping == {"[ID_1]": id_}


def test_short_numbers_are_not_ids():
    masked, _ = mask_phi("Code 97153, 3 units, 12345.", "")
    assert masked == "Code 97153, 3 units, 12345."


# --- Numbering and round trip ---


def test_repeated_values_share_a_placeholder_and_distinct_ones_are_numbered():
    masked, mapping = mask_phi("Seen 3/5/2024 and 3/12/2024, next 3/5/2024.", "")
    assert masked == "Seen [DATE_1] and [DATE_2], next [DATE_1]."
    assert mapping == {"[DATE_1]": "3/5/2024", "[DATE_2]": "3/12/2024"}


def test_round_trip_restores_original():
    text = (
        "45 min w/ Jamie on 3/5/2024. Jamie mands 8/10 indep. DOB March 4, 2019. "
        "Mom (555) 123-4567, mom@example.com. Member ID A1234567."
    )
    masked, mapping = mask_phi(text, "Jamie")
    for secret in ["Jamie", "3/5/2024", "March 4, 2019", "123-4567", "mom@example.com", "A1234567"]:
        assert secret not in masked
    assert "8/10" in masked
    assert unmask(masked, mapping) == text


def test_unmask_works_on_model_output_that_reorders_placeholders():
    _, mapping = mask_phi("Jamie seen 3/5/2024, call 555-123-4567.", "Jamie")
    output = "S: Caregiver reachable at [PHONE_1]. O: On [DATE_1], [CLIENT] completed 8/10 mands."
    assert unmask(output, mapping) == "S: Caregiver reachable at 555-123-4567. O: On 3/5/2024, Jamie completed 8/10 mands."


def test_unmask_leaves_unknown_placeholders_and_other_brackets():
    assert unmask("[CLIENT] and [DATE_9] and [note]", {"[CLIENT]": "Jamie"}) == "Jamie and [DATE_9] and [note]"


# --- Other people (named after a relationship word) ---


def test_sibling_named_after_relationship_word_is_masked_everywhere():
    text = "45 min w/ Ava. sister Mia joined; Ava took turns w/ Mia 4/6."
    masked, mapping = mask_phi(text, "Ava")

    assert masked == "45 min w/ [CLIENT]. sister [PERSON_1] joined; [CLIENT] took turns w/ [PERSON_1] 4/6."
    assert mapping == {"[CLIENT]": "Ava", "[PERSON_1]": "Mia"}


def test_several_people_are_numbered_in_order_and_matched_in_any_case():
    masked, mapping = mask_phi("Dad Tom called. Grandma's friend Rosa-Lee came; rosa-lee helped.", "")

    assert masked == "Dad [PERSON_1] called. Grandma's friend [PERSON_2] came; [PERSON_2] helped."
    assert mapping == {"[PERSON_1]": "Tom", "[PERSON_2]": "Rosa-Lee"}


@pytest.mark.parametrize("text", ["sister joined for the game", "mom present last 10 min", "dad called to reschedule"])
def test_lowercase_word_after_relationship_is_not_a_name(text):
    assert mask_phi(text, "") == (text, {})


def test_client_is_never_also_a_person():
    masked, mapping = mask_phi("sister Ava played w/ Ava", "Ava")
    assert masked == "sister [CLIENT] played w/ [CLIENT]"
    assert "[PERSON_1]" not in mapping


def test_person_round_trip():
    text = "sister Mia and dad Tom joined Ava."
    masked, mapping = mask_phi(text, "Ava")
    assert unmask(masked, mapping) == text
