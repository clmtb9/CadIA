import json
import os
import re
import ssl
import time
import urllib.parse
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Protocol

from contracts.beam import BeamCreateContract, Point3DModel


@dataclass(frozen=True)
class CoreResponse:
    intent: str
    proposed_beam: BeamCreateContract | None = None
    message: str = ""
    hypotheses: tuple[str, ...] = ()
    needs_clarification: bool = False


class AIProvider(Protocol):
    def propose(self, request: str, context: dict[str, object]) -> CoreResponse:
        """Return a validated structured proposal or a clarification."""

    def stream_propose(self, request: str, context: dict[str, object]) -> Iterator[str]:
        """Yield text fragments and leave final JSON parsing to the provider."""


class DeterministicProvider:
    """Deterministic provider used for tests and as a local fallback."""

    last_usage: dict[str, int] = {}

    def propose(self, request: str, context: dict[str, object]) -> CoreResponse:
        text = request.lower().strip()
        if "poutre" not in text:
            return CoreResponse(
                intent="unsupported",
                message="Je ne peux pas encore modéliser cette demande. Pour l'instant, seules les poutres simples sont prises en charge.",
                needs_clarification=True,
            )

        section_match = re.search(
            r"(\d+(?:[.,]\d+)?)\s*[x×]\s*(\d+(?:[.,]\d+)?)",
            text,
        )
        if section_match is None:
            return CoreResponse(
                intent="clarification",
                message="Quelle largeur × hauteur souhaitez-vous pour la poutre ?",
                needs_clarification=True,
            )

        width = float(section_match.group(1).replace(",", "."))
        height = float(section_match.group(2).replace(",", "."))
        length_mm = 8000.0
        units_declared = False

        length_match = re.search(
            r"(?:de\s+|longueur\s+)(\d+(?:[.,]\d+)?)\s*(mm|cm|m|mètres?|metres?)",
            text,
        )
        if length_match is None:
            length_match = re.search(
                r"(\d+(?:[.,]\d+)?)\s*(mm|cm)\b",
                text,
            )
        if length_match is None:
            length_match = re.search(
                r"(\d+(?:[.,]\d+)?)\s*(mètres?|metres?|m)\b",
                text,
            )
        if (length_match is not None and "sans longueur" not in text
                and "de section" not in text and "-" not in text):
            length = float(length_match.group(1).replace(",", "."))
            unit = length_match.group(2)
            if unit == "cm":
                length_mm = length * 10
            elif unit in ("m", "mètre", "mètres", "metre", "metres"):
                length_mm = length * 1000
            else:
                length_mm = length
            units_declared = True

        beam = BeamCreateContract(
            width=width,
            height=height,
            p1=Point3DModel(x=0.0, y=0.0, z=0.0),
            p2=Point3DModel(x=length_mm, y=0.0, z=0.0),
            p3=Point3DModel(x=0.0, y=200.0, z=0.0),
            material="C24",
        )
        return CoreResponse(
            intent="create_beam",
            proposed_beam=beam,
            message="Plan proposé. Les hypothèses sont visibles et peuvent être modifiées.",
            hypotheses=("Longueur exprimée en millimètres après confirmation.",),
            needs_clarification=not units_declared,
        )

    def stream_propose(self, request: str, context: dict[str, object]) -> Iterator[str]:
        response = self.propose(request, context)
        self.last_usage = {
            "input_tokens": max(1, len(request) // 4),
            "output_tokens": max(1, len(response.message) // 4),
        }
        if response.proposed_beam is not None:
            payload = {
                "intent": "create_beam",
                "length_mm": response.proposed_beam.p2.x,
                "width_mm": response.proposed_beam.width,
                "height_mm": response.proposed_beam.height,
                "material": response.proposed_beam.material,
                "hypotheses": list(response.hypotheses),
                "needs_clarification": response.needs_clarification,
            }
        else:
            payload = {
                "intent": "unsupported",
                "message": response.message,
                "hypotheses": list(response.hypotheses),
                "needs_clarification": True,
            }
        text = json.dumps(payload, ensure_ascii=False)
        yield text[: max(1, len(text) // 2)]
        yield text[max(1, len(text) // 2):]


class GeminiProvider:
    """Gemini REST provider. The API key is read only from the server environment."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str = "gemini-3.5-flash-lite",
        timeout_seconds: float = 20.0,
        retries: int = 2,
    ) -> None:
        if api_key is None:
            api_key = os.environ.get("GEMINI_API_KEY")
        if api_key is None:
            env_file = Path(".env")
            if env_file.exists():
                for line in env_file.read_text(encoding="utf-8").splitlines():
                    if line.startswith("GEMINI_API_KEY="):
                        candidate = line.split("=", 1)[1].strip().strip('"').strip("'")
                        if candidate and candidate != "replace_with_server_side_gemini_api_key":
                            api_key = candidate
                        break
        self.api_key = api_key
        self.model = os.environ.get("GEMINI_MODEL", model)
        self.timeout_seconds = timeout_seconds
        self.retries = retries
        self.last_usage: dict[str, int] = {}

    def propose(self, request: str, context: dict[str, object]) -> CoreResponse:
        if not self.api_key:
            return CoreResponse(
                intent="ai_unavailable",
                message="Le fournisseur IA n'est pas configuré. Utilisez le formulaire de paramètres.",
                needs_clarification=True,
            )

        prompt = (
            "Tu es CadIA Core. Tu proposes des opérations, sans calculer la géométrie. "
            "Si des unités ou paramètres essentiels manquent, demande une clarification. "
            "Retourne uniquement un objet JSON avec les clés intent, length_mm, width_mm, "
            "height_mm, material, hypotheses et needs_clarification. Les unités internes sont mm."
        )
        payload = {
            "contents": [{"parts": [{"text": prompt + "\n\nContexte: " + json.dumps(context, ensure_ascii=False) +
                                   "\n\nDemande: " + request}]}],
            "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
        }
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent?key={urllib.parse.quote(self.api_key, safe='')}"
        )
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        raw = None
        last_http_error: urllib.error.HTTPError | None = None
        for attempt in range(self.retries + 1):
            try:
                context_ssl = ssl.create_default_context()
                with urllib.request.urlopen(
                    req,
                    timeout=self.timeout_seconds,
                    context=context_ssl,
                ) as response:
                    raw = json.loads(response.read().decode("utf-8"))
                break
            except urllib.error.HTTPError as exc:
                last_http_error = exc
                if exc.code not in (429, 500, 502, 503, 504) or attempt >= self.retries:
                    raise RuntimeError(f"E_AI_UNAVAILABLE: fournisseur Gemini HTTP {exc.code}") from exc
                time.sleep(0.5 * (attempt + 1))
            except urllib.error.URLError as exc:
                if attempt >= self.retries:
                    raise RuntimeError("E_AI_UNAVAILABLE: fournisseur Gemini inaccessible") from exc
                time.sleep(0.5 * (attempt + 1))

        if raw is None:
            if last_http_error is not None:
                raise RuntimeError(
                    f"E_AI_UNAVAILABLE: fournisseur Gemini HTTP {last_http_error.code}"
                )
            raise RuntimeError("E_AI_UNAVAILABLE: fournisseur Gemini inaccessible")

        usage_metadata = raw.get("usageMetadata", {}) if isinstance(raw, dict) else {}
        self.last_usage = {
            "input_tokens": int(usage_metadata.get("promptTokenCount", 0)),
            "output_tokens": int(usage_metadata.get("candidatesTokenCount", 0)),
        }

        try:
            text = raw["candidates"][0]["content"]["parts"][0]["text"]
            result = json.loads(text)
        except (KeyError, IndexError, json.JSONDecodeError, TypeError) as exc:
            raise RuntimeError("E_AI_INVALID_OUTPUT: réponse Gemini invalide") from exc

        intent = result.get("intent")
        if intent != "create_beam":
            return CoreResponse(
                intent=str(intent or "unsupported"),
                message=str(result.get("message", "Informations insuffisantes.")),
                hypotheses=tuple(str(item) for item in result.get("hypotheses", [])),
                needs_clarification=True,
            )

        beam = BeamCreateContract(
            width=float(result["width_mm"]),
            height=float(result["height_mm"]),
            p1=Point3DModel(x=0.0, y=0.0, z=0.0),
            p2=Point3DModel(x=float(result["length_mm"]), y=0.0, z=0.0),
            p3=Point3DModel(x=0.0, y=float(result["width_mm"]), z=0.0),
            material=str(result.get("material") or "C24"),
        )
        return CoreResponse(
            intent="create_beam",
            proposed_beam=beam,
            message="Plan proposé par Gemini. Vérifiez les hypothèses avant approbation.",
            hypotheses=tuple(str(item) for item in result.get("hypotheses", [])),
            needs_clarification=bool(result.get("needs_clarification", False)),
        )

    def stream_propose(self, request: str, context: dict[str, object]) -> Iterator[str]:
        if not self.api_key:
            yield json.dumps({
                "intent": "ai_unavailable",
                "message": "Le fournisseur IA n'est pas configuré.",
                "hypotheses": [],
                "needs_clarification": True,
            }, ensure_ascii=False)
            return

        prompt = (
            "Tu es CadIA Core. Tu proposes des opérations, sans calculer la géométrie. "
            "Si des unités ou paramètres essentiels manquent, demande une clarification. "
            "Retourne uniquement un objet JSON avec les clés intent, length_mm, width_mm, "
            "height_mm, material, hypotheses et needs_clarification. Les unités internes sont mm."
        )
        payload = {
            "contents": [{"parts": [{"text": prompt + "\n\nContexte: " + json.dumps(context, ensure_ascii=False) +
                                   "\n\nDemande: " + request}]}],
            "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
        }
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:streamGenerateContent?alt=sse&key="
            f"{urllib.parse.quote(self.api_key, safe='')}"
        )
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Accept": "text/event-stream"},
            method="POST",
        )

        try:
            context_ssl = ssl.create_default_context()
            with urllib.request.urlopen(
                req,
                timeout=self.timeout_seconds,
                context=context_ssl,
            ) as response:
                buffer = ""
                for raw_line in response:
                    line = raw_line.decode("utf-8", errors="replace").strip()
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if not data:
                        continue
                    try:
                        event = json.loads(data)
                        usage_metadata = event.get("usageMetadata", {})
                        if usage_metadata:
                            self.last_usage = {
                                "input_tokens": int(usage_metadata.get("promptTokenCount", 0)),
                                "output_tokens": int(usage_metadata.get("candidatesTokenCount", 0)),
                            }
                        fragment = event["candidates"][0]["content"]["parts"][0].get("text", "")
                    except (json.JSONDecodeError, KeyError, IndexError, TypeError):
                        continue
                    if fragment:
                        buffer += fragment
                        if len(buffer) <= 20_000:
                            yield fragment
                        else:
                            raise RuntimeError("E_PAYLOAD_TOO_LARGE: réponse IA dépassant 20 Ko")
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"E_AI_UNAVAILABLE: fournisseur Gemini HTTP {exc.code}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError("E_AI_UNAVAILABLE: fournisseur Gemini inaccessible") from exc
