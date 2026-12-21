import logging

from tracking_api.middleware import RequestContextFilter


def configure_logging() -> None:
    handler = logging.StreamHandler()

    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s %(levelname)s %(request_id)s "
            "%(name)s %(message)s"
        )
    )

    handler.addFilter(RequestContextFilter())

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)

    root_logger.handlers.clear()
    root_logger.addHandler(handler)