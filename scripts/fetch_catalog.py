"""Fetch public HTML only. Never put server content in the Actions log."""
from datetime import timezone
from email.utils import parsedate_to_datetime
from math import ceil
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

SOURCE = 'https://cvetyvpotoke.ru/tovary/'
LIMIT = 3_000_000
RETRY_DELAYS = (5, 15)
MAX_WAIT = 30
TEMPORARY_HTTP = {408, 429, 500, 502, 503, 504, 520, 521, 522, 523, 524}
# DNS, connect, HTTP/2, partial transfer, timeout, empty reply, send/receive.
TEMPORARY_CURL = {5, 6, 7, 16, 18, 28, 52, 55, 56, 92}


class TransientError(ConnectionError):
    """The source is temporarily unavailable."""


def retry_after(headers):
    """Read the server's minimum delay in seconds or as an HTTP date."""
    for line in headers.read_text(encoding='ascii', errors='replace').splitlines():
        name, _, value = line.partition(':')
        if name.lower() != 'retry-after':
            continue
        value = value.strip()
        try:
            if value.isdecimal():
                return int(value)
            when = parsedate_to_datetime(value)
            if when.tzinfo is None:
                when = when.replace(tzinfo=timezone.utc)
            return max(0, ceil(when.timestamp() - time.time()))
        except (ValueError, TypeError, OverflowError):
            raise TransientError('Invalid Retry-After, skipping retries') from None
    return 0


def fetch():
    with TemporaryDirectory() as folder:
        metrics = ('%{http_code} dns=%{time_namelookup} tcp=%{time_connect} '
                   'tls=%{time_appconnect} first_byte=%{time_starttransfer} '
                   'total=%{time_total} bytes=%{size_download}')
        for attempt, delay in enumerate((*RETRY_DELAYS, None), 1):
            body = Path(folder) / f'source-{attempt}.html'
            headers = Path(folder) / f'headers-{attempt}'
            result = subprocess.run([
                'curl', '-q', '-4', '--silent', '--fail',
                '--connect-timeout', '12', '--max-time', '40',
                '--max-filesize', str(LIMIT), '--output', str(body),
                '--dump-header', str(headers), '--write-out', metrics, SOURCE
            ], capture_output=True, text=True)
            # Only curl's fixed numeric metrics go to stdout.
            code = result.returncode
            status = int(result.stdout.partition(' ')[0] or '0')
            print(f'Catalog GET curl={code} HTTP {result.stdout} attempt={attempt}', flush=True)
            if code == 0 and status == 200:
                raw = body.read_bytes()
                if not 0 < len(raw) <= LIMIT:
                    raise ValueError('Unexpected document size')
                return raw
            if code in TEMPORARY_CURL:
                retryable = status in (0, 200) or status in TEMPORARY_HTTP
            else:
                retryable = code in (0, 22) and status in TEMPORARY_HTTP
            if not retryable:
                raise ConnectionError('No HTTP 200 from catalog')
            if delay is None:
                raise TransientError('Catalog temporarily unavailable after retries')
            if headers.exists():
                delay = max(delay, retry_after(headers))
            if delay > MAX_WAIT:
                raise TransientError('Retry-After exceeds wait limit, skipping retries')
            time.sleep(delay)


if __name__ == '__main__':
    try:
        raw = fetch()
    except (ConnectionError, ValueError) as error:
        print(f'::warning::{error}. Another runner can supply the catalog.')
    else:
        Path(sys.argv[1]).write_bytes(raw)
