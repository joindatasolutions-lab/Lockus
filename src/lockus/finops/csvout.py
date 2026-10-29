"""CSV output with stable columns and no byte order mark."""

import csv
from io import StringIO


def render(rows: list[dict[str, object]], costs: bool) -> str:
    columns = ["date", "kind", "category", "direction", "quantity"]
    if costs:
        columns += ["cost_estimated_usd", "cost_status"]
    buffer = StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()
