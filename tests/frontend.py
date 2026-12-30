"""Submit config-flow forms the way Home Assistant's frontend does."""


def submit(result, edits: dict | None = None) -> dict:
    """The user input the frontend would send for the form in `result`.

    It pre-fills each field from its suggested value or default, applies what
    the user changed, then leaves out every field that ended up empty. That last
    step matters: a cleared field reaches the flow as a missing key, never as "".
    Tests that hand-write the input can't see bugs that depend on it.
    """
    values: dict = {}
    for key in result["data_schema"].schema:
        suggested = (key.description or {}).get("suggested_value")
        if suggested is not None:
            values[key.schema] = suggested
        elif callable(key.default):
            values[key.schema] = key.default()
    values.update(edits or {})
    return {key: value for key, value in values.items() if value not in (None, "")}
