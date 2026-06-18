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
"""Unit tests for the discount code redemption tool."""

from app.agent import DISCOUNT_CODES, redeem_discount_code


def test_redeem_discount_code() -> None:
    # Reset in-memory store before test
    DISCOUNT_CODES["WELCOME50"] = None
    DISCOUNT_CODES["SUMMER20"] = None

    # Test unregistered user ID
    res = redeem_discount_code("unknown_user", "WELCOME50")
    assert res["status"] == "failure"
    assert "not a registered user" in res["message"]

    # Test invalid code
    res = redeem_discount_code("user123", "INVALIDCODE")
    assert res["status"] == "failure"
    assert "invalid" in res["message"]

    # Test successful redemption
    res = redeem_discount_code("user123", "WELCOME50")
    assert res["status"] == "success"
    assert "successfully redeemed" in res["message"]

    # Test double redemption of the same code
    res = redeem_discount_code("user456", "WELCOME50")
    assert res["status"] == "failure"
    assert "already been redeemed" in res["message"]
