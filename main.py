import asyncio
import logging
from database import init_db
from connector import fetch_meta_graph_data
from worker import run_worker_loop

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s'
)
logger = logging.getLogger(__name__)

async def main():
    logger.info("Initializing multi-stage data orchestration pipeline...")

    # 1. Initialize Database Schema
    await init_db()

    # 2. Fetch Initial Targets from Meta Graph API
    logger.info("Connecting to Meta Graph API to discover targets...")
    await fetch_meta_graph_data()

    # 3. Start Asynchronous Worker Engine
    # This will block and run the continuous processing loop
    await run_worker_loop()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Pipeline execution interrupted by user. Shutting down gracefully.")
