"""Send a single simulator command to the loopback staging gateway and verify the acknowledgement."""
import argparse
import asyncio
import json
import aiohttp


async def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=("site","fixture"))
    parser.add_argument("value")
    opts=parser.parse_args()
    async with aiohttp.ClientSession() as client, client.ws_connect("http://127.0.0.1:8700/ws",max_msg_size=0) as ws:
        if opts.command=="site" and opts.value not in {f"gitex-{i:02d}" for i in range(1,13)} | {"police","adnoc","civildefence"}:
            raise SystemExit("Unknown simulator sector")
        if opts.command=="fixture" and opts.value not in {"normal","changed","inconclusive"}:
            raise SystemExit("Unknown simulator variant")
        sent=False
        previous=None
        while True:
            message=await asyncio.wait_for(ws.receive(),timeout=5)
            if message.type!=aiohttp.WSMsgType.TEXT: continue
            state=json.loads(message.data)
            if state.get("t")!="state":continue
            if not sent:
                if opts.command=="fixture" and (not state.get("simRun") or (opts.value=="inconclusive" and state["site"] not in ("gitex-01","gitex-11"))):
                    raise SystemExit("This sector has no such fixture")
                previous=state.get("simRun")
                await ws.send_json({"cmd":opts.command,"s":opts.value});sent=True
            elif (opts.command=="site" and state["site"]==opts.value) or (opts.command=="fixture" and state.get("simRun")!=previous):
                print("Simulator ready · "+state["site"]+" · http://127.0.0.1:8700/")
                return


if __name__=="__main__":
    asyncio.run(asyncio.wait_for(main(),timeout=45))
