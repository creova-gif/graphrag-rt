from evals.reliability import SCENARIOS, run_reliability


def test_every_scenario_passes() -> None:
    results = run_reliability()
    assert results["all_passed"], results


def test_corruption_rejection_catches_all_mutants() -> None:
    results = run_reliability()
    s = results["scenarios"]["corruption_rejection"]
    assert s["checks"] == 6
    assert s["rate"] == 1.0


def test_malformed_ingest_handles_all_cases() -> None:
    results = run_reliability()
    s = results["scenarios"]["malformed_ingest"]
    assert s["checks"] == 8
    assert s["rate"] == 1.0


def test_scenario_registry_matches_report() -> None:
    results = run_reliability()
    assert set(results["scenarios"]) == set(SCENARIOS)
