import pytest

from app.pipeline.extract import extract_min_years, extract_salary_lpa, extract_skills, is_remote


@pytest.mark.parametrize(
    "text,expected",
    [
        ("We need 2+ years of experience with Python", 2),
        ("1-3 years of relevant experience", 1),
        ("1 to 4 yrs experience in backend", 1),
        ("Minimum 3 years of professional experience", 3),
        ("3+ years in backend; 5 years experience preferred", 3),
        ("Founded 12 years ago. Requires 2 years experience.", 2),
        ("No number here", None),
    ],
)
def test_min_years(text, expected):
    assert extract_min_years(text) == expected


def test_skills_use_aliases_and_boundaries():
    s = extract_skills("Strong in Golang, Postgres, k8s and Node.js. JavaScript a plus. C++ nice to have.")
    assert {"go", "postgresql", "kubernetes", "node.js", "javascript", "c++"} <= set(s)
    assert "java" not in s  # must not match inside "JavaScript"


def test_salary():
    assert extract_salary_lpa("CTC ₹12-18 LPA") == 12
    assert extract_salary_lpa("Rs 9 lakhs per annum") == 9
    assert extract_salary_lpa("competitive pay") is None


def test_remote():
    assert is_remote("Remote - India")
    assert is_remote("Pune", "This is a work from home role")
    assert not is_remote("Pune", "Onsite in Pune")
