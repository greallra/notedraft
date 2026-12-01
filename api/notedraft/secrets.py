"""On Lambda, load secrets from SSM Parameter Store into the environment at cold start.

Lambda only gets SSM_PREFIX (e.g. /notedraft/) as a plain environment variable; the values stay encrypted in SSM.
Locally SSM_PREFIX isn't set and this does nothing: .env supplies the keys.
"""

import os

# SSM parameter name (after the prefix) -> environment variable the app reads.
NAMES = {
    "notedraft-api-key": "NOTEDRAFT_API_KEY",
    "anthropic-api-key": "ANTHROPIC_API_KEY",
    "groq-api-key": "GROQ_API_KEY",
}


def load_secrets() -> None:
    prefix = os.environ.get("SSM_PREFIX")
    if not prefix:
        return
    import boto3  # built into the Lambda Python runtime; not needed (or installed) locally

    response = boto3.client("ssm").get_parameters(Names=[prefix + n for n in NAMES], WithDecryption=True)
    # Parameters that don't exist (e.g. anthropic-api-key before you buy credits) are simply skipped.
    for p in response["Parameters"]:
        os.environ.setdefault(NAMES[p["Name"].removeprefix(prefix)], p["Value"])
