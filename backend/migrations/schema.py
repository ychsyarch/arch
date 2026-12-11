import sqlalchemy as sa


def uses_catalog_schema(connection) -> bool:
    inspector = sa.inspect(connection)
    if not inspector.has_table("works"):
        return False

    columns = {column["name"] for column in inspector.get_columns("works")}
    return {"work_id", "display_name", "work_details"}.issubset(columns) and (
        "id" not in columns
    )
