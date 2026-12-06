import hashlib
import json
import os
from app.api.schemas import Plan
from app.core.config import settings


def create_fallback_plan(task: str, acceptance: list[str], project_name: str) -> Plan:
    return Plan(
        objective=task,
        assumptions=[f"Changes are limited to the {project_name} workspace.", "Existing project conventions will be preserved."],
        impacted_files=[],
        steps=[
            "Inspect the relevant project structure and existing implementation.",
            "Implement the requested behavior with focused, typed changes.",
            "Add or update focused tests for acceptance criteria.",
            "Run the configured test and lint commands.",
        ],
        risks=["Repository context may be incomplete until a source archive or repository is connected."],
        test_strategy="Run the project test command and verify each acceptance criterion independently.",
    )


def plan_hash(plan: Plan) -> str:
    payload = plan.model_dump_json(exclude_none=True)
    return hashlib.sha256(payload.encode()).hexdigest()


async def generate_plan(task: str, acceptance: list[str], project_name: str) -> tuple[Plan, int]:
    api_key = settings.google_api_key or os.environ.get("GOOGLE_API_KEY")
    if not api_key or settings.model_provider.lower() != "google":
        return create_fallback_plan(task, acceptance, project_name), 1

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        prompt = (
            "You are CODELITH STUDIO's Planner. Return only a JSON object matching this shape: "
            '{"objective":"...","assumptions":[],"impacted_files":[],"steps":[],"risks":[],"test_strategy":"..."}. '
            f"Project: {project_name}. Task: {task}. "
            f"Acceptance criteria: {json.dumps(acceptance, ensure_ascii=True)}"
        )
        response = client.models.generate_content(
            model=settings.gemma_model_id,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0,
                response_mime_type="application/json",
            ),
        )
        text = (response.text or "").strip()
        return Plan.model_validate_json(text), 1
    except Exception as exc:
        plan = create_fallback_plan(task, acceptance, project_name)
        plan.assumptions.append(
            f"Hosted model unavailable: {type(exc).__name__}. Deterministic fallback plan used."
        )
        plan.risks.append("Plan quality was not model-validated because the provider request failed.")
        return plan, 1
