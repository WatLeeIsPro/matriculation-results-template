"""Read announcement images from an account owner's Instagram API token."""

import datetime as dt
import json
import re
import urllib.error
import urllib.parse
import urllib.request
API_ROOT = "https://graph.instagram.com/v27.0"
MEDIA_FIELDS = "media_type,media_url,permalink,timestamp,children{media_type,media_url}"


def read_api(path, token, **params):
    query = urllib.parse.urlencode({**params, "access_token": token})
    try:
        with urllib.request.urlopen(f"{API_ROOT}/{path}?{query}", timeout=30) as response:
            payload = json.load(response)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(
            f"Instagram API returned HTTP {exc.code}. Check token validity and account access."
        ) from None
    except (OSError, ValueError):
        raise RuntimeError("Could not read a valid Instagram API response.") from None
    # API errors and pagination URLs can include credentials; don't print either.
    if not isinstance(payload, dict) or "error" in payload:
        raise RuntimeError("Instagram API rejected the request. Check token validity and account access.")
    return payload


def image_post(media, username, timezone=dt.timezone.utc):
    media_type = media.get("media_type")
    if media_type == "IMAGE":
        image = media.get("media_url")
    elif media_type == "CAROUSEL_ALBUM":
        children = (media.get("children") or {}).get("data", [])
        image = next(
            (child["media_url"] for child in children
             if child.get("media_type") == "IMAGE" and child.get("media_url")),
            None,
        )
    else:
        return None
    if not image:
        return None

    permalink = urllib.parse.urlsplit(media.get("permalink") or "")
    code_match = re.fullmatch(rf"/(?:{re.escape(username)}/)?p/([A-Za-z0-9_-]+)/?", permalink.path)
    image_url = urllib.parse.urlsplit(image)
    if (permalink.scheme != "https"
            or permalink.netloc not in {"www.instagram.com", "instagram.com"}
            or not code_match
            or image_url.scheme != "https"
            or not (image_url.hostname or "").endswith((".cdninstagram.com", ".fbcdn.net"))):
        raise RuntimeError("Instagram API returned an unexpected announcement link or image host.")
    try:
        timestamp = media["timestamp"].replace("Z", "+00:00")
        timestamp = re.sub(r"([+-]\d{2})(\d{2})$", r"\1:\2", timestamp)
        published = dt.datetime.fromisoformat(timestamp)
        if published.tzinfo is None:
            raise ValueError
        date = published.astimezone(timezone).date().isoformat()
    except (AttributeError, KeyError, ValueError):
        raise RuntimeError("Instagram API returned an announcement without a valid timestamp.") from None
    code = code_match[1]
    return {
        "code": code,
        "post_url": f"https://www.instagram.com/{username}/p/{code}/",
        "post_date": date,
        "image_url": image,
        "local_image": f"assets/images/{code}.jpg",
    }


def api_posts(username, token, timezone=dt.timezone.utc, limit=None):
    token = token.strip()
    if not token:
        raise RuntimeError("An authorized Instagram API access token is required.")

    account = read_api("me", token, fields="user_id,username")
    profile = account.get("data")
    if isinstance(profile, list) and len(profile) == 1 and isinstance(profile[0], dict):
        account = profile[0]
    user_id = str(account.get("user_id", ""))
    if str(account.get("username", "")).casefold() != username.casefold() or not user_id.isdecimal():
        raise RuntimeError(f"The Instagram API token did not identify @{username}.")

    params = {"fields": MEDIA_FIELDS, "limit": 50}
    seen_cursors = set()
    seen_codes = set()
    while True:
        page = read_api(f"{user_id}/media", token, **params)
        media_items = page.get("data")
        if not isinstance(media_items, list):
            raise RuntimeError("Instagram API returned an invalid media list.")
        for media in media_items:
            post = image_post(media, username, timezone)
            if post and post["code"] not in seen_codes:
                seen_codes.add(post["code"])
                yield post
                if limit is not None and len(seen_codes) >= limit:
                    return

        paging = page.get("paging", {})
        if not paging.get("next"):
            break
        cursor = paging.get("cursors", {}).get("after")
        if not cursor or cursor in seen_cursors:
            raise RuntimeError("Instagram API returned an invalid media pagination cursor.")
        seen_cursors.add(cursor)
        params["after"] = cursor

    if not seen_codes:
        raise RuntimeError("Instagram API did not return any downloadable announcement images.")
