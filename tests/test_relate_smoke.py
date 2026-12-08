"""Smoke tests for the embedded Relate database dependency."""

import relate


def test_relate_creates_and_queries_a_graph(tmp_path):
    database = tmp_path / "smoke.rl"

    with relate.connect(str(database)) as connection:
        connection.execute(
            "CREATE (app:Application {name: 'ActPath'}), "
            "(law:Act {name: 'EU AI Act'}), "
            "(app)-[:EXPLAINS]->(law)"
        )
        result = connection.execute(
            "MATCH (app:Application)-[:EXPLAINS]->(law:Act) "
            "RETURN app.name AS application, law.name AS act"
        ).single()

    assert result["application"] == "ActPath"
    assert result["act"] == "EU AI Act"
    assert database.exists()
