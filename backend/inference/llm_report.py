import os
import time

from groq import Groq

SYSTEM_PROMPT = (
    "You are a cybersecurity expert analyzing network traffic logs to detect "
    "and report on potential security threats."
)

OBJECTIVE_TEXT = (
    "The analysis aims to detect and classify network anomalies and attacks through "
    "explainability criteria and correlations between network parameters. The report "
    "must determine the presence of attacks, origin, affected nodes, impact, periodicity, "
    "and service disruptions. Additionally, similarity analysis between connections should "
    "reveal behavioral clustering and structural relationships."
)

EXPECTED_OUTPUT_TEXT = (
    "A structured report summarizing network anomalies, attack classification, correlation "
    "patterns, and similarity metrics. The report must provide data-driven insights on attack "
    "validation, propagation, periodicity, and affected services, referencing key metrics."
)

GROQ_MODEL_NAME = "openai/gpt-oss-120b"

_groq_client = None


def _get_groq_client():
    global _groq_client
    if _groq_client is None:
        api_key = os.environ.get("GROQ_API_KEY")
        if not api_key:
            raise RuntimeError("GROQ_API_KEY is not set; on-demand LLM report generation is unavailable.")
        _groq_client = Groq(api_key=api_key)
    return _groq_client


def build_prompt(mode, comm_params, traffic_metrics, attack_label=None, similarity=None, explainability=None):
    import json
    parts = [
        f"Communication Parameters: {json.dumps(comm_params)}.",
        f"Traffic Metrics: {json.dumps(traffic_metrics)}.",
    ]
    if mode in ("int", "adv") and attack_label is not None:
        parts.append(f"Attack Label: {attack_label}.")
    if mode == "adv" and similarity is not None:
        parts.append(f"Similarity Metrics: {similarity}.")
    if mode == "adv" and explainability is not None:
        parts.append(f"Explainability Criteria: {json.dumps(explainability)}.")
    parts.append(f"Objective: {OBJECTIVE_TEXT}")
    parts.append(f"Expected Output: {EXPECTED_OUTPUT_TEXT}")
    return "\n".join(parts)


def call_groq(user_prompt, max_retries=3):
    client = _get_groq_client()
    for attempt in range(max_retries):
        try:
            response = client.chat.completions.create(
                model=GROQ_MODEL_NAME,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.3,
                max_tokens=4096,
                reasoning_effort="low",
            )
            return response.choices[0].message.content
        except Exception as e:
            if attempt == max_retries - 1:
                raise
            time.sleep(2 ** attempt)


def generate_report(record, mode="adv", explanation=None):
    comm_params = {
        "Source Port": record.source_port,
        "Destination Port": record.destination_port,
        "Protocol": record.protocol,
    }
    traffic_metrics = {k: round(float(v), 4) for k, v in record.raw_features.items()}

    explainability = None
    if explanation and explanation.get("lime"):
        explainability = {
            item["feature"]: round(item["weight"], 4)
            for item in explanation["lime"]["top_features"]
        }

    prompt = build_prompt(
        mode, comm_params, traffic_metrics,
        attack_label=record.predicted_category, explainability=explainability,
    )
    return call_groq(prompt)
