"""Asks AIs that run on Amazon Bedrock. Only the study uses this, so the website can't spend AWS credits.

It uses the sign-in from `aws login`, so no key is stored in this project.
"""

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from ask import CUT, AskError, StopAsking

REGION = "us-east-1"
TEMPERATURE = 0.7  # set here so that every model gets the same
BUSY = {"ThrottlingException", "ServiceUnavailableException", "InternalServerException", "ModelTimeoutException", "ModelNotReadyException"}


def connect(workers):
    # boto3 waits and tries again by itself when Amazon is busy.
    return boto3.client("bedrock-runtime", region_name=REGION, config=Config(
        max_pool_connections=workers, read_timeout=60, retries={"mode": "standard", "total_max_attempts": 6}))


def ask(client, question, model, limit):
    """Return one answer, with CUT at the end if it reached the limit. Each call is a new chat."""
    try:
        reply = client.converse(modelId=model, messages=[{"role": "user", "content": [{"text": question}]}],
                                inferenceConfig={"maxTokens": limit, "temperature": TEMPERATURE})
    except ClientError as problem:
        error = problem.response["Error"]
        if error["Code"] in BUSY:
            raise AskError(f"Amazon is busy ({error['Code']}).") from None
        raise StopAsking(f"Amazon refused the request: {error['Code']}. {error.get('Message', '')}") from None
    except BotoCoreError as problem:
        # An expired sign-in would fail every question, and a lost connection probably would too.
        raise StopAsking(f"Couldn't use AWS ({type(problem).__name__}). Run `aws login` if the sign-in has expired.") from None

    reason = reply["stopReason"]
    if reason not in ("end_turn", "stop_sequence", "max_tokens"):
        raise StopAsking(f"Amazon stopped an answer itself ({reason}). Look at why before going on.")
    text = "".join(part.get("text", "") for part in reply["output"]["message"]["content"]).strip()
    if not text:
        raise AskError("The AI sent back an empty answer.")
    return text + CUT if reason == "max_tokens" else text
