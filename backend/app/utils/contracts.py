"""Regenerate local schema and REST contract documentation after model changes."""

import json
from pathlib import Path

from app.main import app
from app.models import Base


def generate():
    root = Path(__file__).resolve().parents[3] / "docs"
    root.mkdir(exist_ok=True)
    (root / "openapi.json").write_text(json.dumps(app.openapi(), indent=2) + "\n")
    lines = [
        "# PostgreSQL catalogue",
        "",
        "All tables have a UUID primary key and timezone-aware created_at and updated_at columns. The application sets timestamps in UTC. Financial amounts use integer paise. See the Alembic revision for named indexes, foreign keys, check constraints and compound uniqueness.",
        "",
    ]
    for table in Base.metadata.sorted_tables:
        lines.extend(
            [
                "## " + table.name,
                "",
                "| Column | Type | Nullable | References |",
                "| --- | --- | --- | --- |",
            ]
        )
        for c in table.columns:
            refs = ", ".join(k.target_fullname for k in c.foreign_keys)
            lines.append(f"| {c.name} | {c.type} | {'yes' if c.nullable else 'no'} | {refs} |")
        lines.append("")
    (root / "schema.md").write_text("\n".join(lines))


if __name__ == "__main__":
    generate()
