"""Writes the contract of the API, from which the web generates its types.

Run it with: uv run python -m rag_system.export_openapi
"""

import json

from rag_system.api import create_app
from rag_system.settings import ROOT, ApiSettings

CONTRACT = ROOT / "api" / "openapi.json"


def build_contract() -> str:
    app = create_app(ApiSettings(llm_key="", llm_model=""))
    return json.dumps(app.openapi(), indent=2) + "\n"


if __name__ == "__main__":
    CONTRACT.write_text(build_contract(), encoding="utf-8", newline="\n")
