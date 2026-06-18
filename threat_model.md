# STRIDE Threat Model Assessment: Shopping Assistant

This document presents a systematic threat modeling assessment of the `shopping-assistant` agent application following the STRIDE methodology.

---

## 1. System Boundaries & Data Flows

### Entry Points
*   **FastAPI Endpoint (`app/fast_api_app.py`)**: Exposes the agent runner to HTTP clients.
*   **Root Agent (`app/agent.py`)**: Uses the `gemini-flash-latest` model to parse user queries and orchestrate tool calls.
*   **Tool (`redeem_discount_code`)**: Accepts parameters `user_id` and `code` to perform coupon redemptions.

### Data Storage Layer
*   **In-Memory Store**: Uses global Python dict `DISCOUNT_CODES` and set `REGISTERED_USERS` to track state.

---

## 2. STRIDE Evaluation

| Pillar | Threat Description | Severity | Mitigation Strategy |
| :--- | :--- | :--- | :--- |
| **Spoofing** | A user can supply any registered `user_id` to the agent. The agent will call the redemption tool with that ID without authenticating the caller. | **High** | Authenticate callers using JWTs or session cookies at the API level. Pass the verified identity to the tool via context (e.g. `tool_context.state`) rather than as an LLM-filled parameter. |
| **Tampering** | 1. **Race Conditions**: In a concurrent environment, two requests can concurrently read a code as unredeemed, leading to double redemption.<br>2. **Persistence**: Since state is in-memory, restarting the app resets all coupon redemptions. | **High** | 1. Use a database with transaction isolation (e.g. `SELECT FOR UPDATE` pessimistic locking).<br>2. Use a persistent database (e.g. Cloud SQL or Firestore) instead of an in-memory dictionary. |
| **Repudiation** | Actions are not audit-logged securely. Once a code is redeemed, there is no permanent tamper-proof audit trail of the transaction details. | **Medium** | Implement structured audit logging (e.g., Cloud Logging) that logs the user ID, timestamp, and action securely, separating logs from application state. |
| **Information Disclosure** | 1. **Hardcoded API Key**: The simulated API key `AIzaSyD-mock-key-value-12345` is hardcoded in the codebase.<br>2. **Exceptions**: Unhandled exceptions may expose traceback details via FastAPI. | **High** | 1. Remove hardcoded API keys and read them from environment variables or Google Cloud Secret Manager.<br>2. Configure FastAPI to catch all unhandled exceptions and return sanitized error responses. |
| **Denial of Service** | No rate limiting on the FastAPI endpoint or LLM requests, exposing the agent to API quota exhaustion and resource starvation. | **Medium** | Implement rate limiting at the API Gateway level (e.g., Cloud Armor) or application level (e.g., using `slowapi`). |
| **Elevation of Privilege** | Any unauthenticated user can call the API and trigger privileged actions (like coupon redemption) by claiming a registered user ID. | **High** | Implement Role-Based Access Control (RBAC) and restrict API endpoints to authorized sessions. |

---

## 3. Key Recommendations
1. **Move Identity out of LLM Parameters**: Do not let the LLM parse and pass the `user_id` to the tool. Instead, authenticate the client in the API request, and inject the verified `user_id` from the request session.
2. **Implement Transaction Isolation**: Replace the in-memory dictionary with a persistent database utilizing transactional locking.
3. **Remove Hardcoded Secrets**: Ensure `pyproject.toml` dependencies (`semgrep`, `pre-commit`) are used to scan and prevent commits containing patterns matching `AIzaSy[A-Za-z0-9_\-]*`.
