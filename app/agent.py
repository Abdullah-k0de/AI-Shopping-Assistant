# ruff: noqa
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

import datetime
from zoneinfo import ZoneInfo

from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.models import Gemini
from google.genai import types

import os
import google.auth
from dotenv import load_dotenv

load_dotenv()

try:
    _, project_id = google.auth.default()
    os.environ["GOOGLE_CLOUD_PROJECT"] = project_id
except Exception:
    os.environ["GOOGLE_CLOUD_PROJECT"] = "mock-project-id"

os.environ["GOOGLE_CLOUD_LOCATION"] = "global"
os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "False"

# In-memory database of registered users and discount code status
REGISTERED_USERS = {"user123", "user456", "kaggle_student", "student_user"}

# Coupon codes mapping: code -> redeemed_by (None if not redeemed yet)
DISCOUNT_CODES = {
    "WELCOME50": None,
    "SUMMER20": None,
}


def redeem_discount_code(user_id: str, code: str) -> dict:
    """Redeems a single-use discount code for a registered user.

    Args:
        user_id: The registered user ID redeeming the code.
        code: The discount code to redeem (e.g. WELCOME50, SUMMER20).

    Returns:
        A dictionary with 'status', 'message', and optional details.
    """
    code_upper = code.upper()
    if user_id not in REGISTERED_USERS:
        return {
            "status": "failure",
            "message": f"User ID '{user_id}' is not a registered user.",
        }

    if code_upper not in DISCOUNT_CODES:
        return {"status": "failure", "message": f"Discount code '{code}' is invalid."}

    redeemed_by = DISCOUNT_CODES[code_upper]
    if redeemed_by is not None:
        return {
            "status": "failure",
            "message": f"Discount code '{code}' has already been redeemed by user '{redeemed_by}'.",
        }

    # Mark as redeemed
    DISCOUNT_CODES[code_upper] = user_id
    return {
        "status": "success",
        "message": f"Discount code '{code}' successfully redeemed for user '{user_id}'.",
    }


root_agent = Agent(
    name="root_agent",
    model=Gemini(
        model="gemini-2.5-flash",
        api_key=os.environ["GEMINI_API_KEY"],

        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction="You are a helpful AI shopping assistant for a retail store. You can help users with shopping queries and assist them in redeeming single-use discount codes (like WELCOME50 and SUMMER20) using the redeem_discount_code tool. Ensure you ask for their registered user ID and the code they want to redeem.",
    tools=[redeem_discount_code],
)

app = App(
    root_agent=root_agent,
    name="app",
)
