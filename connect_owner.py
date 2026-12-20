"""Private loopback connection for a single owner's browser."""
import re
import secrets
import httpx
import uvicorn
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

ORIGIN = "https://rolefinderai-frontend.vercel.app"
TOKEN = secrets.token_urlsafe(32)
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(CORSMiddleware, allow_origins=[ORIGIN],
                   allow_headers=["Authorization", "Content-Type"], allow_methods=["GET", "POST"])
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1"])


@app.api_route("/{path:path}", methods=["GET", "POST"])
async def workspace(path: str, request: Request):
    if request.headers.get("origin") != ORIGIN or not secrets.compare_digest(
        request.headers.get("authorization", "").encode(), ("Bearer " + TOKEN).encode()
    ):
        return Response(status_code=403)
    allowed = (r"results|connections|agent|export\.xlsx" if request.method == "GET"
               else r"agent/start|stop|review/[0-9]+")
    if not re.fullmatch(allowed, path):
        return Response(status_code=404)
    body = await request.body()
    if len(body) > 100000:
        return Response(status_code=413)
    async with httpx.AsyncClient(trust_env=False, timeout=45) as client:
        try:
            result = await client.request(request.method, "http://127.0.0.1:8501/" + path,
                                          content=body, headers={"content-type": "application/json"})
        except httpx.HTTPError:
            return Response(status_code=503)
    return Response(result.content, status_code=result.status_code,
                    media_type=result.headers.get("content-type"), headers={"Cache-Control": "no-store"})


if __name__ == "__main__":
    print("Keep this window open. Open", ORIGIN, "and select API & Integrations.")
    print("Private connection code (never share it):", TOKEN, flush=True)
    uvicorn.run(app, host="127.0.0.1", port=8503, access_log=False)
