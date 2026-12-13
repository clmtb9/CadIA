"""Generate JSON Schema and TypeScript definitions from the Pydantic contracts."""

import json
from pathlib import Path
from typing import Any

from contracts.plan import ContractSchemas


def typescript_type(schema: dict[str, Any]) -> str:
    if "$ref" in schema:
        return schema["$ref"].rsplit("/", 1)[-1]
    if "const" in schema:
        return json.dumps(schema["const"], ensure_ascii=False)
    if "enum" in schema:
        return " | ".join(json.dumps(value, ensure_ascii=False) for value in schema["enum"])
    if "anyOf" in schema:
        return " | ".join(typescript_type(item) for item in schema["anyOf"])
    kind = schema.get("type")
    if kind == "object":
        required = set(schema.get("required", []))
        fields = [
            f"{json.dumps(name)}{' ' if name in required else '?'}: {typescript_type(value)};"
            for name, value in schema.get("properties", {}).items()
        ]
        return "{ " + " ".join(fields) + " }"
    if kind == "array":
        return f"Array<{typescript_type(schema['items'])}>"
    if kind in ("integer", "number"):
        return "number"
    if kind == "string":
        return "string"
    if kind == "boolean":
        return "boolean"
    if kind == "null":
        return "null"
    raise ValueError(f"Schéma JSON non pris en charge : {schema}")


def generate() -> tuple[str, str]:
    schema = ContractSchemas.model_json_schema()
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    schema_json = json.dumps(schema, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    definitions = schema["$defs"]
    lines = ["// Généré par python -m contracts.generate. Ne pas modifier manuellement."]
    for name, definition in sorted(definitions.items()):
        lines.append(f"export type {name} = {typescript_type(definition)};")
    lines.append(f"export type ContractSchemas = {typescript_type(schema)};")
    return schema_json, "\n".join(lines) + "\n"


def main() -> None:
    output = Path(__file__).parent / "generated"
    output.mkdir(exist_ok=True)
    schema, types = generate()
    (output / "protocol.schema.json").write_text(schema, encoding="utf-8")
    (output / "protocol.ts").write_text(types, encoding="utf-8")


if __name__ == "__main__":
    main()
