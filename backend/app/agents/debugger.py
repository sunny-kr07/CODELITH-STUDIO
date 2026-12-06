import os
import logging

from pydantic import BaseModel

from app.core.config import settings

logger = logging.getLogger(__name__)


class RepairDiagnosis(BaseModel):
    root_cause: str
    evidence: list[str]
    repair_request: str
    stop_reason: str | None = None


async def diagnose_test_failure(
    task: str,
    test_command: str,
    stdout: str,
    stderr: str,
    repair_cycles: int,
) -> RepairDiagnosis:
    api_key = settings.google_api_key or os.environ.get("GOOGLE_API_KEY")
    if not api_key or settings.model_provider.lower() != "google":
        return RepairDiagnosis(
            root_cause="Hosted model not configured",
            evidence=[
                f"Test command: {test_command}",
                stderr[:1000] or stdout[:1000] or "No test output captured",
            ],
            repair_request="Review the test evidence and provide a constrained workspace patch.",
        )

    try:
        from google import genai
        from google.genai import types

        prompt = (
            "You are CODELITH STUDIO's Debugger. Return only JSON with "
            '{"root_cause":"...","evidence":[],"repair_request":"...","stop_reason":null}. '
            "Diagnose only from the evidence. Do not propose shell commands or external writes. "
            f"Task: {task}. Test command: {test_command}. Repair cycle: {repair_cycles}. "
            f"Stdout: {stdout[:4000]}. Stderr: {stderr[:4000]}"
        )
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=settings.gemma_model_id,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0,
                response_mime_type="application/json",
            ),
        )
        return RepairDiagnosis.model_validate_json((response.text or "").strip())
    except Exception as exc:
        logger.warning("Debugger diagnosis failed (error_type=%s)", type(exc).__name__)
        return RepairDiagnosis(
            root_cause=f"Diagnosis unavailable: {type(exc).__name__}",
            evidence=[stderr[:1000] or stdout[:1000] or "No test output captured"],
            repair_request="Preserve the failure and request human diagnosis.",
            stop_reason="Provider diagnosis failed.",
        )
