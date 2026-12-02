"""Hands a local port to a machine on the owner's Tailscale network, through Tailscale's SOCKS5 door (tailscaled runs without a network device inside the container).
The engine and Hermit Master talk to http://127.0.0.1:11434 as if Ollama ran here; every byte goes to the Mac. Usage: ts_forward.py LISTEN_PORT TARGET_HOST TARGET_PORT [SOCKS_PORT]"""
import asyncio, ipaddress, struct, sys, time
_last = [0.0]
def note(msg):
    if time.time() - _last[0] > 20: _last[0] = time.time(); print('ts_forward: ' + msg, file=sys.stderr, flush=True)

async def socks_connect(host, port, socks_port):
    r, w = await asyncio.open_connection("127.0.0.1", socks_port)
    w.write(b"\x05\x01\x00"); await w.drain()
    if await r.readexactly(2) != b"\x05\x00": raise OSError("socks: no auth method")
    try: addr = b"\x01" + ipaddress.IPv4Address(host).packed
    except ValueError: addr = b"\x03" + bytes([len(host)]) + host.encode()
    w.write(b"\x05\x01\x00" + addr + struct.pack(">H", port)); await w.drain()
    head = await r.readexactly(4)
    if head[1] != 0: raise OSError(f"socks: refused ({head[1]})")
    skip = {1: 4, 4: 16}.get(head[3])
    if skip is None: skip = (await r.readexactly(1))[0]
    await r.readexactly(skip + 2)
    return r, w

async def pipe(r, w):
    try:
        while True:
            b = await r.read(65536)
            if not b: break
            w.write(b); await w.drain()
    except Exception: pass
    finally:
        try: w.close()
        except Exception: pass

async def main(listen, host, port, socks):
    async def handle(cr, cw):
        try: ur, uw = await socks_connect(host, port, socks)
        except Exception as e: note(f'could not reach {host}:{port} through Tailscale: {e!r}'); cw.close(); return
        await asyncio.gather(pipe(cr, uw), pipe(ur, cw))
    srv = await asyncio.start_server(handle, "127.0.0.1", listen); note(f'listening on 127.0.0.1:{listen} for {host}:{port}')
    async with srv: await srv.serve_forever()

if __name__ == "__main__":
    a = sys.argv[1:]
    asyncio.run(main(int(a[0]), a[1], int(a[2]), int(a[3]) if len(a) > 3 else 1055))
