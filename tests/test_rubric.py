import pytest

from rfc.rubric import load_rubric, load_template


@pytest.fixture(scope="module")
def rubric():
    return load_rubric()


def test_four_kings_criteria(rubric):
    assert [c.id for c in rubric.criteria] == [
        "knowledge", "intellectual", "practical", "professional"
    ]


def test_every_criterion_has_every_band(rubric):
    band_ids = [b.id for b in rubric.bands]
    for c in rubric.criteria:
        assert list(c.bands) == band_ids
        assert all(len(d) > 50 for d in c.bands.values())


def test_band_steps_follow_pg_step_scheme(rubric):
    assert rubric.band("B").steps == [68, 65, 62]
    assert rubric.band("B").grade == "Merit"


def test_descriptor_is_verbatim_kings_wording(rubric):
    # spot check against the Level 7 table
    assert rubric.criterion("intellectual").bands["B"].startswith(
        "Takes a critical approach with mostly well-structured convincing arguments"
    )


def test_marker_sets_final_mark():
    overall = {f["field"]: f for f in load_template()["overall"]}
    assert overall["mark_awarded"]["set_by"] == "marker"
