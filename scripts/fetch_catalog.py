"""Fetch public HTML only. Never put server content in the Actions log."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

SOURCE = 'https://cvetyvpotoke.ru/tovary/'
LIMIT = 3_000_000


def fetch():
    with TemporaryDirectory() as folder:
        body = Path(folder) / 'source.html'
        metrics = ('%{http_code} dns=%{time_namelookup} tcp=%{time_connect} '
                   'tls=%{time_appconnect} first_byte=%{time_starttransfer} '
                   'total=%{time_total} bytes=%{size_download}')
        result = subprocess.run([
            'curl', '-q', '-4', '--silent', '--show-error', '--fail',
            '--connect-timeout', '12', '--max-time', '40',
            '--max-filesize', str(LIMIT), '--output', str(body),
            '--write-out', metrics, SOURCE
        ], capture_output=True, text=True)
        print(f'Catalog GET curl={result.returncode} HTTP {result.stdout}', flush=True)
        if result.returncode or not result.stdout.startswith('200 '):
            raise ConnectionError('No HTTP 200 from catalog')
        raw = body.read_bytes()
        if not 0 < len(raw) <= LIMIT:
            raise ValueError('Unexpected document size')
        return raw


if __name__ == '__main__':
    try:
        raw = fetch()
    except (ConnectionError, ValueError) as error:
        print(f'::warning::{error}. Another runner can supply the catalog.')
    else:
        Path(sys.argv[1]).write_bytes(raw)
