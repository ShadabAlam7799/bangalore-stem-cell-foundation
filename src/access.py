"""Verify a single Cloudflare Access application's signed user assertions."""

import asyncio
import base64
import json
import re
import time

from fastapi import HTTPException, Request

_cache = {}


def decode(part):
    return base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))


async def signing_keys(issuer):
    from workers import fetch

    now = time.time()
    expires, keys = _cache.get(issuer, (0, {}))
    if now >= expires:
        async with asyncio.timeout(5):
            response = await fetch(issuer + "/cdn-cgi/access/certs", redirect="manual")
            if response.status != 200:
                raise OSError
            keys = {
                k["kid"]: k
                for k in json.loads(await response.text())["keys"]
                if k.get("kty") == "RSA" and k.get("alg", "RS256") == "RS256"
            }
            _cache[issuer] = now + 300, keys
    return keys


async def verify_signature(key, data, signature):
    from js import JSON, Uint8Array, crypto

    def buffer(value):
        result = Uint8Array.new(len(value))
        result.assign(value)
        return result

    algorithm = "RSASSA-PKCS1-v1_5"
    public = await crypto.subtle.importKey(
        "jwk",
        JSON.parse(json.dumps(key)),
        JSON.parse(json.dumps({"name": algorithm, "hash": "SHA-256"})),
        False,
        JSON.parse('["verify"]'),
    )
    return await crypto.subtle.verify(
        algorithm, public, buffer(signature), buffer(data)
    )


async def administrator(request: Request):
    env = request.scope.get("env")
    domain = getattr(env, "ACCESS_TEAM_DOMAIN", "") or ""
    audience = getattr(env, "ACCESS_AUD", "") or ""
    email = (getattr(env, "ADMIN_EMAIL", "") or "").lower()
    host = getattr(env, "ADMIN_HOST", "") or ""
    token = request.headers.get("cf-access-jwt-assertion", "")
    if not (
        host
        and request.url.scheme == "https"
        and request.headers.get("host") == host
        and email
        and audience
        and re.fullmatch(r"[a-z0-9-]+\.cloudflareaccess\.com", domain)
        and len(token) <= 16384
        and re.fullmatch(r"[\w-]+\.[\w-]+\.[\w-]+", token, re.ASCII)
    ):
        raise HTTPException(403)
    issuer = "https://" + domain
    try:
        head, body, signature = token.split(".")
        header = json.loads(decode(head))
        claims = json.loads(decode(body))
        aud = claims["aud"]
        now = time.time()
        if not (
            header["alg"] == "RS256"
            and claims["iss"] == issuer
            and (aud == audience or (isinstance(aud, list) and audience in aud))
            and claims["email"].lower() == email
            and claims.get("sub")
            and claims.get("nbf", 0) <= now < claims["exp"]
            and claims["iat"] <= now
            and claims.get("type", "app") == "app"
        ):
            raise HTTPException(403)
        key = (await signing_keys(issuer)).get(header["kid"])
        if key and await verify_signature(
            key, (head + "." + body).encode(), decode(signature)
        ):
            return email
    except Exception:  # noqa: BLE001
        # Reject invalid tokens and unavailable key services without logging JWTs.
        raise HTTPException(403) from None
    raise HTTPException(403)
