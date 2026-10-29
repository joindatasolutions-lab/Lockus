"""La tabla publicada debe reflejar los datos del modelo."""

from pathlib import Path

from lockus.ops.costmodel import estimate


def test_ai_table_matches_model() -> None:
    lines = Path("docs/COSTOS.md").read_text(encoding="utf-8").splitlines()
    for scenario in ("0.1x", "1x", "10x"):
        row = next(line for line in lines if line.startswith(f"| {scenario} |"))
        cells = [cell.strip() for cell in row.strip("|").split("|")]
        result = estimate(scenario)
        tokens = result["tokens_per_query"]
        assert isinstance(tokens, dict)
        assert cells == [
            scenario,
            str(result["queries"]),
            str(tokens["input"]),
            str(tokens["cached_input"]),
            str(tokens["output"]),
            result["ai_usd"],
        ]
