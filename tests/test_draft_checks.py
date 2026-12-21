"""Figures an agent wrote in a mail that no source carries."""
import pytest

from gigamail.core import draft_checks as dc


@pytest.mark.parametrize("text,value", [
    ("14.500", 14500), ("14,500", 14500), ("14 500", 14500), ("1.250,50", 1250.5),
    ("1,250.50", 1250.5), ("64", 64), ("64,5", 64.5), ("64.5", 64.5), ("1.200.000", 1200000),
    ("3,75", 3.75), ("abc", None), ("", None),
])
def test_number_of_reads_italian_and_english_numbers(text, value):
    assert dc.number_of(text) == value


def test_figures_are_money_areas_and_percentages_only():
    text = ("Price: € 14.500, 64 m², 2 units, 1 delivery, rate 3,5%, "
            "delivery on 5 March at 9:00, call 02 1234567, 150 EUR a month, $ 90")
    assert [shown for shown, _ in dc.figures(text)] == [
        "€ 14.500", "64 m²", "3,5%", "150 EUR", "$ 90"]


def test_a_figure_written_twice_is_listed_once():
    assert len(dc.figures("€ 100, then 100 €, then 100,00 EUR")) == 1


def test_a_figure_is_sourced_when_the_same_number_is_in_any_source():
    draft = "The kitchen is 64 m² and costs € 14.500."
    assert dc.unsourced_figures(draft, ["Quote: 14,500 euro", "size 64 sqm"]) == []
    assert dc.unsourced_figures(draft, ["Quote: 14,500 euro"]) == ["64 m²"]
    assert dc.unsourced_figures(draft, []) == ["64 m²", "€ 14.500"]
    assert dc.unsourced_figures(draft, [None, ""]) == ["64 m²", "€ 14.500"]


def test_a_mail_with_no_figures_has_nothing_to_check():
    assert dc.unsourced_figures("Thank you, see you on Thursday at 16:00.", []) == []
    assert dc.figures_warning("See you on Thursday.", []) == ""


def test_the_warning_names_the_figures_in_the_user_language():
    draft = "It costs € 14.500."
    assert dc.figures_warning(draft, ["14.500"]) == ""
    it = dc.figures_warning(draft, [], "it")
    en = dc.figures_warning(draft, [], "en")
    assert "€ 14.500" in it and it.startswith("Cifre che non trovo")
    assert "€ 14.500" in en and en.startswith("Figures I cannot find")


def test_a_long_list_is_cut():
    draft = " ".join(f"{n} EUR" for n in range(101, 111))
    text = dc.figures_warning(draft, [], "en")
    assert "106 EUR" in text and "107 EUR" not in text and "…" in text
