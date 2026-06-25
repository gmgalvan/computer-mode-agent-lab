from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any


BASE_MODEL_ID = "anthropic.claude-sonnet-4-5-20250929-v1:0"
DEFAULT_MODEL_ID = "us.anthropic.claude-sonnet-4-5-20250929-v1:0"


@dataclass(frozen=True)
class BedrockResponse:
    text: str
    raw: dict[str, Any]


@dataclass(frozen=True)
class ImagePoint:
    found: bool
    x: int
    y: int
    reason: str


class BedrockClaudeClient:
    """Small wrapper for calling Claude models through Amazon Bedrock."""

    def __init__(
        self,
        model_id: str | None = None,
        region_name: str | None = None,
    ) -> None:
        try:
            import boto3
        except ImportError as exc:
            raise RuntimeError(
                "boto3 is not installed. Run `uv sync` to install project dependencies."
            ) from exc

        self.model_id = model_id or os.getenv("BEDROCK_MODEL_ID", DEFAULT_MODEL_ID)
        self.region_name = region_name or os.getenv("AWS_REGION") or os.getenv(
            "AWS_DEFAULT_REGION",
            "us-east-1",
        )
        self.client = boto3.client("bedrock-runtime", region_name=self.region_name)

    def chat(
        self,
        prompt: str,
        max_tokens: int = 512,
        temperature: float = 0.2,
    ) -> BedrockResponse:
        response = self.client.converse(
            modelId=self.model_id,
            messages=[
                {
                    "role": "user",
                    "content": [{"text": prompt}],
                }
            ],
            inferenceConfig={
                "maxTokens": max_tokens,
                "temperature": temperature,
            },
        )

        return BedrockResponse(
            text=self._extract_text(response),
            raw=response,
        )

    def find_brackets_center(
        self,
        image_bytes: bytes,
        image_width: int,
        image_height: int,
        instruction: str = "Find the empty square brackets [] in this screenshot.",
    ) -> ImagePoint:
        prompt = (
            f"{instruction}\n\n"
            "Only report found=true if the exact target is clearly visible. "
            "Do not estimate or guess coordinates when the brackets are not visible.\n\n"
            "Return only valid JSON. Do not include markdown or extra text.\n"
            "Use this exact schema:\n"
            "{\n"
            '  "found": true,\n'
            '  "x": 123,\n'
            '  "y": 456,\n'
            '  "reason": "short reason"\n'
            "}\n\n"
            "If you cannot find the brackets, return:\n"
            '{"found": false, "x": 0, "y": 0, "reason": "not found"}\n\n'
            f"The screenshot size is width={image_width}, height={image_height}.\n"
            "The x and y values must be integer image pixel coordinates for the "
            "center point inside the brackets, relative to the top-left corner of "
            "the screenshot. x must be between 0 and width - 1. y must be between "
            "0 and height - 1."
        )
        response = self.client.converse(
            modelId=self.model_id,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "image": {
                                "format": "png",
                                "source": {"bytes": image_bytes},
                            }
                        },
                        {"text": prompt},
                    ],
                }
            ],
            inferenceConfig={
                "maxTokens": 256,
                "temperature": 0,
            },
            toolConfig={
                "tools": [
                    {
                        "toolSpec": {
                            "name": "report_target_coordinates",
                            "description": (
                                "Report whether the requested visual target was found "
                                "and provide its image pixel coordinates."
                            ),
                            "inputSchema": {
                                "json": {
                                    "type": "object",
                                    "properties": {
                                        "found": {"type": "boolean"},
                                        "x": {
                                            "type": "integer",
                                            "minimum": 0,
                                            "maximum": image_width - 1,
                                        },
                                        "y": {
                                            "type": "integer",
                                            "minimum": 0,
                                            "maximum": image_height - 1,
                                        },
                                        "reason": {"type": "string"},
                                    },
                                    "required": ["found", "x", "y", "reason"],
                                }
                            },
                        }
                    }
                ],
                "toolChoice": {
                    "tool": {
                        "name": "report_target_coordinates",
                    }
                },
            },
        )

        data = self._extract_tool_input(response, "report_target_coordinates")
        point = ImagePoint(
            found=bool(data["found"]),
            x=int(data["x"]),
            y=int(data["y"]),
            reason=str(data["reason"]),
        )
        self._validate_image_point(point, image_width, image_height)
        return point

    @staticmethod
    def _extract_text(response: dict[str, Any]) -> str:
        content = response["output"]["message"].get("content", [])
        text_parts = [
            block["text"]
            for block in content
            if isinstance(block, dict) and "text" in block
        ]
        return "\n".join(text_parts)

    @staticmethod
    def _parse_json_object(text: str) -> dict[str, Any]:
        stripped = text.strip()
        if stripped.startswith("```"):
            lines = stripped.splitlines()
            stripped = "\n".join(lines[1:-1]).strip()
            if stripped.startswith("json"):
                stripped = stripped[4:].strip()

        start = stripped.find("{")
        end = stripped.rfind("}")
        if start == -1 or end == -1:
            raise ValueError(f"Bedrock did not return JSON coordinates: {text}")

        return json.loads(stripped[start : end + 1])

    @staticmethod
    def _extract_tool_input(
        response: dict[str, Any],
        tool_name: str,
    ) -> dict[str, Any]:
        content = response["output"]["message"].get("content", [])
        for block in content:
            tool_use = block.get("toolUse") if isinstance(block, dict) else None
            if tool_use and tool_use.get("name") == tool_name:
                tool_input = tool_use.get("input")
                if isinstance(tool_input, dict):
                    return tool_input

        text = BedrockClaudeClient._extract_text(response)
        if text:
            return BedrockClaudeClient._parse_json_object(text)

        raise ValueError(f"Bedrock did not return coordinates with tool {tool_name}")

    @staticmethod
    def _validate_image_point(
        point: ImagePoint,
        image_width: int,
        image_height: int,
    ) -> None:
        if not point.found:
            return

        if point.x < 0 or point.x >= image_width:
            raise ValueError(
                f"Bedrock returned x={point.x}, outside image width={image_width}"
            )
        if point.y < 0 or point.y >= image_height:
            raise ValueError(
                f"Bedrock returned y={point.y}, outside image height={image_height}"
            )
