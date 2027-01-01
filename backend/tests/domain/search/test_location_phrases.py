"""The text of an offer: when it clearly says no to the person's country (RF-10 to RF-14)."""

import pytest

from job_helper.domain.search.location_phrases import text_says_no

# The person works from Poland unless a test says otherwise.
PL = "PL"


def says_no(description: str, work_country: str = PL, title: str = "Backend Developer") -> bool:
    return text_says_no(title, description, work_country)


@pytest.mark.parametrize(
    "description",
    [
        # RF-10, English: each phrase followed by a place.
        "Applicants must be based in Germany.",
        "Candidates must be located in Germany.",
        "Candidates must live in Germany.",
        "You must reside in Germany.",
        "Only open to candidates in Germany.",
        "Only open to candidates based in Germany.",
        "Only open to candidates located in Germany.",
        # RF-10, Spanish.
        "Imprescindible residir en Alemania.",
        "Imprescindible vivir en Alemania.",
        "Obligatorio residir en Alemania.",
        "Debes residir en Alemania.",
        "Debe residir en Alemania.",
        "Solo para residentes en Alemania.",
        "Solo para residentes de Alemania.",
        # RF-10, the "only" forms: "residents of ... only" and "... only" / "solo ...", with a
        # word about the job or the place in the same sentence (RF-12).
        "Residents of Germany only.",
        "Remote, Germany only.",
        "The role is for Germany only.",
    ],
)
def test_clear_no(description: str) -> None:
    # Scenario 4: the person is in Poland and the text names Germany.
    assert says_no(description) is True


@pytest.mark.parametrize(
    "description",
    [
        "Must be based in the United States.",
        "Must be based in US.",
        "Must be based in U.S.",
        "Must be based in UK.",
        "Debes residir en EE. UU.",
        "Debes residir en Estados Unidos.",
        "Must be based in Germany, Spain or Italy.",
        "Must be based in Germany and Spain.",
        "Must be based in Germany/Spain.",
        "Must be based in Germany or Spain.",
        "Solo para residentes en Alemania o España.",
        "Must be based in Germany. Interviews in English.",
        "MUST BE BASED IN GERMANY.",
        "must be based in germany.",
        "Must be based in Germany, Spain and Italy.",
        "Must be based in Germany and Spain. Hybrid work.",
        "Must be based in Germany.",
        # RF-12: "only" followed by candidates, applicants, residents or punctuation.
        "Germany only candidates can apply.",
        "Remote, Germany only, apply now.",
        "Open to applicants within Germany only.",
        # RF-14: "U.S." inside a sentence; its dots do not end it.
        "Must be based in the U.S. or Canada.",
    ],
)
def test_clear_no_with_several_places_and_short_forms(description: str) -> None:
    # RF-11 and RF-14: a list of places read together, and short forms with dots.
    # The last one only adds a sentence that names nothing else, so it is a clear no as well.
    assert says_no(description) is True


def test_a_clear_no_for_the_germany_worker_is_not_a_no() -> None:
    # A person who works from Germany is welcome when the text names Germany.
    assert says_no("Must be based in Germany.", work_country="DE") is False


def test_the_title_is_read_too() -> None:
    assert says_no("We build APIs.", title="Backend Developer - must be based in Germany") is True


@pytest.mark.parametrize(
    "description",
    [
        # Scenario 5: sentences that do not clearly say no.
        "You do not need to be based in Germany.",
        "You don't need to be based in Germany.",
        "Right to work in Germany.",
        "Must be based in Berlin.",
        "Must be based in Germany or Poland.",
        "Must be based in Germany or nearby.",
        "Our Cyprus office location only.",
        "Ideally you must be based in Germany.",
        "Preferably based in Germany.",
        "Germany preferred.",
        # RF-13: the place is Georgia, which is also a state of the United States.
        "Must be based in Georgia.",
        # RF-13: the same sentence says the whole world.
        "Must be based in Germany, anywhere in the world.",
        "Must be based in Germany, worldwide.",
        # RF-12: a sentence about an office, the company, its team or its clients.
        "Our office is in Germany only.",
        "Our company is based in Germany only.",
        "Our headquarters are in Germany only.",
        "Our team is in Germany only.",
        "Our clients are in Germany only.",
        "Benefits for Germany only.",
        "Oficina en Alemania solo.",
        "Sede en Alemania solo.",
        # RF-11: a city is not a place, and the text names no place right next to the phrase.
        "Must be based in a city in Germany.",
        "Must live in Munich.",
        # A permit to work, and a time zone, never leave an offer out.
        "Work permit: Germany only.",
        "Time zone: Germany only.",
        # Lower case "us" is not the country.
        "Candidates must be based in us.",
        # The list names the person's country too.
        "Must be based in Germany, Poland or Spain only.",
        "Residents of Germany or Poland only.",
    ],
)
def test_not_a_clear_no(description: str) -> None:
    assert says_no(description) is False


@pytest.mark.parametrize(
    ("description", "expected"),
    [
        ("We have candidates based in Germany.", False),
        ("Only open to candidates based in Germany.", True),
    ],
)
def test_candidates_based_in_needs_the_only_form(description: str, expected: bool) -> None:
    assert says_no(description) is expected


@pytest.mark.parametrize(
    "description",
    [
        "EU only.",
        "Remote: EU only.",
        "Residents of the EU only.",
        "Must be based in the EU.",
        "Must be based in Europe.",
        "Debes residir en la UE.",
        "Must be based in the European Union.",
        "Must be based in the EEA.",
        "Solo UE.",
        "Must be based in Germany, Poland or Spain only.",
    ],
)
def test_eu_is_europe(description: str) -> None:
    # Scenario 6 and RF-14: a person in Poland is inside "EU", "UE", "EEA" and "European Union".
    assert says_no(description) is False


@pytest.mark.parametrize(
    ("description", "expected"),
    [
        # RF-12: "EU only." alone has no word about the job or the place; with one it counts.
        ("EU only.", False),
        ("Remote: EU only.", True),
    ],
)
def test_eu_only_is_a_clear_no_for_a_person_outside_the_eu(
    description: str, expected: bool
) -> None:
    assert says_no(description, work_country="US") is expected


@pytest.mark.parametrize(
    "description",
    [
        # Scenario 20 and RF-12: the "only" form says something else than where the job is.
        "Salary range: Germany only.",
        "Salary band for Germany only",
        "Salary in euro for Germany only.",
        "Pay for work in Germany only.",
        "Holidays: Germany only.",
        "Parental leave (Germany only)",
        "Parental leave for residents of Germany only",
        "Parental leave: Germany only.",
        "Leave for Germany only.",
        "Benefits: 25 days, Germany only.",
        "Pension: Germany only",
        "Equity: US only.",
        "Equity (US only)",
        "Relocation to Germany only.",
        "Relocation package for Germany only.",
        "Visa sponsorship: Germany only.",
        "Work permit: Germany only.",
        "Working hours: Germany only.",
        "Time zone: Germany only.",
        "Office: Germany only.",
        "Clients: Germany only.",
        "Clients in Germany only.",
        "Team: Germany only.",
        "Tools: Germany only.",
        "Products for Germany only.",
        "Hybrid. Office in Germany only.",
        "Remote work from Germany only, in the office.",
        # RF-12 and RF-13: a name before "time" or "hours", a list with a number, a preference.
        "Germany only time zone",
        "Germany only hours",
        "Germany only, 3-month probation.",
        "Germany only, preferred.",
        "Not Germany only.",
        "Salary: 50k, Germany only.",
    ],
)
def test_only_form_about_a_benefit_or_a_topic_stays(description: str) -> None:
    # Scenario 20: the offer for Germany stays, with a notice, when the "only" form is about pay,
    # benefits, leave, relocation, permits, time zones, hours, offices, clients or tools.
    assert says_no(description) is False


@pytest.mark.parametrize(
    "description",
    [
        # Scenario 20: the "only" forms about where the job is leave the offer out.
        "Location: Germany only.",
        "Ubicación: solo España",
        "Ubicación: solo España.",
        "Remote (Germany only)",
        "Remote (Germany only).",
        "This is a fully remote role, Germany only.",
        "Open to Germany only.",
        "Open to residents of Germany only.",
        "Residents of Germany only.",
        # RF-12: "hiring" is a word about the job, and "in" is a small word.
        "Hiring in Germany only.",
        # Two sentences: the second one is the clear no, or a clear no after another sentence.
        "Location: Germany only. Equity: US only.",
        "Equity: US only. Location: Germany only.",
        "Benefits: 25 days. Location: Germany only.",
        "Time zone: CET. Location: Germany only.",
        # List items, headings, brackets and bold, next to a word about the place.
        "- Location: Germany only",
        "Location (Germany only)",
        "Location: [Germany only]",
        "Location: **Germany only**",
        "Location: Germany only!",
        "Location: Germany only;",
        "Location: Germany only.\nSalary: 50k.",
    ],
)
def test_only_form_about_where_the_job_is_leaves_out(description: str) -> None:
    # Scenario 20: the person works from Poland and the offer is for Germany.
    assert says_no(description) is True


@pytest.mark.parametrize(
    "description",
    [
        # RF-12: the sentence has no word about the job or the place, or a word outside the table.
        "Germany only.",
        "Solo Alemania.",
        "Sólo España.",
        "For Germany only.",
        "We use Python. Germany only.",
        "Salary: 50k. Germany only.",
        "- Germany only",
        "(Germany only)",
        # A heading on its own line ends the sentence, so "Germany only" is read alone.
        "Location\nGermany only",
        "Location\n\nGermany only.",
        # Scenario 20: "we" is not in the table, so these are not a clear no.
        "We work in Germany only.",
        "We are hiring in Germany only.",
    ],
)
def test_only_form_without_a_word_about_the_job_is_not_a_clear_no(description: str) -> None:
    assert says_no(description) is False


@pytest.mark.parametrize(
    ("title", "description", "expected"),
    [
        # Scenario 20: the title counts the "only" form alone; the description does not.
        ("Developer (Germany only)", "Germany only.", True),
        ("Developer", "Germany only.", False),
        ("Developer", "Hiring in Germany only.", True),
    ],
)
def test_the_title_counts_the_only_form_alone(title: str, description: str, expected: bool) -> None:
    assert text_says_no(title, description, PL) is expected


@pytest.mark.parametrize(
    "title",
    [
        # Scenario 20: in the title, the "only" forms are enough, whatever the other words.
        "Developer (US only)",
        "Developer - Location: Germany only",
        "Developer (Germany only)",
        "Remote (Germany only)",
        "Developer - Sólo España",
    ],
)
def test_only_form_in_the_title_leaves_out(title: str) -> None:
    assert text_says_no(title, "We build APIs.", PL) is True


@pytest.mark.parametrize(
    "description",
    [
        # Known gap, found by the tester in round 5: a heading or a semicolon ends the sentence
        # (shared/text.py, _SENTENCE_BREAK), so the words of the heading are not read with the
        # "only" form. Spec RF-12 asks for every other word of the sentence to be about the job.
        "Parental leave\nGermany only",
        "Parental leave\n- Germany only",
        "Benefits\n\n- 30 days\n- Germany only",
        "Salary: 50k; Germany only",
    ],
)
def test_a_heading_or_a_semicolon_does_not_make_a_clear_no(description: str) -> None:
    assert says_no(description) is False


@pytest.mark.parametrize(
    "description",
    [
        # Scenario 22 and RF-14, English: the word right before the phrase speaks of something
        # else than the person, so the phrase does not count.
        "Our office must be located in Germany.",
        "Our offices must be based in Germany.",
        "Our headquarters must be based in Germany.",
        "Our company must be based in Germany.",
        "Your work permit must be located in Germany.",
        "Your visa must be located in Germany.",
        "Your time zone must be located in Germany.",
        "Your timezone must be based in Germany.",
        "Working hours must be located in Germany.",
        # RF-14, Spanish: the same words, in their Spanish forms.
        "Tu oficina debe residir en Alemania.",
        "Vuestras oficinas debe residir en Alemania.",
        "La sede debe residir en Alemania.",
        "Nuestra empresa debe residir en Alemania.",
        "Permiso de trabajo obligatorio residir en Alemania.",
        "El visado debe residir en Alemania.",
        "Tu zona horaria debe residir en Alemania.",
        "Tu huso horario debe residir en Alemania.",
        "Tu horario debe residir en Alemania.",
    ],
)
def test_words_about_something_else_stay(description: str) -> None:
    # Scenario 22: the person works from Poland and the text does not clearly say no.
    assert says_no(description) is False


@pytest.mark.parametrize(
    "description",
    [
        # Scenario 22 and RF-14, English: the word is not right before the phrase, so it counts.
        "You must be based in Germany, near our office.",
        "Our office is in Spain. Candidates must be located in Germany.",
        "Our office in Spain must be based in Germany.",
        "Hours: 9 to 5. Candidates must be based in Germany.",
        # RF-14, Spanish: the same rule with the Spanish forms.
        "Debes residir en Alemania, cerca de nuestra oficina.",
        "Nuestra oficina está en España. Debes residir en Alemania.",
        "Nuestra oficina en España debe residir en Alemania.",
    ],
)
def test_phrase_without_a_word_about_something_else_is_a_clear_no(description: str) -> None:
    # Scenario 22: the word is not right before the phrase, so the offer for Germany is left out.
    assert says_no(description) is True


@pytest.mark.parametrize(
    "title",
    [
        # RF-14: an "only" form in the title does not count when a word about something else is
        # in the title, in English or in Spanish.
        "Developer (time zone: Germany only)",
        "Developer (timezone: Germany only)",
        "Developer (visa: Germany only)",
        "Developer (office: Germany only)",
        "Developer (work permit: Germany only)",
        "Developer (residents of Germany only, company benefits)",
        "Desarrollador (zona horaria: solo Alemania)",
        "Desarrollador (huso horario: solo Alemania)",
        "Desarrollador (horario: solo Alemania)",
        "Desarrollador (oficina: solo Alemania)",
    ],
)
def test_words_about_something_else_in_the_title_stay(title: str) -> None:
    assert text_says_no(title, "We build APIs.", PL) is False


@pytest.mark.parametrize(
    "title",
    [
        # RF-12 and RF-14: the same "only" forms without a word about something else still count.
        "Developer (residents of Germany only)",
        "Developer (Germany only)",
        "Desarrollador (solo Alemania)",
    ],
)
def test_only_form_in_the_title_without_those_words_leaves_out(title: str) -> None:
    assert text_says_no(title, "We build APIs.", PL) is True
