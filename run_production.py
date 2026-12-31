"""
Production entry point for Workforce (Waitress WSGI).
NSSM service runs this file. Listens on all interfaces for LAN access.
Default port: 8000
"""
from waitress import serve
from web import create_app

app = create_app()

if __name__ == "__main__":
    serve(
        app,
        host="0.0.0.0",
        port=8000,
        threads=8,
        channel_timeout=120,
        ident="WorkforceV2",
    )
