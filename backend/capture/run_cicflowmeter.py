import os
import threading
import time

import cicflowmeter.flow_session as fs
from cicflowmeter.sniffer import main
from scapy.utils import EDecimal

FLOW_IDLE_SECONDS = float(os.environ.get("CFM_FLOW_IDLE", "8"))
fs.EXPIRED_UPDATE = FLOW_IDLE_SECONDS
fs.GARBAGE_COLLECT_PACKETS = 20

_orig_init = fs.FlowSession.__init__


def _init(self, *args, **kwargs):
    _orig_init(self, *args, **kwargs)

    def sweep():
        while True:
            time.sleep(2)
            try:
                self.garbage_collect(EDecimal(time.time()))
            except Exception:
                pass

    threading.Thread(target=sweep, daemon=True).start()


fs.FlowSession.__init__ = _init

if __name__ == "__main__":
    main()
