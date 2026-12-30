"""Tasdiqlangan natijalarni GitHub Pages'ga chiqaradi (rasm + results.json)."""
import asyncio
import base64
import io
import json

import aiohttp
from aiogram import Bot

import db
from config import GITHUB_REPO, GITHUB_TOKEN

lock = asyncio.Lock()


def enabled() -> bool:
    return bool(GITHUB_TOKEN and GITHUB_REPO)


async def _file(session, path: str, content: bytes | None):
    """content berilsa yozadi/yangilaydi, None bo'lsa o'chiradi."""
    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{path}"
    async with session.get(url) as r:
        if r.status not in (200, 404):
            raise RuntimeError(f"GitHub {r.status}: token yoki repo nomini tekshiring")
        sha = (await r.json())["sha"] if r.status == 200 else None
    if content is None and not sha:
        return
    body = {"message": f"update {path}"}
    if sha:
        body["sha"] = sha
    if content is not None:
        body["content"] = base64.b64encode(content).decode()
    async with session.request("DELETE" if content is None else "PUT", url, json=body) as r:
        if r.status >= 300:
            raise RuntimeError(f"GitHub {r.status}: token ruxsatini tekshiring")


async def sync(bot: Bot):
    headers = {"Authorization": f"Bearer {GITHUB_TOKEN}", "Accept": "application/vnd.github+json"}
    timeout = aiohttp.ClientTimeout(total=60)
    async with lock, aiohttp.ClientSession(headers=headers, timeout=timeout) as s:
        for r in db.q("SELECT * FROM results WHERE status='deleted' AND published=1"):
            await _file(s, f"results/{r['id']}.jpg", None)
            db.run("UPDATE results SET published=0 WHERE id=?", r["id"])
        for r in db.q("SELECT * FROM results WHERE status='approved' AND published=0"):
            buf = io.BytesIO()
            await bot.download(r["file_id"], destination=buf)
            await _file(s, f"results/{r['id']}.jpg", buf.getvalue())
            db.run("UPDATE results SET published=1 WHERE id=?", r["id"])
        items = [{"img": f"results/{r['id']}.jpg", "name": r["name"], "text": r["caption"], "date": r["day"]}
                 for r in db.q("SELECT * FROM results WHERE status='approved' AND published=1 "
                               "ORDER BY id DESC LIMIT 60")]
        await _file(s, "results.json", json.dumps(items, ensure_ascii=False).encode())
