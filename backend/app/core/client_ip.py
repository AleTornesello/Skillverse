"""Tells visitors apart by IP address, for rate limits, without keeping the address."""

import hashlib
import hmac
import ipaddress


def _network(address: str) -> str:
    """What one visitor holds: an IPv4 address, or the /64 network IPv6 gives each customer."""
    try:
        ip = ipaddress.ip_address(address.strip())
    except ValueError:
        return address
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped is not None:
            return str(ip.ipv4_mapped)
        return str(ipaddress.ip_network((ip, 64), strict=False))
    return str(ip)


def client_key(address: str, secret: str) -> str:
    """A keyed hash of the address: the same visitor always gets the same one, and it cannot be
    turned back into the address without the secret."""
    return hmac.new(secret.encode(), _network(address).encode(), hashlib.sha256).hexdigest()
