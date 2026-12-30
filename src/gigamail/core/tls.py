"""TLS settings for the mail servers GigaMail connects to."""
import ssl


def client_context() -> ssl.SSLContext:
    """Verifies the certificate and the server's name, against the system's
    authorities plus the list shipped with the app (certifi, the one web
    requests already use).

    Windows downloads a root authority only when one of its own programs
    meets it, and Python reads the store as it is: on a PC that never met a
    recent root, a valid certificate was refused. The system's store stays:
    a company's own authority is only there."""
    ctx = ssl.create_default_context()
    try:
        import certifi
        ctx.load_verify_locations(cafile=certifi.where())
    except (ImportError, OSError):
        pass   # no list: the system's store alone, still verified
    return ctx
