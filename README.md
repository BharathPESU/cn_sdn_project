# Problem 13: SDN Port Status Monitoring Tool

**Course**: UE24CS252B — Computer Networks  
**Controller**: Ryu (OpenFlow 1.3)  
**Emulator**: Mininet  

---

## Problem Statement

Monitor and log switch port status changes in an SDN network. The controller must:
- Detect port **up/down** events in real time
- **Log** all changes with timestamps to a file
- **Generate alerts** in the console with color coding
- **Display** a live port status table

---

## Setup & Execution

### Prerequisites

```bash
sudo apt install mininet openvswitch-switch wireshark iperf3 -y
# Install Docker if not already installed
sudo apt install docker.io -y
sudo systemctl start docker
sudo usermod -aG docker $USER  # Log out and back in for this to take effect
```

### Run the Project

**Terminal 1 — Start Ryu Controller (using Docker):**

1. Build the Docker image (only once):
   ```bash
   docker build -t ryu-port-monitor .
   ```

2. Run the Ryu controller:
   ```bash docker run --rm -it -v "$(pwd)":/app -p 6633:6633 -p 6653:6653 ryu-port-monitor
   


   ```

**Terminal 2 — Start Mininet Topology:**
```bash
sudo python3 topology.py
```

---

## Troubleshooting

### Error: "RTNETLINK answers: File exists"
If you get this error when starting `topology.py`, it means a previous Mininet session didn't close properly. Run the following command to clean up:
```bash
sudo mn -c
```
Then try running the topology again.

---

## Test Scenarios

### Scenario 1: Port Down Detection
Inside Mininet CLI:
```
mininet> link s1 h1 down
mininet> pingall
mininet> link s1 h1 up
mininet> pingall
```
**Expected**: Controller logs PORT_MODIFIED event with state change UP → DOWN, then DOWN → UP. pingall shows packet loss while port is down.

### Scenario 2: Normal Forwarding + Throughput
Inside Mininet CLI:
```
mininet> h1 iperf -s &
mininet> h2 iperf -c 10.0.0.1 -t 5
mininet> h1 ping -c 5 10.0.0.2
```
**Expected**: iperf shows ~10 Mbps throughput (link bandwidth limit). Ping shows ~5ms RTT (link delay). No port events logged.

---

## Expected Output

### Controller Terminal (Ryu)
```
[CONNECTED] Switch dpid=0000000000000001
Initial Port Status — Switch 0000000000000001
  Port   1 (s1-eth1  ) → UP
  Port   2 (s1-eth2  ) → UP
  Port   3 (s1-eth3  ) → UP

[ALERT] 2026-04-13 10:30:15 | Switch 0000000000000001 | Port 1 (s1-eth1) | PORT_MODIFIED | UP → DOWN
[ALERT] 2026-04-13 10:30:15 | ⚠️  LINK DOWN DETECTED on port 1 (s1-eth1) of switch 0000000000000001
```

### port_events.log
```
2026-04-13 10:30:15 | Switch 0000000000000001 | Port 1 (s1-eth1) | PORT_MODIFIED | UP → DOWN
2026-04-13 10:30:22 | Switch 0000000000000001 | Port 1 (s1-eth1) | PORT_MODIFIED | DOWN → UP
```

---

## Flow Table Verification

```bash
# Run in a third terminal while Mininet is running
sudo ovs-ofctl -O OpenFlow13 dump-flows s1
```

---

## References

1. Ryu SDN Framework — https://ryu.readthedocs.io/
2. OpenFlow 1.3 Specification — https://opennetworking.org/
3. Mininet Documentation — https://mininet.org/
4. OVS OpenFlow reference — https://docs.openvswitch.org/
