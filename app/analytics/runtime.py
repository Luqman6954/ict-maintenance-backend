import os
import logging
import asyncio

from threading import Event, Thread
from contextlib import asynccontextmanager

from app.analytics.worker import run_once

logger = logging.getLogger(__name__)


def run_periodically(stop_event):

    while not stop_event.is_set():

        try:
            run_once()

        except Exception as error:
            logger.error(
                "Analytics cycle failed: %s",
                type(error).__name__
            )

        stop_event.wait(60)


@asynccontextmanager
async def lifespan(app):

    stop_event = Event()
    worker = None

    if os.getenv("ICT_ANALYTICS_AUTOSTART") == "1":

        worker = Thread(
            target=run_periodically,
            args=(stop_event,),
            name="analytics-worker",
            daemon=True
        )

        worker.start()

        logger.info("Automatic risk analytics started")

    try:
        yield

    finally:
        stop_event.set()

        if worker is not None:
            await asyncio.to_thread(worker.join, 5)
