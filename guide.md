# SDN Port Status Monitoring Tool - Guide

## 1) What this project does
This project is an SDN (Software Defined Networking) monitoring tool built on the Ryu controller and Mininet emulator. It:
- Detects switch port state changes (UP/DOWN) in real time
- Logs all port events with timestamps to a file
- Prints color-coded alerts in the controller console
- Shows a live, periodically refreshed port status table
- Also behaves like a basic learning switch for normal forwarding

## 2) Components and files
- Dockerfile: Builds a container image with Ryu and its dependencies.
- port_monitor.py: The Ryu controller application that monitors ports and handles forwarding.
- topology.py: Mininet script that creates a simple topology (one switch, three hosts).
- README.md: Setup, run commands, and expected output examples.
- port_events.log: Output file created at runtime (event log).

## 3) Architecture overview
Data plane:
- Open vSwitch (OVS) switch running OpenFlow 1.3
- Three hosts connected to one switch

Control plane:
- Ryu controller application (port_monitor.py)
- Connects to the switch and receives events

Key event flow:
1. Switch connects to controller.
2. Controller installs a table-miss flow so unknown packets go to the controller.
3. Controller requests port descriptions to build the initial port state table.
4. When a port changes state, the switch sends a PORT_STATUS event.
5. Controller logs the event and updates the live table.

## 4) How the controller works (port_monitor.py)

### 4.1 Logging setup
- Logs to a file named port_events.log using Python logging.
- Also prints alerts to the terminal in color.
- Each alert includes timestamp, switch DPID, port, reason, and state change.

### 4.2 Data structures
- mac_table: Learns MAC addresses for forwarding. Format: {dpid: {mac: port}}.
- port_state_table: Tracks port status. Format: {dpid: {port_no: {name, state}}}.
- event_history: List of all port events observed by the controller.

### 4.3 Switch connection handling
- Event: EventOFPSwitchFeatures
- Actions:
  - Adds a table-miss flow rule to send unknown packets to controller.
  - Requests port descriptions to learn initial port states.

### 4.4 Initial port status discovery
- Event: EventOFPPortDescStatsReply
- Actions:
  - Reads each port's state and name.
  - Skips special ports (LOCAL and controller ports).
  - Stores UP/DOWN state in port_state_table.
  - Prints an initial status table to the console.

### 4.5 Port status change handling (core feature)
- Event: EventOFPPortStatus
- Steps:
  1. Parse event reason: PORT_ADDED, PORT_DELETED, or PORT_MODIFIED.
  2. Check the port's link state (UP or DOWN).
  3. Update the port_state_table with the new state.
  4. Append event details to event_history.
  5. Log the event to the console and to port_events.log.
  6. If a link goes DOWN on a PORT_MODIFIED event, print an extra warning.

### 4.6 Learning switch forwarding
- Event: EventOFPPacketIn
- Behavior:
  - Learns source MAC to port mapping.
  - For known destination MACs, installs a unicast flow entry.
  - For unknown destinations, floods the packet.
- This keeps normal traffic working while monitoring is active.

### 4.7 Live port status table
- Background thread prints a table every 15 seconds.
- Table includes switch ID, each port name, and current state.
- Also prints the total number of logged events.

## 5) How the Mininet topology works (topology.py)
- Creates one switch (s1) with OpenFlow 1.3.
- Creates three hosts (h1, h2, h3) with fixed IP and MAC.
- Links each host to the switch with 10 Mbps bandwidth and 5 ms delay.
- Starts Mininet and runs pingAll once to confirm connectivity.
- Opens Mininet CLI for manual commands and tests.

Topology diagram:

h1 ---\
       \
        s1 (OpenFlow 1.3)
       /
h2 ---/

h3 connects to s1 as a third link.

## 6) Dockerfile explanation
- Uses python:3.9-slim base image.
- Installs build tools and libraries for Ryu dependencies.
- Pins setuptools < 58.0.0 and eventlet 0.30.2 for Ryu compatibility.
- Installs ryu via pip.
- Copies project into /app and sets ryu-manager as entrypoint.

## 7) How to run (high-level)
1) Build the Docker image:
   docker build -t ryu-port-monitor .

2) Run the controller:
   docker run --rm -it -v "$(pwd)":/app -p 6633:6633 -p 6653:6653 ryu-port-monitor

3) Start the Mininet topology in another terminal:
   sudo python3 topology.py

## 8) Example demo flow for explanation
You can describe this sequence to your instructor:
1. Start Ryu controller (in Docker).
2. Start Mininet topology.
3. Controller prints initial port table (all UP).
4. In Mininet, run: link s1 h1 down
5. Controller receives PORT_STATUS event and prints alert.
6. port_events.log receives a new line with the change.
7. Run: link s1 h1 up to restore the link.

## 9) What to highlight during explanation
- OpenFlow events provide real-time port state changes.
- The controller can both monitor and forward traffic.
- Clear separation of data plane (OVS) and control plane (Ryu).
- Logging is persistent, so changes are recorded for later review.
- Live status table gives operators a quick view of network health.

## 10) Common issues
- If Mininet fails with "RTNETLINK answers: File exists", run:
  sudo mn -c
- Ensure the Docker container is running before starting Mininet.

## 11) Output files
- port_events.log: Each line has timestamp, switch ID, port number, event type, and state change.
