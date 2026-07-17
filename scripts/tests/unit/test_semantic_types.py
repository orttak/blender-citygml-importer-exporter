import importlib.util
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def load_module(relative_path: str, module_name: str):
    spec = importlib.util.spec_from_file_location(module_name, ROOT / relative_path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


semantic_types = load_module("shared/semantic_types.py", "semantic_types_under_test")


def resolve(**kwargs):
    return semantic_types.resolve_semantic_type(**kwargs)


def test_explicit_feature_type_resolves_openings_and_preserves_source_feature_type():
    verdict = resolve(source_feature_type="con:WindowSurface", name="Door 1")

    assert verdict.canonical_type == "Window"
    assert verdict.origin == "feature_type"
    assert verdict.source_feature_type == "con:WindowSurface"


def test_priority_chain_keeps_lower_rungs_from_overriding_higher_rungs():
    verdict = resolve(function_value="5030", name="Balcony 1")

    assert verdict.canonical_type == "Chimney"
    assert verdict.origin == "function"


def test_class_beats_conflicting_function_usage_generic_attribute_and_name():
    verdict = resolve(
        class_value="balcony",
        function_value="5030",
        usage_value="door",
        generic_attributes={"semantic_type": "window"},
        name="Chimney 2",
    )

    assert verdict.canonical_type == "Balcony"
    assert verdict.origin == "class"


def test_usage_and_typed_generic_attributes_are_separate_rungs():
    assert resolve(usage_value="door").canonical_type == "Door"

    verdict = resolve(generic_attributes={"detailType": "Balcony"})

    assert verdict.canonical_type == "Balcony"
    assert verdict.origin == "generic_attribute"


def test_tokenized_name_exact_match_accepts_numbered_feature_names():
    assert resolve(name="Chimney 2").canonical_type == "Chimney"
    assert resolve(name="Balcony_01").canonical_type == "Balcony"


def test_tokenized_name_exact_match_rejects_substrings():
    verdict = resolve(name="Chimneysweep Doorway")

    assert verdict.canonical_type == "Unknown"
    assert verdict.origin == "unknown"


def test_tokenized_name_matches_an_unrelated_exact_token_not_the_substring():
    # The ticket's own near-miss example: "chimneysweep" must not substring-match
    # "chimney". It resolves to Door here because "door" is itself a separate,
    # exact token in the name - tokenized matching, not "no match at all".
    verdict = resolve(name="Chimneysweep Door")

    assert verdict.canonical_type == "Door"
    assert verdict.canonical_type != "Chimney"


def test_generic_building_installation_fallback_is_distinct_from_unknown():
    generic = resolve(source_feature_type="bldg:BuildingInstallation", name="North Wall")
    unknown = resolve(source_feature_type="bldg:WallSurface", name="North Wall")

    assert generic.canonical_type == "BuildingInstallation"
    assert generic.origin == "generic"
    assert unknown.canonical_type == "Unknown"
    assert unknown.origin == "unknown"


def test_every_canonical_type_is_reachable():
    cases = [
        ({"source_feature_type": "bldg:Window"}, "Window"),
        ({"source_feature_type": "bldg:Door"}, "Door"),
        ({"class_value": "balcony"}, "Balcony"),
        ({"function_value": "5030"}, "Chimney"),
        ({"source_feature_type": "bldg:BuildingInstallation"}, "BuildingInstallation"),
        ({}, "Unknown"),
    ]

    for kwargs, expected in cases:
        assert resolve(**kwargs).canonical_type == expected


def test_installation_codelist_codes_resolve_through_class_and_function():
    assert resolve(class_value="5010").canonical_type == "Balcony"
    assert resolve(class_value="5010").origin == "class"
    assert resolve(function_value="5030").canonical_type == "Chimney"
    assert resolve(function_value="5030").origin == "function"

    # A code with no canonical mapping (e.g. "other building installation")
    # must not accidentally resolve - it should fall through to later rungs.
    assert resolve(class_value="5070").canonical_type == "Unknown"
