"""
Problem 13: Port Status Monitoring Tool
Course: UE24CS252B - Computer Networks (SDN)
Description:
    - Monitors and logs switch port status changes
    - Detects port up/down events
    - Logs all changes with timestamps
    - Generates console + file alerts
    - Displays current port status table
    - Acts as a learning switch for normal forwarding
"""

from ryu.base import app_manager
from ryu.controller import ofp_event
from ryu.controller.handler import CONFIG_DISPATCHER, MAIN_DISPATCHER, set_ev_cls
from ryu.ofproto import ofproto_v1_3
from ryu.lib.packet import packet, ethernet, ether_types
from ryu.lib import hub
import logging
import datetime
import os

# ─────────────────────────────────────────────────
# Logging setup — writes to both console and file
# ─────────────────────────────────────────────────
LOG_FILE = "port_events.log"

file_logger = logging.getLogger("PortMonitorFileLogger")
file_logger.setLevel(logging.INFO)
fh = logging.FileHandler(LOG_FILE)
fh.setFormatter(logging.Formatter("%(asctime)s | %(message)s"))
file_logger.addHandler(fh)


def log_event(msg):
    """Log to both console (with color) and file."""
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"\033[93m[ALERT] {timestamp} | {msg}\033[0m")  # Yellow alert
    file_logger.info(msg)


class PortStatusMonitor(app_manager.RyuApp):
    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]

    def __init__(self, *args, **kwargs):
        super(PortStatusMonitor, self).__init__(*args, **kwargs)

        # MAC learning table: {dpid: {mac: port}}
        self.mac_table = {}

        # Port state table: {dpid: {port_no: {"name": str, "state": "UP"/"DOWN"}}}
        self.port_state_table = {}

        # Event history: list of dicts
        self.event_history = []

        self.logger.info("=" * 55)
        self.logger.info("  Port Status Monitor — Controller Started")
        self.logger.info("=" * 55)

        # Background thread: print status table every 15 seconds
        self.monitor_thread = hub.spawn(self._status_display_loop)

    # ─────────────────────────────────────────────────
    # Switch connects — install table-miss + log ports
    # ─────────────────────────────────────────────────
    @set_ev_cls(ofp_event.EventOFPSwitchFeatures, CONFIG_DISPATCHER)
    def switch_features_handler(self, ev):
        datapath = ev.msg.datapath
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        dpid = datapath.id

        self.mac_table.setdefault(dpid, {})
        self.port_state_table.setdefault(dpid, {})

        self.logger.info(f"\033[92m[CONNECTED] Switch dpid={dpid:016x}\033[0m")

        # Table-miss: send unmatched packets to controller
        match = parser.OFPMatch()
        actions = [
            parser.OFPActionOutput(ofproto.OFPP_CONTROLLER, ofproto.OFPCML_NO_BUFFER)
        ]
        self._add_flow(datapath, priority=0, match=match, actions=actions)

        # Request port descriptions to populate initial state
        req = parser.OFPPortDescStatsRequest(datapath, 0)
        datapath.send_msg(req)

    # ─────────────────────────────────────────────────
    # Port description reply — populate initial state
    # ─────────────────────────────────────────────────
    @set_ev_cls(ofp_event.EventOFPPortDescStatsReply, MAIN_DISPATCHER)
    def port_desc_stats_reply_handler(self, ev):
        datapath = ev.msg.datapath
        dpid = datapath.id
        ofproto = datapath.ofproto

        self.port_state_table.setdefault(dpid, {})

        self.logger.info(f"\n{'─'*50}")
        self.logger.info(f"  Initial Port Status — Switch {dpid:016x}")
        self.logger.info(f"{'─'*50}")

        for port in ev.msg.body:
            if port.port_no >= ofproto.OFPP_MAX:
                continue  # Skip special ports (LOCAL, etc.)

            link_down = bool(port.state & ofproto.OFPPS_LINK_DOWN)
            state_str = "DOWN" if link_down else "UP"
            port_name = port.name.decode("utf-8", errors="replace").strip("\x00")

            self.port_state_table[dpid][port.port_no] = {
                "name": port_name,
                "state": state_str,
            }
            color = "\033[91m" if state_str == "DOWN" else "\033[92m"
            self.logger.info(
                f"  Port {port.port_no:3d} ({port_name:8s}) → {color}{state_str}\033[0m"
            )

        self.logger.info(f"{'─'*50}")

    # ─────────────────────────────────────────────────
    # PORT STATUS CHANGE — Core of this project
    # ─────────────────────────────────────────────────
    @set_ev_cls(ofp_event.EventOFPPortStatus, MAIN_DISPATCHER)
    def port_status_handler(self, ev):
        msg = ev.msg
        datapath = msg.datapath
        dpid = datapath.id
        ofproto = datapath.ofproto
        reason = msg.reason
        port_desc = msg.desc
        port_no = port_desc.port_no
        port_name = port_desc.name.decode("utf-8", errors="replace").strip("\x00")

        # Determine reason string
        reason_map = {
            ofproto.OFPPR_ADD: "PORT_ADDED",
            ofproto.OFPPR_DELETE: "PORT_DELETED",
            ofproto.OFPPR_MODIFY: "PORT_MODIFIED",
        }
        reason_str = reason_map.get(reason, f"REASON_{reason}")

        # Determine link state
        link_down = bool(port_desc.state & ofproto.OFPPS_LINK_DOWN)
        state_str = "DOWN" if link_down else "UP"

        # Build event record
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        event = {
            "timestamp": timestamp,
            "dpid": f"{dpid:016x}",
            "port_no": port_no,
            "port_name": port_name,
            "reason": reason_str,
            "state": state_str,
        }
        self.event_history.append(event)

        # Update state table
        self.port_state_table.setdefault(dpid, {})
        prev_state = self.port_state_table[dpid].get(port_no, {}).get("state", "UNKNOWN")
        self.port_state_table[dpid][port_no] = {"name": port_name, "state": state_str}

        # Generate alert
        alert = (
            f"Switch {dpid:016x} | Port {port_no} ({port_name}) | "
            f"{reason_str} | {prev_state} → {state_str}"
        )
        log_event(alert)

        # Extra alert for link DOWN
        if state_str == "DOWN" and reason_str == "PORT_MODIFIED":
            log_event(f"⚠️  LINK DOWN DETECTED on port {port_no} ({port_name}) of switch {dpid:016x}")

    # ─────────────────────────────────────────────────
    # PACKET_IN — Learning switch (standard forwarding)
    # ─────────────────────────────────────────────────
    @set_ev_cls(ofp_event.EventOFPPacketIn, MAIN_DISPATCHER)
    def packet_in_handler(self, ev):
        msg = ev.msg
        datapath = msg.datapath
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        in_port = msg.match["in_port"]
        dpid = datapath.id

        pkt = packet.Packet(msg.data)
        eth_pkt = pkt.get_protocol(ethernet.ethernet)
        if eth_pkt is None:
            return
        if eth_pkt.ethertype == ether_types.ETH_TYPE_LLDP:
            return  # Ignore LLDP

        src_mac = eth_pkt.src
        dst_mac = eth_pkt.dst

        # Learn source MAC
        self.mac_table.setdefault(dpid, {})
        self.mac_table[dpid][src_mac] = in_port

        # Lookup destination
        out_port = self.mac_table[dpid].get(dst_mac, ofproto.OFPP_FLOOD)

        actions = [parser.OFPActionOutput(out_port)]

        # Install flow rule if destination is known
        if out_port != ofproto.OFPP_FLOOD:
            match = parser.OFPMatch(in_port=in_port, eth_dst=dst_mac, eth_src=src_mac)
            self._add_flow(datapath, priority=1, match=match, actions=actions, idle_timeout=30)

        # Send packet out
        data = msg.data if msg.buffer_id == ofproto.OFP_NO_BUFFER else None
        out = parser.OFPPacketOut(
            datapath=datapath,
            buffer_id=msg.buffer_id,
            in_port=in_port,
            actions=actions,
            data=data,
        )
        datapath.send_msg(out)

    # ─────────────────────────────────────────────────
    # Helper: Add a flow rule
    # ─────────────────────────────────────────────────
    def _add_flow(self, datapath, priority, match, actions, idle_timeout=0, hard_timeout=0):
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        instructions = [
            parser.OFPInstructionActions(ofproto.OFPIT_APPLY_ACTIONS, actions)
        ]
        mod = parser.OFPFlowMod(
            datapath=datapath,
            priority=priority,
            match=match,
            instructions=instructions,
            idle_timeout=idle_timeout,
            hard_timeout=hard_timeout,
        )
        datapath.send_msg(mod)

    # ─────────────────────────────────────────────────
    # Background: Print port status every 15 seconds
    # ─────────────────────────────────────────────────
    def _status_display_loop(self):
        hub.sleep(5)  # wait for switch to connect first
        while True:
            self._print_status_table()
            hub.sleep(15)

    def _print_status_table(self):
        if not self.port_state_table:
            return
        print("\n\033[96m╔══════════════════════════════════════════════╗")
        print("║       CURRENT PORT STATUS TABLE              ║")
        print(f"║  {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}                      ║")
        print("╠══════════════════════════════════════════════╣\033[0m")

        for dpid_str, ports in self.port_state_table.items():
            print(f"\033[96m  Switch: {dpid_str}\033[0m")
            for port_no, info in sorted(ports.items()):
                color = "\033[91m" if info["state"] == "DOWN" else "\033[92m"
                print(
                    f"    Port {port_no:3d}  {info['name']:10s}  {color}{info['state']:4s}\033[0m"
                )

        print(f"\033[96m  Total events logged: {len(self.event_history)}\033[0m")
        print("\033[96m╚══════════════════════════════════════════════╝\033[0m\n")
