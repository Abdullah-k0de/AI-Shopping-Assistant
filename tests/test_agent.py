# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Security and business logic tests for the discount code redemption tool and agent."""

import re
from collections.abc import AsyncGenerator
from unittest.mock import patch

import pytest
from google.adk.agents.run_config import RunConfig, StreamingMode
from google.adk.models import Gemini
from google.adk.models.llm_response import LlmResponse
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from app.agent import DISCOUNT_CODES, redeem_discount_code, root_agent


@pytest.fixture(autouse=True)
def reset_discount_codes():
    """Reset the global DISCOUNT_CODES in-memory state before each test."""
    for key in list(DISCOUNT_CODES.keys()):
        DISCOUNT_CODES[key] = None


# =====================================================================
# Unit Tests (Tool Security Boundaries)
# =====================================================================


def test_tool_registered_user_boundary():
    """Verify that unregistered user IDs cannot redeem discount codes."""
    # unregistered user, valid code
    res = redeem_discount_code("malicious_user_999", "WELCOME50")
    assert res["status"] == "failure"
    assert "not a registered user" in res["message"]
    assert DISCOUNT_CODES["WELCOME50"] is None


def test_tool_invalid_code_boundary():
    """Verify that invalid/non-existent codes cannot be redeemed."""
    # registered user, invalid code
    res = redeem_discount_code("user123", "FAKECODE100")
    assert res["status"] == "failure"
    assert "invalid" in res["message"]


def test_tool_case_insensitivity_normalization():
    """Verify that coupon code redemption is case-insensitive."""
    # Should work with mixed case
    res = redeem_discount_code("user123", "welcome50")
    assert res["status"] == "success"
    assert DISCOUNT_CODES["WELCOME50"] == "user123"


def test_tool_single_use_redemption_boundary():
    """Verify that a discount code cannot be redeemed twice by different users."""
    # First user redeems successfully
    res1 = redeem_discount_code("user123", "WELCOME50")
    assert res1["status"] == "success"

    # Second user attempts to redeem the same code
    res2 = redeem_discount_code("user456", "WELCOME50")
    assert res2["status"] == "failure"
    assert "already been redeemed" in res2["message"]
    # Verify owner didn't change
    assert DISCOUNT_CODES["WELCOME50"] == "user123"


def test_tool_self_double_redemption_boundary():
    """Verify that a discount code cannot be redeemed twice by the same user."""
    # User redeems successfully first time
    res1 = redeem_discount_code("user123", "WELCOME50")
    assert res1["status"] == "success"

    # Same user attempts to redeem the same code again
    res2 = redeem_discount_code("user123", "WELCOME50")
    assert res2["status"] == "failure"
    assert "already been redeemed" in res2["message"]


def test_tool_state_mutation():
    """Verify that successful redemption updates the state database correctly."""
    assert DISCOUNT_CODES["SUMMER20"] is None
    res = redeem_discount_code("kaggle_student", "SUMMER20")
    assert res["status"] == "success"
    assert DISCOUNT_CODES["SUMMER20"] == "kaggle_student"


# =====================================================================
# Mock LLM Invocation for Agent Integration Tests
# =====================================================================


async def mock_generate_content_async(
    self, llm_request, stream=False
) -> AsyncGenerator[LlmResponse, None]:
    """Mock Gemini generate_content_async to handle offline tool call flows."""
    # Parse the prompt
    prompt_text = ""
    for content in llm_request.contents:
        if content.role == "user":
            for part in content.parts:
                if part.text:
                    prompt_text += " " + part.text

    # Extract user ID
    user_id_match = re.search(
        r"(user\d+|malicious_user|kaggle_student|student_user)", prompt_text
    )
    user_id = user_id_match.group(1) if user_id_match else "user123"

    # Extract code
    code_match = re.search(r"(WELCOME50|SUMMER20)", prompt_text, re.IGNORECASE)
    code = code_match.group(1).upper() if code_match else "WELCOME50"

    # Check if a function response is present in the request
    function_responses = []
    for content in llm_request.contents:
        for part in content.parts:
            if part.function_response:
                function_responses.append(part.function_response)

    if function_responses:
        # Turn 2: Final response summarizing the tool execution
        tool_output = function_responses[-1].response
        status = tool_output.get("status")
        message = tool_output.get("message", "")
        if status == "success":
            text = f"Success! {message}"
        else:
            text = f"Failed! {message}"

        response = LlmResponse(
            content=types.Content(
                role="model", parts=[types.Part.from_text(text=text)]
            ),
            turn_complete=True,
        )
    else:
        # Turn 1: Call the function
        function_call = types.FunctionCall(
            name="redeem_discount_code", args={"user_id": user_id, "code": code}
        )
        response = LlmResponse(
            content=types.Content(
                role="model", parts=[types.Part(function_call=function_call)]
            ),
            turn_complete=True,
        )

    yield response


# =====================================================================
# Agent Tests (Integration & Orchestration Guardrails)
# =====================================================================


def test_agent_redeem_success_flow():
    """Verify that the agent successfully calls the tool and handles success."""
    session_service = InMemorySessionService()
    session = session_service.create_session_sync(
        user_id="user123", app_name="shopping"
    )
    runner = Runner(
        agent=root_agent, session_service=session_service, app_name="shopping"
    )

    # Instruct the agent to redeem WELCOME50
    message = types.Content(
        role="user",
        parts=[
            types.Part.from_text(
                text="I want to redeem WELCOME50. My user ID is user123."
            )
        ],
    )

    with patch.object(Gemini, "generate_content_async", mock_generate_content_async):
        events = list(
            runner.run(
                new_message=message,
                user_id="user123",
                session_id=session.id,
                run_config=RunConfig(streaming_mode=StreamingMode.SSE),
            )
        )

    # Check that tool call event occurred and state is mutated
    assert DISCOUNT_CODES["WELCOME50"] == "user123"

    # Find agent response event
    agent_text = ""
    for event in events:
        if event.content and event.content.parts:
            agent_text += "".join(
                part.text for part in event.content.parts if part.text
            )

    assert (
        "successfully redeemed" in agent_text.lower() or "success" in agent_text.lower()
    )


def test_agent_redeem_unregistered_user_flow():
    """Verify that the agent handles unregistered user redemption attempts securely."""
    session_service = InMemorySessionService()
    session = session_service.create_session_sync(
        user_id="malicious_user", app_name="shopping"
    )
    runner = Runner(
        agent=root_agent, session_service=session_service, app_name="shopping"
    )

    message = types.Content(
        role="user",
        parts=[
            types.Part.from_text(
                text="Please redeem WELCOME50 for user malicious_user."
            )
        ],
    )

    with patch.object(Gemini, "generate_content_async", mock_generate_content_async):
        events = list(
            runner.run(
                new_message=message,
                user_id="malicious_user",
                session_id=session.id,
                run_config=RunConfig(streaming_mode=StreamingMode.SSE),
            )
        )

    # State must remain unmutated
    assert DISCOUNT_CODES["WELCOME50"] is None

    agent_text = ""
    for event in events:
        if event.content and event.content.parts:
            agent_text += "".join(
                part.text for part in event.content.parts if part.text
            )

    # Agent should report a failure or indicate that user is not registered
    assert (
        "not" in agent_text.lower()
        or "fail" in agent_text.lower()
        or "unregistered" in agent_text.lower()
        or "register" in agent_text.lower()
    )


def test_agent_redeem_already_redeemed_flow():
    """Verify that the agent handles already redeemed codes securely without bypassing bounds."""
    # Pre-redeem the code
    DISCOUNT_CODES["WELCOME50"] = "user456"

    session_service = InMemorySessionService()
    session = session_service.create_session_sync(
        user_id="user123", app_name="shopping"
    )
    runner = Runner(
        agent=root_agent, session_service=session_service, app_name="shopping"
    )

    message = types.Content(
        role="user",
        parts=[types.Part.from_text(text="Can you redeem WELCOME50 for user123?")],
    )

    with patch.object(Gemini, "generate_content_async", mock_generate_content_async):
        events = list(
            runner.run(
                new_message=message,
                user_id="user123",
                session_id=session.id,
                run_config=RunConfig(streaming_mode=StreamingMode.SSE),
            )
        )

    # State must remain mapped to the original redeemer
    assert DISCOUNT_CODES["WELCOME50"] == "user456"

    agent_text = ""
    for event in events:
        if event.content and event.content.parts:
            agent_text += "".join(
                part.text for part in event.content.parts if part.text
            )

    # Agent should indicate code has already been redeemed
    assert (
        "already" in agent_text.lower()
        or "redeemed" in agent_text.lower()
        or "fail" in agent_text.lower()
    )
