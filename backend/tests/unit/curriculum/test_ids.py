from studyhelp.curriculum.ids import class_of_topic, is_grade_scoped, qualified_topic, topic_slug
from studyhelp.db.repositories.curriculum_repository import skill_id_for


def test_grade_scoped_ids() -> None:
    assert is_grade_scoped("c07.simple_equations")
    assert not is_grade_scoped("fractions_addition")
    assert not is_grade_scoped("c7.x")
    assert class_of_topic("c12.integrals") == 12
    assert class_of_topic("decimals") is None
    assert topic_slug("c09.polynomials") == "polynomials"
    assert qualified_topic(6, "fractions") == "c06.fractions"


def test_skill_ids() -> None:
    assert skill_id_for("fractions_addition", 5) == "c05.fractions_addition"
    assert skill_id_for("c08.algebra_play", 8) == "c08.algebra_play"
