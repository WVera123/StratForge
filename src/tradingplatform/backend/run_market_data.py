
import asyncio
import logging
import os
import signal

from modules.market_data.services.market_data_service import (
    market_data_service,
)

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

logger = logging.getLogger(__name__)


async def main():
    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()

    # Stop when systemd sends SIGTERM.
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop_event.set)

    try:
        logger.info("Starting StratForge market data worker")

        await market_data_service.start()

        logger.info("Kraken market data worker is running")

        stop_task = asyncio.create_task(stop_event.wait())

        done, pending = await asyncio.wait(
            [market_data_service.client_task, stop_task],
            return_when=asyncio.FIRST_COMPLETED,
        )

        for task in pending:
            task.cancel()

        if market_data_service.client_task in done:
            await market_data_service.client_task

    finally:
        logger.info("Stopping StratForge market data worker")
        await market_data_service.stop()


if __name__ == "__main__":
    asyncio.run(main())
    