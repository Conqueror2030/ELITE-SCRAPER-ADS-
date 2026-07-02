import os
import json
import logging
import asyncio
from duckduckgo_search import AsyncDDGS
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

logger = logging.getLogger(__name__)

class EnrichmentSchema(BaseModel):
    decision_maker_name: str | None = Field(default=None, description="The name of the decision maker or executive")
    executive_email: str | None = Field(default=None, description="The email address of the executive or corporate contact")
    linkedin_url: str | None = Field(default=None, description="The LinkedIn profile URL of the company or executive")

async def perform_cognitive_enrichment(company_name: str):
    """
    Fallback routine:
    1. Search DuckDuckGo for top 4 snippets.
    2. Process snippets via Gemini to extract structured contact data.
    """
    if not company_name:
        return None

    query = f'"{company_name}" corporate contact email LinkedIn'
    snippets = []

    # 1. Fetch search snippets
    try:
        # Use AsyncDDGS for native non-blocking async network I/O
        async with AsyncDDGS() as ddgs:
            results = await ddgs.atext(query, max_results=4)
            snippets = [r.get("body", "") for r in results if "body" in r]
    except Exception as e:
        logger.warning(f"DuckDuckGo search failed for {company_name}: {e}")
        return None

    if not snippets:
        return None

    combined_text = "\n".join(snippets)

    # 2. Invoke Gemini GenAI
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        logger.error("GEMINI_API_KEY environment variable is not set. Cannot run fallback.")
        return None

    try:
        # The new standard GenAI client
        # https://github.com/google/gemini-python
        client = genai.Client(api_key=api_key)

        prompt = (
            f"Analyze the following search snippets for {company_name} and extract the "
            f"decision_maker_name, executive_email, and linkedin_url if present.\n\n"
            f"Snippets:\n{combined_text}"
        )

        # Native structured outputs with native async IO client
        response = await client.aio.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=EnrichmentSchema,
            )
        )

        if response.text:
            data = json.loads(response.text)

            return {
                "validation_tag": "LLM_OSINT_FALLBACK",
                "location_markers": "WEB_SEARCH_SNIPPETS",
                "secondary_identity_name": data.get("decision_maker_name"),
                "contact_communication_string": data.get("executive_email"),
                "web_profile_url": data.get("linkedin_url")
            }

    except Exception as e:
        logger.warning(f"Gemini API enrichment failed for {company_name}: {e}")

    return None
