
import asyncio
import logging

from app.config import settings
from app.repositories.order_repository import advance_due_orders

logger = logging.getLogger(__name__)


async def run_order_simulator() -> None:
    """Periodically advance all simulated orders."""
    interval = max(5, settings.order_simulator_interval_seconds)

    logger.info(
        "Order simulator started; polling every %s seconds.",
        interval,
    )

    while True:
        try:
            processed = await asyncio.to_thread(advance_due_orders)

            if processed:
                logger.info(
                    "Order simulator checked %s active orders.",
                    processed,
                )

        except asyncio.CancelledError:
            raise

        except Exception:
            logger.exception("Order simulator iteration failed.")

        await asyncio.sleep(interval)
