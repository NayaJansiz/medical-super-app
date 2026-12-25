from app.scripts.export_openapi import OPENAPI_FILE, render


def test_exported_api_description_is_current() -> None:
    assert OPENAPI_FILE.read_text(encoding="utf-8") == render(), (
        "The API changed. Run `make api-types` and commit the result."
    )
