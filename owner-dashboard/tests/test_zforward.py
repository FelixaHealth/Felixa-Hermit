import asyncio, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "railway"))
import ts_forward

class Forward(unittest.TestCase):
    def test_bytes_go_through_the_socks_door_to_the_target(self):
        async def run():
            seen = {}
            async def upstream(r, w):                       # the "Mac": answers what it is asked
                seen["got"] = await r.read(5); w.write(b"pong:" + seen["got"]); await w.drain(); w.close()
            up = await asyncio.start_server(upstream, "127.0.0.1", 0); uport = up.sockets[0].getsockname()[1]
            async def socks(r, w):                          # a minimal SOCKS5 door that connects to the target it is told
                await r.readexactly(3); w.write(b"\x05\x00")
                h = await r.readexactly(4); seen["atyp"] = h[3]
                n = (await r.readexactly(1))[0]; name = await r.readexactly(n); port = int.from_bytes(await r.readexactly(2), "big"); seen["to"] = (name.decode(), port)
                ur, uw = await asyncio.open_connection("127.0.0.1", uport)
                w.write(b"\x05\x00\x00\x01" + bytes(4) + bytes(2)); await w.drain()
                await asyncio.gather(ts_forward.pipe(r, uw), ts_forward.pipe(ur, w))
            sk = await asyncio.start_server(socks, "127.0.0.1", 0); sport = sk.sockets[0].getsockname()[1]
            fw = await asyncio.start_server(lambda r, w: _h(r, w, sport), "127.0.0.1", 0); fport = fw.sockets[0].getsockname()[1]
            r, w = await asyncio.open_connection("127.0.0.1", fport); w.write(b"hello"); await w.drain()
            data = await asyncio.wait_for(r.read(100), 5); w.close()
            for s in (up, sk, fw): s.close()
            return data, seen
        async def _h(cr, cw, sport):
            ur, uw = await ts_forward.socks_connect("macbook.tailnet.ts.net", 11434, sport)
            await asyncio.gather(ts_forward.pipe(cr, uw), ts_forward.pipe(ur, cw))
        data, seen = asyncio.run(run())
        self.assertEqual(data, b"pong:hello"); self.assertEqual(seen["to"], ("macbook.tailnet.ts.net", 11434)); self.assertEqual(seen["atyp"], 3)

if __name__ == "__main__": unittest.main()
