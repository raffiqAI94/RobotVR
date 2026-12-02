"""An optional answer returning after a sector restart must never issue commands on the next mission."""
import asyncio
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"LiveOpsStaging"/"gateway"))
from extras import Extras


class LateAnswer(unittest.IsolatedAsyncioTestCase):
    async def test_replaced_context(self):
        extra=Extras.__new__(Extras)
        extra.context_generation=3
        extra.context_site="gitex-11"
        extra.insights=extra.recorder=None
        extra.guide_chosen=True
        extra.line=Mock()
        extra.set_state=Mock()
        extra.say=AsyncMock()
        extra.hub=Mock()
        finish=asyncio.Event()
        async def waiting(*args,**kwargs):
            await finish.wait()
            return {"commands":[{"cmd":"select","s":"C-02"}],"text":"Prior observation"}
        extra.assistant=SimpleNamespace(ask=waiting,observe=Mock())
        pending=asyncio.create_task(extra.answer(SimpleNamespace(device="qa"),"Review evidence","text"))
        await asyncio.sleep(0)
        extra.on_robot("site",{"t":"site","id":"gitex-03"})
        finish.set()
        await pending
        extra.hub.tell_unity.assert_not_called()
        extra.say.assert_not_awaited()


if __name__=="__main__":
    unittest.main()
