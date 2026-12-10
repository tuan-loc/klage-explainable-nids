import asyncio
import csv
import os
import subprocess
import sys
import time
from dataclasses import dataclass, field

SELECTED_FEATURES = [
    "Packet Length Variance", "Bwd Packet Length Max", "Total Length of Fwd Packets",
    "Packet Length Mean", "Max Packet Length", "Fwd Packet Length Max",
    "Init_Win_bytes_forward", "Fwd Packet Length Mean", "Fwd Header Length",
    "Flow IAT Max", "Bwd Header Length", "Init_Win_bytes_backward", "Fwd IAT Std",
]

COLUMN_MAP = {
    "Packet Length Variance": "pkt_len_var",
    "Bwd Packet Length Max": "bwd_pkt_len_max",
    "Total Length of Fwd Packets": "totlen_fwd_pkts",
    "Packet Length Mean": "pkt_len_mean",
    "Max Packet Length": "pkt_len_max",
    "Fwd Packet Length Max": "fwd_pkt_len_max",
    "Init_Win_bytes_forward": "init_fwd_win_byts",
    "Fwd Packet Length Mean": "fwd_pkt_len_mean",
    "Fwd Header Length": "fwd_header_len",
    "Flow IAT Max": "flow_iat_max",
    "Bwd Header Length": "bwd_header_len",
    "Init_Win_bytes_backward": "init_bwd_win_byts",
    "Fwd IAT Std": "fwd_iat_std",
}
SRC_PORT_COL = "src_port"
DST_PORT_COL = "dst_port"
PROTOCOL_COL = "protocol"
PROTO_NUM_TO_NAME = {0: "hopopt", 1: "icmp", 6: "tcp", 17: "udp"}

CAPTURE_INTERFACE = os.environ.get("CAPTURE_INTERFACE")
CAPTURE_OUTPUT_CSV = os.environ.get("CAPTURE_OUTPUT_CSV", os.path.join(os.path.dirname(__file__), "live_capture.csv"))
POLL_SECONDS = 1.0


@dataclass
class FlowRecord:
    source_port: int
    destination_port: int
    protocol: str
    features: dict = field(default_factory=dict)


def _start_cicflowmeter(interface, output_csv):
    return subprocess.Popen(
        [sys.executable, "-m", "capture.run_cicflowmeter", "-i", interface, "-c", output_csv],
        stdout=subprocess.DEVNULL,
    )


def _check_columns(header):
    missing = [col for col in COLUMN_MAP.values() if col not in header] + \
        [c for c in (SRC_PORT_COL, DST_PORT_COL, PROTOCOL_COL) if c not in header]
    if missing:
        raise RuntimeError(
            "cicflowmeter output is missing expected columns: "
            f"{missing}. COLUMN_MAP in backend/capture/cicflowmeter_bridge.py is unverified "
            "for the installed cicflowmeter version - run "
            "`python -m capture.cicflowmeter_bridge --inspect-columns`, compare against "
            f"the real header below, and fix COLUMN_MAP.\nActual header: {header}"
        )


def _row_to_flow(row):
    proto_raw = row[PROTOCOL_COL]
    try:
        protocol = PROTO_NUM_TO_NAME.get(int(proto_raw), str(proto_raw))
    except ValueError:
        protocol = str(proto_raw)
    features = {name: float(row[col]) for name, col in COLUMN_MAP.items()}
    return FlowRecord(
        source_port=int(row[SRC_PORT_COL]),
        destination_port=int(row[DST_PORT_COL]),
        protocol=protocol,
        features=features,
    )


async def flow_events():
    if not CAPTURE_INTERFACE:
        raise RuntimeError(
            "CAPTURE_INTERFACE is not set. Set it to a network interface name/index "
            "cicflowmeter recognizes (list them with `python -m cicflowmeter -i list` "
            "or similar - see the package's own help) before starting capture mode."
        )

    if os.path.exists(CAPTURE_OUTPUT_CSV):
        os.remove(CAPTURE_OUTPUT_CSV)

    process = _start_cicflowmeter(CAPTURE_INTERFACE, CAPTURE_OUTPUT_CSV)
    try:
        header = None
        offset = 0
        checked = False
        while True:
            if process.poll() is not None:
                raise RuntimeError(f"cicflowmeter exited early (code {process.returncode})")

            if os.path.exists(CAPTURE_OUTPUT_CSV):
                with open(CAPTURE_OUTPUT_CSV, "r", newline="") as f:
                    f.seek(offset)
                    new_text = f.read()
                    offset = f.tell()
                if new_text:
                    lines = new_text.splitlines()
                    if header is None:
                        header = next(csv.reader([lines[0]]))
                        lines = lines[1:]
                    for line in lines:
                        if not line.strip():
                            continue
                        row = dict(zip(header, next(csv.reader([line]))))
                        if not checked:
                            _check_columns(header)
                            checked = True
                        yield _row_to_flow(row)
            await asyncio.sleep(POLL_SECONDS)
    finally:
        process.terminate()


def _inspect_columns():
    interface = CAPTURE_INTERFACE or (sys.argv[2] if len(sys.argv) > 2 else None)
    if not interface:
        print("Usage: python -m capture.cicflowmeter_bridge --inspect-columns <interface>")
        return
    out_csv = CAPTURE_OUTPUT_CSV
    if os.path.exists(out_csv):
        os.remove(out_csv)
    print(f"Starting cicflowmeter on interface {interface!r} for 40s - generate TCP traffic to this host from another machine now...")
    process = _start_cicflowmeter(interface, out_csv)
    time.sleep(40)
    process.terminate()
    if not os.path.exists(out_csv):
        print("No output file produced - no flows completed in the sample window, or cicflowmeter failed to start.")
        return
    with open(out_csv, "r", newline="") as f:
        header = next(csv.reader(f))
    print(f"Actual cicflowmeter columns ({len(header)}):")
    print(header)
    print("\nCompare against COLUMN_MAP / SRC_PORT_COL / DST_PORT_COL / PROTOCOL_COL in this file.")


if __name__ == "__main__":
    if "--inspect-columns" in sys.argv:
        _inspect_columns()
    else:
        print("Run with --inspect-columns <interface> to sample and print the real output header.")
