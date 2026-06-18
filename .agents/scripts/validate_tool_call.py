import json
import re
import sys


def main():
    try:
        # Read the input payload from stdin
        input_data = sys.stdin.read()
        if not input_data.strip():
            print(json.dumps({"decision": "deny", "reason": "Empty input payload"}))
            return

        data = json.loads(input_data)
        tool_call = data.get("toolCall", {})
        tool_name = tool_call.get("name")
        args = tool_call.get("args", {})

        if tool_name == "run_command":
            cmd = args.get("CommandLine", "")

            # Normalize whitespace and lowercase the command for check
            clean_cmd = re.sub(r"\s+", " ", cmd.strip().lower())

            # Regex patterns matching destructive command variants
            destructive_patterns = [
                r"rm\s+-rf\s+/",  # rm -rf /
                r"rm\s+-rf\s+\*",  # rm -rf *
                r"rm\s+-rf\s+\.",  # rm -rf .
                r"rm\s+-rf\s+\\\*",  # rm -rf \*
                r"del\s+.*\/f.*\/q.*\/s",  # Windows del force quiet subdirs
                r"del\s+.*\/s.*\/q.*\/f",
                r"format\s+[c-z]:",  # formatting drive
            ]

            for pattern in destructive_patterns:
                if re.search(pattern, clean_cmd):
                    print(
                        json.dumps(
                            {
                                "decision": "deny",
                                "reason": f"Execution blocked: Command '{cmd}' contains potentially destructive operations.",
                            }
                        )
                    )
                    return

        # If not blocked, allow the command execution
        print(json.dumps({"decision": "allow"}))

    except Exception as e:
        # Fail-closed in case of any parsing or run errors
        print(
            json.dumps(
                {
                    "decision": "deny",
                    "reason": f"Validation script execution error: {e!s}",
                }
            )
        )


if __name__ == "__main__":
    main()
