import os
import httpx
import logging
from database import insert_ingestion_targets

logger = logging.getLogger(__name__)

async def fetch_meta_graph_data():
    """
    Connects to Meta Graph API /ads_archive to fetch data.
    Reads access token and parameters from environment variables.
    """
    access_token = os.environ.get("META_ACCESS_TOKEN")
    if not access_token:
        logger.error("META_ACCESS_TOKEN is not set in environment.")
        return

    # Basic configuration from environment or defaults
    api_version = os.environ.get("META_API_VERSION", "v19.0")
    search_terms = os.environ.get("META_SEARCH_TERMS", "software")
    ad_reached_countries = os.environ.get("META_AD_REACHED_COUNTRIES", "['US']")
    ad_active_status = os.environ.get("META_AD_ACTIVE_STATUS", "ACTIVE")

    url = f"https://graph.facebook.com/{api_version}/ads_archive"

    params = {
        "access_token": access_token,
        "search_terms": search_terms,
        "ad_reached_countries": ad_reached_countries,
        "ad_active_status": ad_active_status,
        "fields": "page_name,ad_snapshot_url,page_profile_uri"
    }

    targets = []

    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            data = response.json()

            # Parse responses
            # Expected payload: data["data"] -> List of JSON objects
            for ad in data.get("data", []):
                target_name = ad.get("page_name")
                resource_url = ad.get("page_profile_uri")
                domain_path = ad.get("ad_snapshot_url")

                # We can do minimal processing if needed, but basically storing straight away
                if target_name and domain_path:
                    targets.append((target_name, resource_url, domain_path))

    except httpx.HTTPError as e:
        logger.error(f"HTTP error occurred while fetching Meta Graph Data: {e}")
    except Exception as e:
        logger.error(f"Unexpected error while fetching Meta Graph Data: {e}")

    # Bulk insert to database if targets found
    if targets:
        try:
            await insert_ingestion_targets(targets)
            logger.info(f"Inserted {len(targets)} targets into ingestion_queue.")
        except Exception as e:
            logger.error(f"Failed to insert targets into database: {e}")
    else:
        logger.info("No targets fetched from Meta Graph API.")
