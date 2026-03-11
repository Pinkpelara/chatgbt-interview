"""Compatibility entrypoint for Seatvio API server.

Vercel and local legacy commands can import this module while the service-oriented
source of truth lives in services/api-server/main.py.
"""

from importlib.machinery import SourceFileLoader
from pathlib import Path

module = SourceFileLoader('seatvio_api_server', str(Path(__file__).parent / 'services/api-server/main.py')).load_module()
app = module.app

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8000)
