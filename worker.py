import asyncio
import random
import logging
from database import get_next_unprocessed_target, update_parsing_status, insert_resolved_entity
from extractor import extract_from_domain
from fallback import perform_cognitive_enrichment

logger = logging.getLogger(__name__)

async def run_worker_loop():
    """
    Main asynchronous worker engine.
    Reads targets sequentially from the ingestion_queue and processes them.
    """
    logger.info("Starting async worker engine loop...")
    while True:
        try:
            target = await get_next_unprocessed_target()

            if not target:
                logger.info("No unprocessed targets found. Waiting...")
                await asyncio.sleep(5)
                continue

            target_id = target['id']
            target_name = target['target_name']
            domain_path = target['domain_path']

            logger.info(f"Processing target [{target_id}]: {target_name} ({domain_path})")

            # Try high-velocity in-memory data extraction
            entity_data = None
            if domain_path:
                # Ensure domain has http schema
                url = domain_path if domain_path.startswith("http") else f"https://{domain_path}"
                entity_data = await extract_from_domain(url)

            # Fallback to automated cognitive enrichment if missing critical fields
            if not entity_data or (not entity_data.get('contact_communication_string') and not entity_data.get('web_profile_url')):
                logger.info(f"Regex extraction empty for {target_name}. Triggering fallback routine.")
                fallback_data = await perform_cognitive_enrichment(target_name)

                if fallback_data:
                    entity_data = fallback_data

            if entity_data:
                # Prepare entity for database insertion
                entity_data['target_name'] = target_name
                entity_data['domain_path'] = domain_path

                try:
                    await insert_resolved_entity(entity_data)
                    logger.info(f"Successfully resolved entity for {target_name}.")
                except Exception as e:
                    logger.error(f"Failed to insert resolved entity for {target_name}: {e}")

            # Update status to processed (1) regardless of success to avoid infinite loops
            await update_parsing_status(target_id, 1)

        except Exception as e:
            logger.error(f"Error in worker iteration: {e}")

        finally:
            # Enforce network courtesy policies
            sleep_interval = random.uniform(3.0, 6.0)
            logger.debug(f"Sleeping for {sleep_interval:.2f} seconds.")
            await asyncio.sleep(sleep_interval)
