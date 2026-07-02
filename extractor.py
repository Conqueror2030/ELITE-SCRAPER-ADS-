import re
import httpx
import logging

logger = logging.getLogger(__name__)

# Pre-compiled regular expressions for high-velocity in-memory parsing
# Standard email extraction
EMAIL_REGEX = re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')

# WhatsApp links / WA.me
WHATSAPP_REGEX = re.compile(r'https?://(?:wa\.me|api\.whatsapp\.com/send\?phone=)[^\s"\'<>]+')

# Web widget client signatures (Chatbase, SiteGPT, Botpress, Crisp, etc.)
WIDGET_REGEX = re.compile(r'(Chatbase|SiteGPT|Botpress|Crisp|window\.chatBot)', re.IGNORECASE)

# Social handles / LinkedIn profile URLs
LINKEDIN_REGEX = re.compile(r'https?://(?:www\.)?linkedin\.com/(?:in|company)/[^\s"\'<>]+')


async def extract_from_domain(domain_url: str):
    """
    Fetches the public HTML payload of a domain asynchronously and parses it in-memory using regex.
    Returns a dictionary of matched fields if any relevant communication string is found, otherwise None.
    """
    # Simple user-agent to avoid immediate blocking
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36"
    }

    try:
        async with httpx.AsyncClient(verify=False, timeout=10.0) as client:
            response = await client.get(domain_url, headers=headers, follow_redirects=True)
            response.raise_for_status()
            html_content = response.text

            # Evaluate text payload
            contact_communication_string = None
            web_profile_url = None

            # 1. Emails
            email_match = EMAIL_REGEX.search(html_content)
            if email_match:
                contact_communication_string = email_match.group(0)

            # 2. WhatsApp overrides email if present (based on business logic preference, or just pick first)
            wa_match = WHATSAPP_REGEX.search(html_content)
            if wa_match:
                contact_communication_string = wa_match.group(0)

            # 3. Web Widget
            widget_match = WIDGET_REGEX.search(html_content)
            if widget_match and not contact_communication_string:
                contact_communication_string = f"Widget: {widget_match.group(0)}"

            # 4. Social / LinkedIn
            li_match = LINKEDIN_REGEX.search(html_content)
            if li_match:
                web_profile_url = li_match.group(0)

            if contact_communication_string or web_profile_url:
                return {
                    "validation_tag": "REGEX_EXTRACTED",
                    "location_markers": "ON_PAGE_SOURCE",
                    "secondary_identity_name": "Corporate Handle",
                    "contact_communication_string": contact_communication_string,
                    "web_profile_url": web_profile_url
                }

    except httpx.HTTPError as e:
        logger.warning(f"Network error while fetching domain {domain_url}: {e}")
    except Exception as e:
        logger.warning(f"Unexpected error while extracting from {domain_url}: {e}")

    return None
