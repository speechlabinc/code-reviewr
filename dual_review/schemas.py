"""JSON schemas for structured outputs from the Agent SDK.

These schemas are passed to the SDK's ``output_format`` parameter to get
validated, parsed JSON directly from the arbiter and debate agents.
"""

from __future__ import annotations

ARBITER_OUTPUT_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "metadata": {
            "type": "object",
            "properties": {
                "timestamp": {"type": "string"},
                "codebase_id": {"type": "string"},
                "reviewer_models": {
                    "type": "array",
                    "items": {"type": "string"},
                },
            },
            "required": ["timestamp", "codebase_id", "reviewer_models"],
        },
        "product_context": {"type": "string"},
        "system_architecture": {
            "type": "object",
            "properties": {
                "summary": {"type": "string"},
                "components": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "responsibility": {"type": "string"},
                            "dependencies": {
                                "type": "array",
                                "items": {"type": "string"},
                            },
                        },
                    },
                },
            },
            "required": ["summary"],
        },
        "data_model": {
            "type": "object",
            "properties": {
                "summary": {"type": "string"},
                "entities": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "storage": {"type": "string"},
                            "relationships": {"type": "string"},
                        },
                    },
                },
            },
            "required": ["summary"],
        },
        "ai_pipeline": {
            "type": "object",
            "properties": {
                "summary": {"type": "string"},
                "stages": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "description": {"type": "string"},
                            "models_used": {
                                "type": "array",
                                "items": {"type": "string"},
                            },
                        },
                    },
                },
            },
            "required": ["summary"],
        },
        "roadmap_alignment": {
            "type": "object",
            "properties": {
                "summary": {"type": "string"},
                "supporting": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "conflicting": {
                    "type": "array",
                    "items": {"type": "string"},
                },
            },
            "required": ["summary"],
        },
        "documentation_gaps": {
            "type": "array",
            "items": {"type": "string"},
        },
        "recommended_fixes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "area": {"type": "string"},
                    "severity": {
                        "type": "string",
                        "enum": ["low", "medium", "high", "critical"],
                    },
                    "recommendation": {"type": "string"},
                },
                "required": ["area", "recommendation"],
            },
        },
        "open_questions": {
            "type": "array",
            "items": {"type": "string"},
        },
    },
    "required": [
        "metadata",
        "product_context",
        "system_architecture",
        "data_model",
        "ai_pipeline",
        "roadmap_alignment",
        "documentation_gaps",
        "recommended_fixes",
        "open_questions",
    ],
}

DEBATE_TURN_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "analysis": {"type": "string"},
        "agreements": {
            "type": "array",
            "items": {"type": "string"},
        },
        "disagreements": {
            "type": "array",
            "items": {"type": "string"},
        },
        "converged": {"type": "boolean"},
        "convergence_summary": {
            "type": "object",
            "properties": {
                "architecture_and_data_model": {"type": "string"},
                "ai_pipeline": {"type": "string"},
            },
        },
    },
    "required": ["analysis", "agreements", "disagreements", "converged"],
}
