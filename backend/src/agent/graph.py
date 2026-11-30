"""Tutor agent backed by an Azure OpenAI deployment in Microsoft Foundry."""

from __future__ import annotations

import os

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_openai import ChatOpenAI

load_dotenv()


def v1_base_url(url: str) -> str:
    """Return the OpenAI v1-compatible base URL for an Azure OpenAI endpoint."""
    url = url.rstrip("/")
    return url if url.endswith("/openai/v1") else url + "/openai/v1"


model = ChatOpenAI(
    model=os.environ["AZURE_OPENAI_DEPLOYMENT"],
    base_url=v1_base_url(os.environ["AZURE_OPENAI_ENDPOINT"]),
    api_key=os.environ["AZURE_OPENAI_API_KEY"],
    # This deployment rejects function tools on Chat Completions while reasoning is on.
    use_responses_api=True,
    store=False,
    include=["reasoning.encrypted_content"],
)

graph = create_agent(
    model=model,
    tools=[],
    system_prompt=(
        "You are a patient Socratic maths tutor for secondary-school students. "
        "Help the student reason towards the answer with short, targeted "
        "questions instead of giving the solution straight away."
    ),
    name="tutor",
)
