import logging
from datetime import datetime
import pytz
import os
from constants import LOG_LEVEL, LOG_DIRECTORY

def ist_time():
    IST = pytz.timezone("Asia/Kolkata")
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S")


class ISTFormatter(logging.Formatter):
    def formatTime(self, record, datefmt=None):
        return ist_time()


def get_app_logger(app_name: str, log_level=LOG_LEVEL):
    """Returns a logger for a specific app."""
    if not os.path.exists(LOG_DIRECTORY):
        os.makedirs(LOG_DIRECTORY)

    # Log file for the specific application
    log_file = os.path.join(LOG_DIRECTORY, f"{app_name}.log")

    # Create a logger
    logger = logging.getLogger(app_name)
    logger.setLevel(log_level)

    if not logger.hasHandlers():
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(log_level)

        console_handler = logging.StreamHandler()
        console_handler.setLevel(log_level)

        formatter = ISTFormatter(
            "[%(asctime)s] - [%(filename)s] - [%(levelname)s] - %(message)s"
        )
        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)

        logger.addHandler(file_handler)
        logger.addHandler(console_handler)

    return logger
