"""Run the dashboard and API on loopback with one process and one agent."""

import asyncio
import socket
import uvicorn


async def main():
    sockets = []
    try:
        for port in (8000, 8501):
            sock = socket.socket()
            sock.bind(("127.0.0.1", port))
            sockets.append(sock)
        await uvicorn.Server(uvicorn.Config("api:app", access_log=False)).serve(
            sockets=sockets
        )
    finally:
        for sock in sockets:
            sock.close()


if __name__ == "__main__":
    asyncio.run(main())
