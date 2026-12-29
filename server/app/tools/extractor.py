import asyncio
from ipaddress import ip_address
import socket

from bs4 import BeautifulSoup
import httpx


async def public_url(url: httpx.URL) -> bool:
    if url.scheme not in ("http", "https") or url.port not in (None, 80, 443) or url.userinfo:
        return False
    addresses = await asyncio.get_running_loop().getaddrinfo(url.host, None, type=socket.SOCK_STREAM)
    return bool(addresses) and all(ip_address(a[4][0]).is_global for a in addresses)


async def extract_content(url: str, timeout: int = 10, *, paragraphs=False) -> str:
    try:
        async with asyncio.timeout(timeout), httpx.AsyncClient(timeout=timeout) as client:
            target = httpx.URL(url)
            for _ in range(4):
                if not await public_url(target):
                    return ""
                async with client.stream("GET", target) as response:
                    if response.is_redirect:
                        target = target.join(response.headers["location"])
                        continue
                    response.raise_for_status()
                    if "text/html" not in response.headers.get("content-type", ""):
                        return ""
                    data = bytearray()
                    async for chunk in response.aiter_bytes():
                        data.extend(chunk)
                        if len(data) > 2_000_000:
                            return ""
                    soup = BeautifulSoup(bytes(data), "html.parser")
                    for el in soup(["script", "style", "nav", "footer", "header", "aside"]):
                        el.decompose()
                    main = soup.find("article") or soup.find("main") or soup
                    if paragraphs:
                        body = "\n".join(el.get_text(" ", strip=True) for el in main.find_all("p"))
                        if body.strip():
                            return body[:20000]
                    return main.get_text(separator=" ", strip=True)[:20000]
    except (httpx.HTTPError, httpx.InvalidURL, OSError, ValueError, KeyError):
        return ""
    return ""
