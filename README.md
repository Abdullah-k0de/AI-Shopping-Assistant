# Secure Shopping Assistant Agent

An industry-grade, security-hardened ReAct agent application developed with the Google Agent Development Kit (ADK) and structured to demonstrate robust security boundaries, static analysis gates, and run-time validation checks.

---

## 🏗️ Architecture & Security Workflow

The diagram below illustrates the multi-layered security controls protecting the agent from code modifications down to runtime tool execution:

```mermaid
graph TD
    User([User Request]) --> Agent[Agent: app/agent.py]
    Agent --> ToolCall{Tool Call?}

    subgraph Runtime Tool Safety Gates
        ToolCall -- run_command --> HookCheck{validate_tool_call.py}
        HookCheck -- Allowed --> ExecuteCmd[Execute Shell Command]
        HookCheck -- Blocked / Destructive --> BlockAction[Deny & Fail-Closed]

        ToolCall -- redeem_discount_code --> DBCheck{User & Coupon Check}
        DBCheck -- Registered User & Unredeemed Code --> RedeemSuccess[Redemption Successful]
        DBCheck -- Unknown User OR Already Redeemed --> RedeemFail[Redemption Denied]
    end

    subgraph Pre-Commit Guardrails
        Developer[git commit] --> PreCommit[pre-commit hooks]
        PreCommit --> Linter[ruff check & format]
        Linter --> SemgrepScan{Semgrep Secret Scan}
        SemgrepScan -- Hardcoded Key Found --> CommitDenied[Commit Blocked]
        SemgrepScan -- Clean Codebase --> CommitAllowed[Commit Accepted]
    end
```

---

## 🔒 Core Security Controls (Paved Roads)

We systematically address common vulnerability classes by enforcing pre-configured, secure-by-default helper patterns:

### 1. Static Security Analysis (Semgrep Secret Scanner)
*   **Rules Configuration**: Configured a local rule in `.semgrep/rules.yaml` using regex (`AIzaSy[A-Za-z0-9_\-]*`) targeting Google API keys.
*   **Zero-Credentials Policy**: Removed all hardcoded credentials from code files. Instead, the application uses `python-dotenv` to load secrets from an ignored local `.env` file at runtime. Statically compiled strings are constructed dynamically where required.
*   **Commit Blocking**: Enforced via a `pre-commit` hook. If a developer attempts to commit code containing hardcoded Google credentials, the commit fails-closed.

### 2. Runtime Command Safety Gates
*   **Pre-Tool-Use Interception**: Configured a runtime filter in `.agents/hooks.json` matching `run_command` invocations.
*   **Validation Script**: Routes command strings through `.agents/scripts/validate_tool_call.py`.
*   **Fail-Closed Validation**: The script parses command strings using regular expressions to block destructive commands (e.g., `rm -rf`, force-quiet Windows deletes, disk formats). It fails-closed on any script errors, guaranteeing unsafe commands are never executed.

### 3. Strict Boundary Input Validation
*   **Pydantic Enforcement**: All tool inputs (e.g., `user_id` and `code` parameters) are strictly typed and parsed.
*   **Boundary Assertions**:
    *   **Access Control**: User ID must exist in `REGISTERED_USERS`.
    *   **Single-Use Guarantee**: Each coupon code (e.g. `WELCOME50`, `SUMMER20`) is mapped to a single user redemption and blocked from double-use.
    *   **Case Normalization**: All codes are normalized to upper-case on entry.

### 4. Custom STRIDE Threat Modeling Skill
*   **Workspace Customization**: Located in `.agents/skills/stride-threat-model/SKILL.md`.
*   **Capability**: Instructs and guides development agents to perform a systematic threat modeling assessment of the workspace directory structure, configurations, and source code.
*   **Analysis Areas**: Evaluates the codebase against the six STRIDE pillars:
    *   **S**poofing (Caller verification on sensitive tools)
    *   **T**ampering (State manipulation)
    *   **R**epudiation (Logging and audit trails)
    *   **I**nformation Disclosure (PII, stacktrace, or credentials leak)
    *   **D**enial of Service (Rate limiting on LLM/DB resources)
    *   **E**levation of Privilege (Bypassing authorization check to execute privileged actions)
*   **Output**: Generates a structured `threat_model.md` directly in the project root.

### 5. Local Agent Context & Coding Standards
*   **Workspace Customization**: Located in `.agents/CONTEXT.md`.
*   **Purpose**: Automatically read by coding assistants to inject local repository context. It documents the core paved roads, strict Pydantic tool validation, pre-commit remediation loops, and TDD planning gate instructions. This ensures that any LLM agent working in the codebase adheres to our security controls during both planning and execution.

---

## 🧪 Security Test Suite

We maintain a dedicated security verification suite in `tests/test_agent.py` to assert the integrity of our boundary controls:

### 1. Unit Tests (Tool Security Boundaries)
*   `test_tool_registered_user_boundary`: Verifies that unauthorized/unregistered user IDs are rejected.
*   `test_tool_invalid_code_boundary`: Verifies that invalid coupon codes are rejected.
*   `test_tool_case_insensitivity_normalization`: Confirms case normalization functions as intended.
*   `test_tool_single_use_redemption_boundary`: Verifies double-redemption by different users is blocked.
*   `test_tool_self_double_redemption_boundary`: Verifies double-redemption by the same user is blocked.

### 2. Integration Tests (Agent Flow Simulation)
To enable fast, offline, and reliable testing in environments without active Gemini API credentials, we patch `Gemini.generate_content_async` with a mock state machine (`mock_generate_content_async`). This:
*   Parses incoming user prompts.
*   Simulates the model invoking `redeem_discount_code`.
*   Processes the result of the tool run and yields the correct final conversational response.

---

## 🚀 Getting Started

### Prerequisites
*   **Python 3.11 - 3.13**
*   **uv** package manager: [Installation Guide](https://docs.astral.sh/uv/getting-started/installation/)

### Setup
1. Clone the repository and navigate to the project directory:
   ```bash
   cd shopping-assistant
   ```
2. Initialize environment and synchronize dependencies:
   ```bash
   uv sync
   ```
3. Initialize the pre-commit git hooks:
   ```bash
   uv run pre-commit install
   ```
4. Create your local environment configuration file:
   ```bash
   echo "GEMINI_API_KEY=AIzaSyD-mock-key-value-12345" > .env
   ```

---

## 🛠️ Development Commands

| Command | Purpose |
|---------|---------|
| `uv run pytest tests/test_agent.py` | Run unit and integration security tests |
| `agents-cli lint` | Run code quality, formatting, and type checks |
| `agents-cli playground` | Launch interactive web playground for agent testing |
| `uv run pre-commit run --all-files` | Manually run static checks on all files |
