from graphrag_rt import healthcheck


def test_healthcheck() -> None:
    assert healthcheck() == "ok"
