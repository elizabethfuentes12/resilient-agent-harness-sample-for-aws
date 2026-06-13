"""Flexible model provider for the demos — one line, two backends.

Lets you run every demo on either:
  - Amazon Bedrock with OpenAI's open-weight gpt-oss models (default, no OpenAI key
    needed; gpt-oss-120b/20b are available in Bedrock with automatic access), or
  - OpenAI directly with your own API key.

Switch with the MODEL_BACKEND env var (or the `backend` argument). The agent code
never changes — only the model provider does, which is the whole point of Strands'
provider-agnostic design.

    MODEL_BACKEND=bedrock   uv run test_subgoal_planning.py   # default
    MODEL_BACKEND=openai    uv run test_subgoal_planning.py
"""

import os


def get_model(backend: str | None = None):
    """Return a Strands model. backend: 'bedrock' (default) or 'openai'.

    Reads MODEL_BACKEND / MODEL_ID from the environment when args are omitted, so a
    single .env switches the whole repo between Bedrock and OpenAI.
    """
    backend = (backend or os.environ.get("MODEL_BACKEND", "bedrock")).lower()

    if backend == "openai":
        # Direct OpenAI: requires OPENAI_API_KEY. Get one at
        # https://platform.openai.com/api-keys and put it in a .env file.
        if not os.environ.get("OPENAI_API_KEY"):
            raise ValueError(
                "MODEL_BACKEND=openai but OPENAI_API_KEY is not set. "
                "Get a key at https://platform.openai.com/api-keys and add it to .env, "
                "or use MODEL_BACKEND=bedrock to run on Amazon Bedrock instead."
            )
        # Using the OpenAI-compatible interface via the Strands SDK (not direct OpenAI usage)
        from strands.models.openai import OpenAIModel

        model_id = os.environ.get("MODEL_ID", "gpt-4o-mini")
        return OpenAIModel(model_id=model_id)

    if backend == "bedrock":
        # Amazon Bedrock running OpenAI's open-weight gpt-oss model. No OpenAI key
        # needed; uses your AWS credentials (region via AWS_REGION, default us-west-2).
        from strands.models import BedrockModel

        model_id = os.environ.get("MODEL_ID", "openai.gpt-oss-120b-1:0")
        region = os.environ.get("AWS_REGION", "us-west-2")
        return BedrockModel(model_id=model_id, region_name=region)

    raise ValueError(
        f"Unknown MODEL_BACKEND '{backend}'. Use 'bedrock' (default) or 'openai'."
    )
