"""Keep operational error categories without logging invitation URLs or credentials."""
import logging


class PrivateFormatter(logging.Formatter):
    def format(self, record):
        exception = record.exc_info[0].__name__ if record.exc_info and record.exc_info[0] else '-'
        return (f'{self.formatTime(record)} {record.levelname} {record.name} '
                f'status={getattr(record, "status_code", "-")} exception={exception}')
