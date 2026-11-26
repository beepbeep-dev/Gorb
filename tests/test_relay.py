"""Smart relaying (radio lab finding #1): replies follow the way back to the
requester instead of every station repeating everything."""

import random
import tempfile
import unittest
from pathlib import Path

from gorb.node import Node
from gorb.transport import SimTransport


class SmartRelayTest(unittest.TestCase):
    _ch = 300

    def run_layout(self, smart: bool):
        SmartRelayTest._ch += 1
        ch = SmartRelayTest._ch
        d = tempfile.TemporaryDirectory()
        rnd = random.Random(2)
        (Path(d.name) / "index.html").write_text(
            "<h1>far</h1>" + "".join(rnd.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(6000)))

        def station(name, x, y, **kw):
            return Node(SimTransport(ch, x, y, 10), name, beacon_interval=0, echo=False,
                        smart_relay=smart, **kw).start()

        host = station("HOST-1", 0, 0, site_dirs={"far.gorb": d.name})
        middle = [station(f"MID-{i}", 8, y) for i, y in enumerate((-3, 0, 3))]   # on the way
        backyard = [station(f"BACK-{i}", -8, y) for i, y in enumerate((0, 4))]   # behind the host
        me = station("ME-1", 16, 0)  # can't hear the host directly
        try:
            page = me.fetch("gorb://far.gorb/", timeout=60)
            self.assertTrue(page.text.startswith("<h1>far</h1>"))
            return {
                "middle": sum(n.stats["relayed"] for n in middle),
                "backyard": sum(n.stats["relayed"] for n in backyard),
                "host_sent": host.stats["tx"],
            }
        finally:
            for n in [host, *middle, *backyard, me]:
                n.stop()
            d.cleanup()

    def test_smart_relaying_repeats_far_less(self):
        flood = self.run_layout(smart=False)
        smart = self.run_layout(smart=True)
        print(f"\nrelayed packets  flood: {flood}  smart: {smart}")
        self.assertGreater(flood["backyard"], 0)        # flooding wastes airtime behind the host
        self.assertEqual(smart["backyard"], 0)          # smart relays know they're not on the way
        # About one repeat per packet the host sent: one relay per hop is enough.
        # (plus a few for relaying the request itself out to the host)
        self.assertLessEqual(smart["middle"], smart["host_sent"] + 8)
        self.assertLess(smart["middle"] + smart["backyard"], flood["middle"] + flood["backyard"])


if __name__ == "__main__":
    unittest.main()
