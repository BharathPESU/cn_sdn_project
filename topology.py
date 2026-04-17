"""
topology.py — Mininet Topology for Port Status Monitoring Tool
Problem 13 | UE24CS252B Computer Networks

Topology:
    h1 ──┐
    h2 ──┤── s1 (OpenFlow 1.3)
    h3 ──┘

Run AFTER starting the Ryu controller in a separate terminal.
"""

from mininet.net import Mininet
from mininet.node import RemoteController, OVSSwitch
from mininet.topo import Topo
from mininet.link import TCLink
from mininet.log import setLogLevel, info
from mininet.cli import CLI
import time


class PortMonitorTopo(Topo):
    """Single switch, 3 hosts topology."""

    def build(self):
        # One OpenFlow 1.3 switch
        s1 = self.addSwitch("s1", protocols="OpenFlow13")

        # Three hosts
        h1 = self.addHost("h1", ip="10.0.0.1/24", mac="00:00:00:00:00:01")
        h2 = self.addHost("h2", ip="10.0.0.2/24", mac="00:00:00:00:00:02")
        h3 = self.addHost("h3", ip="10.0.0.3/24", mac="00:00:00:00:00:03")

        # Links with 10Mbps bandwidth and 5ms delay (realistic simulation)
        self.addLink(h1, s1, bw=10, delay="5ms")
        self.addLink(h2, s1, bw=10, delay="5ms")
        self.addLink(h3, s1, bw=10, delay="5ms")


def run():
    setLogLevel("info")

    topo = PortMonitorTopo()
    net = Mininet(
        topo=topo,
        controller=RemoteController("c0", ip="127.0.0.1", port=6633),
        switch=OVSSwitch,
        link=TCLink,
        autoSetMacs=False,
    )

    net.start()

    info("\n*** Waiting for controller to configure switch...\n")
    time.sleep(3)

    info("\n*** Running initial connectivity test (pingAll)\n")
    net.pingAll()

    info("\n*** Network ready. Opening Mininet CLI.\n")
    info("*** Try these test commands:\n")
    info("    pingall                        — test all connectivity\n")
    info("    link s1 h1 down               — simulate port down\n")
    info("    link s1 h1 up                 — bring port back up\n")
    info("    h1 iperf -s &                 — start iperf server on h1\n")
    info("    h2 iperf -c 10.0.0.1 -t 5    — run throughput test\n")
    info("    h1 ping -c 3 10.0.0.2         — ping h1 → h2\n")

    CLI(net)

    net.stop()
    info("*** Network stopped. Check port_events.log for logged events.\n")


if __name__ == "__main__":
    run()
