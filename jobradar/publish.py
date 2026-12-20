"""Step 6 - Publish an approved reel with the Instagram Graph API.

Needs an Instagram Business or Creator account linked to a Facebook Page, and a
long-lived access token with instagram_basic + instagram_content_publish.

Flow (resumable upload, no public video hosting needed):
  1. create a REELS media container with upload_type=resumable
  2. upload the MP4 bytes to rupload.facebook.com
  3. wait until the container status is FINISHED
  4. media_publish
"""
import os
import time
from pathlib import Path

import requests


class InstagramError(RuntimeError):
    pass


def _cfg():
    user, token = os.environ.get("IG_USER_ID"), os.environ.get("IG_ACCESS_TOKEN")
    if not user or not token:
        raise InstagramError("Set IG_USER_ID and IG_ACCESS_TOKEN (see README, step 6)")
    return user, token, os.environ.get("IG_GRAPH_VERSION", "v24.0")


def _check(resp: requests.Response) -> dict:
    data = resp.json() if resp.content else {}
    if resp.status_code >= 400 or "error" in data:
        raise InstagramError(f"{resp.status_code}: {data.get('error', data)}")
    return data


def publish_reel(video: Path, caption: str, share_to_feed: bool = True,
                 poll_seconds: int = 10, timeout_seconds: int = 600) -> str:
    user, token, ver = _cfg()
    graph = f"https://graph.facebook.com/{ver}"

    container = _check(requests.post(f"{graph}/{user}/media", data={
        "media_type": "REELS", "upload_type": "resumable", "caption": caption,
        "share_to_feed": str(share_to_feed).lower(), "access_token": token,
    }, timeout=60))
    cid = container["id"]

    size = video.stat().st_size
    with open(video, "rb") as f:
        _check(requests.post(f"https://rupload.facebook.com/ig-api-upload/{ver}/{cid}", headers={
            "Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size),
        }, data=f, timeout=600))

    waited = 0
    while True:
        status = _check(requests.get(f"{graph}/{cid}", params={
            "fields": "status_code,status", "access_token": token}, timeout=30))
        code = status.get("status_code")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise InstagramError(f"Instagram could not process the video: {status}")
        if waited >= timeout_seconds:
            raise InstagramError(f"Timed out waiting for Instagram (last status {code})")
        time.sleep(poll_seconds)
        waited += poll_seconds

    published = _check(requests.post(f"{graph}/{user}/media_publish", data={
        "creation_id": cid, "access_token": token}, timeout=60))
    return published["id"]
