"""
Production entry point for Workforce (Waitress WSGI).
Used by NSSM Windows service — binds to all interfaces for LAN access.
"""
from waitress import serve
from web import create_app

app = create_app()

if __name__ == "__main__":
    # 0.0.0.0 = reachable on the local network; change port if needed
    serve(
        app,
        host="0.0.0.0",
        port=5000,
        threads=8,
        channel_timeout=120,
        ident="WorkforceV2",
    )
