"""Small public-site collector; every connection and redirect is validated."""
import hashlib
import ipaddress
from pathlib import Path
import re
import socket
import time
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

from bs4 import BeautifulSoup
import requests
from requests.adapters import HTTPAdapter

from storage import application_dir, now_iso, read_json, write_json

USER_AGENT = "LeadPilot/1.0 (public company research; limited to three pages per company)"
MAX_BYTES = 2_000_000


class ResearchError(ValueError):
    pass


def is_public_address(value):
    address = ipaddress.ip_address(value)
    return (address.is_global and not address.is_multicast and not address.is_reserved
            and not getattr(address, "is_site_local", False))


def normalize_url(value):
    value = value.strip()
    if not value or re.search(r"[\s\\\x00-\x1f]", value):
        raise ResearchError("Enter a valid public HTTP(S) company URL.")
    if "://" not in value:
        value = "https://" + value
    try:
        parts = urlsplit(value)
        host = (parts.hostname or "").encode("idna").decode("ascii").lower().rstrip(".")
        if parts.scheme not in ("http", "https") or not host or parts.username is not None or parts.password is not None:
            raise ValueError()
        if parts.port not in (None, 80 if parts.scheme == "http" else 443):
            raise ValueError()
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            if "." not in host or host.endswith((".local", ".localhost", ".internal", ".home", ".test", ".invalid")) or re.fullmatch(r"[\d.]+", host):
                raise ValueError()
            if not re.fullmatch(r"[a-z0-9.-]+", host):
                raise ValueError()
        else:
            if not is_public_address(address):
                raise ValueError()
        authority = f"[{host}]" if ":" in host else host
        return urlunsplit((parts.scheme, authority, parts.path or "/", parts.query, ""))
    except (ValueError, UnicodeError):
        raise ResearchError("Only public HTTP(S) URLs on standard ports are allowed; no local addresses or credentials.") from None


def resolve_public(host, port):
    try:
        answers = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError:
        raise ResearchError(f"Could not resolve {host}. Check the domain and connection.") from None
    addresses = list(dict.fromkeys(answer[4][0] for answer in answers))
    if not addresses or any(not is_public_address(ip) for ip in addresses):
        raise ResearchError(f"{host} resolves to a non-public address; request blocked.")
    return addresses


class PublicAddressAdapter(HTTPAdapter):
    """Pin DNS to a validated IP while keeping the real TLS name and Host header.

    This avoids a second DNS lookup changing a public address to a private one.
    """
    def __init__(self, address, host, scheme):
        self.address, self.host, self.scheme = address, host, scheme
        super().__init__(max_retries=0)

    def get_connection_with_tls_context(self, request, verify, proxies=None, cert=None):
        options = {"server_hostname": self.host, "assert_hostname": self.host} if self.scheme == "https" else {}
        port = 443 if self.scheme == "https" else 80
        return self.poolmanager.connection_from_host(self.address, port, self.scheme, pool_kwargs=options)


def get_public(url, before_request=None, max_bytes=MAX_BYTES):
    for _ in range(4):
        url = normalize_url(url)
        if before_request:
            before_request(url)
        parts = urlsplit(url)
        addresses = resolve_public(parts.hostname, 443 if parts.scheme == "https" else 80)
        with requests.Session() as session:
            session.trust_env = False  # Do not route validated requests through an arbitrary proxy.
            session.mount(parts.scheme + "://", PublicAddressAdapter(addresses[0], parts.hostname, parts.scheme))
            try:
                with session.get(url, headers={"User-Agent": USER_AGENT, "Host": parts.netloc},
                                 timeout=(6, 10), allow_redirects=False, stream=True) as response:
                    if response.status_code in (301, 302, 303, 307, 308):
                        url = urljoin(url, response.headers.get("Location", ""))
                        continue
                    if response.status_code != 200:
                        return url, "", response.status_code
                    content_type = response.headers.get("Content-Type", "").lower()
                    # Some sites serve their plain robots file as a download.
                    robots_download = parts.path == '/robots.txt' and content_type.split(';')[0].strip() == 'application/octet-stream'
                    if content_type and not robots_download and not any(kind in content_type for kind in ("text/", "xhtml")):
                        raise ResearchError(f"{url}: expected a public text/HTML page.")
                    chunks, size, started = [], 0, time.monotonic()
                    for chunk in response.iter_content(16384):
                        size += len(chunk)
                        if size > max_bytes or time.monotonic() - started > 20:
                            raise ResearchError(f"{url}: response exceeds the size or time limit.")
                        chunks.append(chunk)
                    return url, b"".join(chunks).decode(response.encoding or "utf-8", errors="replace"), 200
            except requests.RequestException as error:
                label = "request timed out" if isinstance(error, requests.Timeout) else "connection failed"
                raise ResearchError(f"{url}: {label}.") from None
    raise ResearchError(f"{url}: too many redirects (maximum three).")


def same_company(first, second):
    return urlsplit(first).hostname.removeprefix("www.") == urlsplit(second).hostname.removeprefix("www.")


def parse_page(html, url):
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(" ", strip=True)[:200] if soup.title else urlsplit(url).hostname
    links = []
    for link in soup.find_all("a", href=True):
        candidate = urljoin(url, link["href"])
        try:
            candidate = normalize_url(candidate)
        except ResearchError:
            continue
        if same_company(url, candidate) and re.search(r"about|product|solution|service|company", urlsplit(candidate).path, re.I):
            if candidate not in links and candidate != url:
                links.append(candidate)
    for tag in soup(["script", "style", "nav", "footer", "header", "noscript", "svg", "form", "aside"]):
        tag.decompose()
    blocks = soup.find_all(["h1", "h2", "h3", "h4", "p", "li"])
    lines = []
    for block in blocks:
        text = " ".join(block.get_text(" ", strip=True).split())
        text = re.sub(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b", "[contact omitted]", text)
        text = re.sub(r"(?<!\w)(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?!\w)", "[contact omitted]", text)
        if len(text) >= 12 and text not in lines:
            lines.append(text)
    return title, "\n".join(lines)[:5000], links[:2]


def fetch_pages(url, prefix, extra_urls=(), pasted=None, use_cache=False, data_dir=None):
    url = normalize_url(url)
    if prefix not in ("S", "P") or len(extra_urls) > 2:
        raise ResearchError("Supply at most two extra public URLs, assigned to seller or prospect.")
    extra_urls = [normalize_url(item) for item in extra_urls]
    folder = Path(data_dir) if data_dir else application_dir()
    cache_key = hashlib.sha256(("v2" + url + repr(extra_urls) + repr(pasted) + prefix).encode()).hexdigest()
    cache_path = folder / "cache" / (cache_key + ".json")
    if use_cache and cache_path.exists():
        cached = read_json(cache_path)
        cached["cached"] = True
        return cached
    robots = {}

    def allowed(target):
        parts = urlsplit(target)
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin not in robots:
            _, body, status = get_public(origin + "/robots.txt", max_bytes=128000)
            if status not in (200, 404, 410):
                raise ResearchError(f"{origin}: robots.txt unavailable (HTTP {status}); collection stopped.")
            parser = RobotFileParser()
            parser.parse(body.splitlines() if status == 200 else ["User-agent: *", "Allow: /"])
            robots[origin] = parser
        if not robots[origin].can_fetch(USER_AGENT, target):
            raise ResearchError(f"{target}: robots.txt disallows collection.")

    queue = list(dict.fromkeys([url] + extra_urls))
    sources, warnings, visited = [], [], set()
    pasted_text = pasted.get("text", "").strip()[:5000] if pasted else ""
    budget = 12000 - len(pasted_text)
    for target in queue:
        if len(sources) >= 3 or budget <= 0 or len(visited) >= 5:
            break
        if target in visited:
            continue
        visited.add(target)
        try:
            allowed(target)
            final_url, html, status = get_public(target, before_request=allowed)
            if status != 200:
                raise ResearchError(f"{target}: HTTP {status} (blocked or unavailable).")
            title, text, links = parse_page(html, final_url)
            if re.search(r"security check|verify you are human|checking your browser|access denied|javascript (?:is )?disabled|enable (?:cookies and )?javascript|pardon our interruption", title + " " + text[:600], re.I):
                raise ResearchError(f"{target}: security challenge or browser-only page; no usable company evidence.")
            if len(text) < 180:
                raise ResearchError(f"{target}: too little readable text ({len(text)} characters).")
            if any(source["url"] == final_url for source in sources):
                continue
            text = text[:budget]
            sources.append({"id": prefix + str(len(sources) + 1), "url": final_url, "title": title,
                            "fetched_at": now_iso(), "text": text, "origin": "fetched"})
            budget -= len(text)
            if target == url:
                queue.extend(links)
        except (ResearchError, requests.RequestException) as error:
            warnings.append(str(error) or f"{target}: request timed out.")
    if pasted_text:
        source_url = normalize_url(pasted["url"])
        text = pasted_text
        sources.append({"id": prefix + str(len(sources) + 1), "url": source_url,
                        "title": "User-provided source text", "fetched_at": None,
                        "provided_at": now_iso(), "text": text, "origin": "user-provided, not fetched"})
    if sum(len(source["text"]) for source in sources) < 300:
        limitation = "; ".join(warnings) or "Too little readable company information."
        raise ResearchError(limitation + " Add an accessible official source URL or paste actual source text with its URL.")
    result = {"sources": sources, "warnings": warnings, "cached": False}
    write_json(cache_path, result)
    return result
