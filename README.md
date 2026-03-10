<p align="center">
  <img src="https://img.shields.io/badge/Python-3.7+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Tkinter-GUI-FF6F00?style=for-the-badge&logo=python&logoColor=white" alt="Tkinter">
  <img src="https://img.shields.io/badge/TCP-Socket%20Programming-00C853?style=for-the-badge&logo=gnu-bash&logoColor=white" alt="TCP">
  <img src="https://img.shields.io/badge/LaTeX-Report-008080?style=for-the-badge&logo=latex&logoColor=white" alt="LaTeX">
  <img src="https://img.shields.io/badge/License-Educational-blueviolet?style=for-the-badge" alt="License">
</p>

<h1 align="center">🌐 Socket Programming Visualization Framework</h1>

<p align="center">
  <b>Multi-Client TCP Chat Servers</b> — <code>poll()</code> · <code>select()</code> · <code>Multithreading</code><br>
  <i>A complete educational framework with real-time GUI visualization, TikZ diagrams, and LaTeX report</i>
</p>

---

## 📑 Table of Contents

| # | Section | Description |
|---|---------|-------------|
| 🎯 | [Assignment Questions](#-assignment-questions) | The 4 questions this project answers |
| 🏗️ | [Architecture](#%EF%B8%8F-architecture) | System design & data flow |
| ⚡ | [Quick Start](#-quick-start) | Get running in 60 seconds |
| 🔧 | [Setup Options](#-setup-options) | venv / conda / system Python |
| 📘 | [Q1 — poll() Server](#-q1--poll-server-step-by-step-tutorial) | Step-by-step poll() tutorial |
| 📗 | [Q2 — Threaded Server](#-q2--threaded-server-step-by-step-tutorial) | Step-by-step threading tutorial |
| 📙 | [Q3 — select() Server](#-q3--select-server-step-by-step-tutorial) | Step-by-step select() tutorial |
| 📊 | [Q4 — Visualization Dashboard](#-q4--visualization-dashboard-step-by-step-tutorial) | Step-by-step GUI dashboard tutorial |
| 🖥️ | [Viewing Everything](#%EF%B8%8F-viewing-everything--all-methods) | All ways to view output & diagrams |
| 🌍 | [LAN Multi-PC Setup](#-lan-multi-pc-setup) | Run across machines |
| 💬 | [I/O Format & Examples](#-io-format--examples) | Sample sessions & output |
| 📁 | [Project Structure](#-project-structure) | File tree |
| 📄 | [Report & Diagrams](#-report--diagrams) | LaTeX report & TikZ diagrams |

---

## 🎯 Assignment Questions

This project answers **4 questions** from the Computer Networks Socket Programming Lab:

<table>
<tr>
<td width="60" align="center">📘</td>
<td><b>Q1 — poll() I/O Multiplexing Server</b></td>
<td>Build a multi-client TCP chat server using <code>poll()</code> for I/O multiplexing. Monitor multiple file descriptors without threads.</td>
</tr>
<tr>
<td width="60" align="center">📗</td>
<td><b>Q2 — Multithreaded Server</b></td>
<td>Build a multi-client TCP chat server using <code>threading.Thread</code>. Spawn one thread per client with mutex-protected shared state.</td>
</tr>
<tr>
<td width="60" align="center">📙</td>
<td><b>Q3 — select() I/O Multiplexing Server</b></td>
<td>Build a multi-client TCP chat server using <code>select()</code> with fd_sets. Understand the <code>FD_SETSIZE</code> limitation and fd_set rebuilding.</td>
</tr>
<tr>
<td width="60" align="center">📊</td>
<td><b>Q4 — Real-Time Visualization</b></td>
<td>A Tkinter GUI dashboard that runs any of the 3 servers and visualizes network topology, socket events, timelines, and code execution in real time.</td>
</tr>
</table>

### 🔑 Key Differences at a Glance

```
┌─────────────────────────────────────────────────────────────────────┐
│                    CONCURRENCY MECHANISM COMPARISON                 │
├─────────────┬──────────────────┬──────────────────┬─────────────────┤
│  Feature    │   poll()  (Q1)   │  select()  (Q3)  │ Threads   (Q2)  │
├─────────────┼──────────────────┼──────────────────┼─────────────────┤
│ Model       │ I/O Multiplexing │ I/O Multiplexing │ Multithreading  │
│ Blocking    │ poll() call      │ select() call    │ recv() per thd  │
│ FD Limit    │ ✅ None          │ ❌ 1024          │ ✅ OS threads   │
│ Modifies FD │ ✅ No            │ ❌ Yes (rebuild) │ ➖ N/A          │
│ Shared State│ Single-threaded  │ Single-threaded  │ 🔒 Lock needed  │
│ Scalability │ ⭐⭐⭐           │ ⭐⭐             │ ⭐⭐            │
│ Complexity  │ Medium           │ Medium           │ Low per-client  │
└─────────────┴──────────────────┴──────────────────┴─────────────────┘
```

---

## 🏗️ Architecture

### Network Topology

```
                    ┌──────────────────────────┐
 ┌─────────────┐    │   🖥️  SERVER             │   ┌──────────────┐
 │  📱 Client A│ ◄──┤   192.168.1.1:5000       ├──►│  📱 Client B │
 │ 192.168.1.10│    │                          │   │ 192.168.1.11 │
 └─────────────┘    │  ┌─────────┐ ┌────────┐  │   └──────────────┘
                    │  │ poll()  │ │select()│  │
 ┌─────────────┐    │  │ Thread  │ │ fd_set │  │   ┌──────────────┐
 │  📱 Client C │◄──┤  └─────────┘ └────────┘  ├──►│  📱 Client D │
 │ 192.168.1.12│    │      TCP Connections     │   │ 192.168.1.13 │
 └─────────────┘    └──────────────────────────┘   └──────────────┘
```

### Message Broadcast Flow

```
  📱 Client A                🖥️ Server               📱 Client B
       │                         │                         │
       │  ──── "Hello!" ────►    │                         │
       │                         │  ──── broadcast ────►   │
       │                         │                         │
       │                         │               📱 Client C
       │                         │  ──── broadcast ────►   │
       │    ✗ (skip sender)      │                         │
       │                         │                         │
```

### poll() Event Loop (Q1)

```
    ┌─────────────────────────────────────────────┐
    │              poll() blocks                  │
    │         waiting for events...               │
    └────────────────────┬────────────────────────┘
                         │ event!
              ┌──────────┴──────────┐
              ▼                     ▼
      ┌──────────────┐     ┌───────────────┐
      │ 🟢 Server FD │     │ 🔵 Client FD  │
      │   accept()   │     │   recv()      │
      │ + register   │     │   + broadcast │
      └──────────────┘     └───────┬───────┘
                                   │
                           ┌───────┴───────┐
                           ▼               ▼
                    ┌──────────┐    ┌──────────┐
                    │ 📨 Data  │    │ 🔴 Close │
                    │broadcast │    │unregister│
                    └──────────┘    └──────────┘
```

### select() Event Loop (Q3)

```
    ┌─────────────────────────────────────────────┐
    │ Build fd_sets: readfds, writefds, exceptfds │
    └────────────────────┬────────────────────────┘
                         ▼
    ┌─────────────────────────────────────────────┐
    │ ⚠️  select() blocks — MODIFIES fd_sets!     │
    │     Returns ONLY ready fds                  │
    └────────────────────┬────────────────────────┘
                         │
              ┌──────────┴──────────┐
              ▼                     ▼
      ┌──────────────┐     ┌───────────────┐
      │ 🟢 Server    │     │ 🔵 Client     │
      │   accept()   │     │   recv()      │
      │ + append     │     │   + broadcast │
      └──────────────┘     └───────────────┘
              │                     │
              └──────────┬──────────┘
                         ▼
              ┌──────────────────────┐
              │ 🔄 Rebuild fd_sets   │
              │    (required!)       │
              └──────────────────────┘
```

### Threaded Architecture (Q2)

```
    ┌─────────────────────────────────────────┐
    │        🧵 Main Thread                   │
    │   while True: client = accept()         │
    │   Thread(handle_client).start()         │
    └────┬──────────┬──────────┬──────────────┘
         │ spawn    │ spawn    │ spawn
         ▼          ▼          ▼
    ┌─────────┐ ┌─────────┐ ┌─────────┐
    │Thread 1 │ │Thread 2 │ │Thread 3 │
    │Client A │ │Client B │ │Client C │
    │recv()   │ │recv()   │ │recv()   │
    │send()   │ │send()   │ │send()   │
    └────┬────┘ └────┬────┘ └────┬────┘
         │   🔒      │  🔒       │ 🔒
         └───────────┴───────────┘
                     │
         ┌────────────────────────┐
         │ 🔐 Shared clients dict │
         │  threading.Lock()      │
         └────────────────────────┘
```

---

## ⚡ Quick Start

> **Prerequisites:** Python 3.7+ with Tkinter

```bash
# Clone/navigate to the project
cd socket-visualizer

# Terminal 1 — Start a server (pick one)
python3 servers/poll_server.py --port 5000         # Q1
python3 servers/threaded_server.py --port 5002     # Q2
python3 servers/select_server.py --port 5001       # Q3

# Terminal 2 — Connect a client
python3 clients/client_cli.py --host 127.0.0.1 --port 5000

# Terminal 3 — Connect another client
python3 clients/client_cli.py --host 127.0.0.1 --port 5000

# Or launch the full visualization dashboard (Q4)
python3 main.py

# Launch in demo mode (auto-starts server + simulated clients)
python3 main.py --demo

# Launch with a specific server pre-selected
python3 main.py --server poll --port 5000
```

---

## 🔧 Setup Options

<details>
<summary>🅰️ <b>Option A: Python Virtual Environment (venv)</b> — Recommended ✅</summary>

```bash
# 1. Navigate to the project
cd socket-visualizer

# 2. Create virtual environment
python3 -m venv venv

# 3. Activate
source venv/bin/activate            # Linux/macOS
# venv\Scripts\activate.bat         # Windows CMD
# venv\Scripts\Activate.ps1         # Windows PowerShell

# 4. Install (stdlib only — validates setup)
pip install -r requirements.txt

# 5. Verify tkinter
python -c "import tkinter; print('✅ tkinter OK')"

# 6. Run servers/clients/visualizer (see below)

# 7. Deactivate when done
deactivate
```

> **If `python3 -m venv` fails:**
> ```bash
> sudo apt install python3-full python3-venv python3-tk   # Debian/Ubuntu
> sudo dnf install python3-tkinter                        # Fedora
> sudo pacman -S python tk                                # Arch Linux
> ```

</details>

<details>
<summary>🅱️ <b>Option B: Conda Environment</b></summary>

```bash
# 1. Create environment
conda create -n socketviz python=3.11 tk -y

# 2. Activate
conda activate socketviz

# 3. Verify
python -c "import tkinter; print('✅ tkinter OK')"
python -c "import select; print('✅ select OK')"

# 4. Run servers/clients/visualizer
cd socket-visualizer
python servers/poll_server.py --port 5000

# 5. Deactivate
conda deactivate

# Remove later: conda env remove -n socketviz
```

</details>

<details>
<summary>🅲 <b>Option C: System Python (Quick)</b></summary>

```bash
# Install tkinter if needed
sudo apt-get install python3-tk   # Debian/Ubuntu

# Run directly
cd socket-visualizer
python3 servers/poll_server.py --port 5000
```

> ⚠️ On newer Debian/Ubuntu, `pip install` may fail with `externally-managed-environment`. Use Options A or B instead.

</details>

---

## 📘 Q1 — poll() Server (Step-by-Step Tutorial)

> **Goal:** Multi-client TCP chat server using `poll()` I/O multiplexing

### 🔍 How poll() Works

| Step | Action                 | Details                                   |
|------|------------------------|-------------------------------------------|
| 1️⃣   | Create `poll` object   | `poller = select.poll()`                  |
| 2️⃣   | Register server socket | `poller.register(server_fd, POLLIN)`      |
| 3️⃣   | Call `poll()`          | Blocks until at least one FD is ready     |
| 4️⃣   | Iterate events         | `for fd, mask in events:`                 |
| 5️⃣   | Server FD ready →      | `accept()` new client, register with poll |
| 6️⃣   | Client FD ready →      | `recv()` data, `broadcast()` to others    |
| 7️⃣   | Client disconnects →   | `unregister()` FD, `close()` socket       |

### 🚀 Tutorial: Run the poll() Server

**Step 1 — Open your first terminal and start the server:**

```bash
python3 servers/poll_server.py --host 0.0.0.0 --port 5000
```

✅ **Expected outcome:** The server starts and waits for connections:
```
[POLL SERVER] Listening on 0.0.0.0:5000
[POLL SERVER] Server socket fd=3 registered with poll()
[POLL SERVER] Waiting for connections...
```

**Step 2 — Open a second terminal and connect Client 1:**

```bash
python3 clients/client_cli.py --host 127.0.0.1 --port 5000
```

✅ **Expected outcome (Client 1 terminal):** You are connected and receive a welcome message:
```
[*] Connected to 127.0.0.1:5000
[SERVER] Welcome! You are 127.0.0.1:43210
```

✅ **Expected outcome (Server terminal):** The server logs the new connection:
```
[+] Client connected: 127.0.0.1:43210 (fd=4)
```

**Step 3 — Open a third terminal and connect Client 2:**

```bash
python3 clients/client_cli.py --host 127.0.0.1 --port 5000
```

✅ **Expected outcome (Client 2 terminal):**
```
[*] Connected to 127.0.0.1:5000
[SERVER] Welcome! You are 127.0.0.1:43211
```

✅ **Expected outcome (Server terminal):**
```
[+] Client connected: 127.0.0.1:43211 (fd=5)
```

**Step 4 — Type a message in Client 1's terminal and press Enter:**

```
Hello everyone!
```

✅ **Expected outcome (Client 2 terminal):** The message is broadcast to all other clients:
```
[127.0.0.1:43210] Hello everyone!
```

✅ **Expected outcome (Server terminal):** The server logs the message:
```
[MSG] 127.0.0.1:43210: Hello everyone!
```

**Step 5 — Type `quit` in Client 2's terminal to disconnect:**

✅ **Expected outcome (Server terminal):** The server detects the disconnection:
```
[-] Client disconnected: 127.0.0.1:43211 (fd=5)
```

> 💡 **Tip:** You can also use the GUI client instead: `python3 clients/client_gui.py` → Enter `127.0.0.1:5000` → Click Connect

### 💡 Key Advantages of poll()
- ✅ No `FD_SETSIZE` limit (unlike select)
- ✅ Does NOT modify input arrays
- ✅ Single-threaded — no locks needed
- ✅ O(n) scanning of `pollfd` array

---

## 📗 Q2 — Threaded Server (Step-by-Step Tutorial)

> **Goal:** Multi-client TCP chat server using `threading.Thread` — one thread per client

### 🔍 How Threads Work

| Step | Action                | Details                                |
|------|-----------------------|----------------------------------------|
| 1️⃣   | Main thread loops     | `while True: client = accept()`        |
| 2️⃣   | Spawn thread          | `Thread(target=handle_client).start()` |
| 3️⃣   | Thread handles client | Dedicated `recv()`/`send()` loop       |
| 4️⃣   | Broadcast with lock   | `with clients_lock: sendall()`         |
| 5️⃣   | Client disconnects    | Thread exits, socket closed            |

### 🚀 Tutorial: Run the Threaded Server

**Step 1 — Open your first terminal and start the threaded server:**

```bash
python3 servers/threaded_server.py --host 0.0.0.0 --port 5002
```

✅ **Expected outcome:** The server starts and listens for connections:
```
[THREADED SERVER] Listening on 0.0.0.0:5002
```

**Step 2 — Open a second terminal and connect Client 1:**

```bash
python3 clients/client_cli.py --host 127.0.0.1 --port 5002
```

✅ **Expected outcome (Client 1 terminal):**
```
[*] Connected to 127.0.0.1:5002
[SERVER] Welcome! You are 127.0.0.1:43210
```

✅ **Expected outcome (Server terminal):** Notice a new thread is spawned:
```
[+] Client connected: 127.0.0.1:43210 — Thread: Thread-1
```

**Step 3 — Open a third terminal and connect Client 2:**

```bash
python3 clients/client_cli.py --host 127.0.0.1 --port 5002
```

✅ **Expected outcome (Server terminal):** A second thread is created:
```
[+] Client connected: 127.0.0.1:43211 — Thread: Thread-2
```

**Step 4 — Send a message from Client 1:**

```
Hey there!
```

✅ **Expected outcome (Client 2 terminal):** The message is broadcast:
```
[127.0.0.1:43210] Hey there!
```

✅ **Expected outcome (Server terminal):**
```
[MSG] 127.0.0.1:43210: Hey there!
```

**Step 5 — Disconnect Client 2 by typing `quit`:**

✅ **Expected outcome (Server terminal):** The thread exits cleanly:
```
[-] Client disconnected: 127.0.0.1:43211
```

> 💡 **Observe:** Each client gets its own thread. The server uses `threading.Lock()` to protect the shared clients dictionary during broadcasts.

### 💡 Key Characteristics of Threading
- ✅ Simple per-client logic (each thread has its own recv loop)
- ✅ Python GIL allows true I/O concurrency
- ⚠️ Shared state needs `threading.Lock()` (mutex)
- ⚠️ ~8MB stack per thread on Linux
- ⚠️ More overhead than I/O multiplexing

---

## 📙 Q3 — select() Server (Step-by-Step Tutorial)

> **Goal:** Multi-client TCP chat server using `select()` I/O multiplexing with fd_sets

### 🔍 How select() Works

| Step | Action | Details |
|------|--------|---------|
| 1️⃣ | Build 3 fd_sets | `readfds`, `writefds`, `exceptfds` |
| 2️⃣ | Call `select()` | Blocks until at least one FD ready |
| 3️⃣ | Returns **modified** sets | ⚠️ Only contains ready FDs! |
| 4️⃣ | Iterate readable | `for sock in readable:` |
| 5️⃣ | Server ready → | `accept()`, add to `sockets_list` |
| 6️⃣ | Client ready → | `recv()` data, `broadcast()` |
| 7️⃣ | Client disconnects → | Remove from list, `close()` |
| 8️⃣ | **Rebuild fd_sets** | ⚠️ Required! select() modifies them |

### 🚀 Tutorial: Run the select() Server

**Step 1 — Open your first terminal and start the select() server:**

```bash
python3 servers/select_server.py --host 0.0.0.0 --port 5001
```

✅ **Expected outcome:** The server starts using `select()` with fd_sets:
```
[SELECT SERVER] Listening on 0.0.0.0:5001
[SELECT SERVER] Using select() with readfds
```

**Step 2 — Open a second terminal and connect Client 1:**

```bash
python3 clients/client_cli.py --host 127.0.0.1 --port 5001
```

✅ **Expected outcome (Client 1 terminal):**
```
[*] Connected to 127.0.0.1:5001
[SERVER] Welcome! You are 127.0.0.1:43210
```

✅ **Expected outcome (Server terminal):**
```
[+] Client connected: 127.0.0.1:43210
```

**Step 3 — Open a third terminal and connect Client 2:**

```bash
python3 clients/client_cli.py --host 127.0.0.1 --port 5001
```

✅ **Expected outcome (Server terminal):**
```
[+] Client connected: 127.0.0.1:43211
```

**Step 4 — Send a message from Client 1:**

```
Hi from select!
```

✅ **Expected outcome (Client 2 terminal):** The message arrives via broadcast:
```
[127.0.0.1:43210] Hi from select!
```

✅ **Expected outcome (Server terminal):**
```
[MSG] 127.0.0.1:43210: Hi from select!
```

**Step 5 — Disconnect Client 2 by typing `quit`:**

✅ **Expected outcome (Server terminal):**
```
[-] Client disconnected: 127.0.0.1:43211
```

> 💡 **Observe:** Unlike poll(), the `select()` server must rebuild its fd_sets every loop iteration because `select()` modifies them in place. It's also limited to `FD_SETSIZE` (1024) file descriptors.

### 💡 Key Characteristics of select()
- ⚠️ Limited to `FD_SETSIZE` (typically 1024)
- ⚠️ **Modifies** input fd_sets — must rebuild each loop
- ✅ Single-threaded, no locks needed
- ✅ Widely available `POSIX` API
- ✅ Simpler API than poll()

---

## 📊 Q4 — Visualization Dashboard (Step-by-Step Tutorial)

> **Goal:** Real-time GUI that visualizes any of the 3 servers running with live network topology, events, and code tracking

### 🚀 Tutorial: Launch the Dashboard

**Step 1 — Launch the visualizer:**

```bash
python3 main.py
```

✅ **Expected outcome:** A dark-themed Tkinter GUI window opens with a control panel at the top (server type dropdown, host/port fields, and control buttons) and 9 tabbed panels below.

**Step 2 — Select a server type and start it:**

- Choose **poll** from the server type dropdown (or `select` / `threaded`)
- Set port to `5000`
- Click **▶ Start Server**

✅ **Expected outcome:**
- The Activity Log tab shows: `🟢 SERVER_START — Server started on 0.0.0.0:5000`
- The Network Topology tab shows a blue **SERVER** node at the center with `port: 5000` label
- The Statistics panel updates: `Connections: 0, Messages: 0`

**Step 3 — Connect a client from another terminal:**

```bash
python3 clients/client_cli.py --host 127.0.0.1 --port 5000
```

✅ **Expected outcome (GUI):**
- A green **client node** appears on the Network Topology canvas, connected to the server by a line
- Activity Log adds: `🟢 CONNECT — 127.0.0.1:XXXXX`
- Socket Table tab adds a new row with FD, IP, and `CONNECTED` status
- Event Timeline records the connection with a timestamp
- Statistics updates: `Connections: 1`

**Step 4 — Send a message from the client terminal:**

```
Hello from the tutorial!
```

✅ **Expected outcome (GUI):**
- An **animated packet** flows along the connection line on the Network Topology (smooth ease-in-out animation)
- Activity Log adds: `🔵 MESSAGE — 127.0.0.1:XXXXX: Hello from the tutorial!`
- Statistics updates: `Messages: 1`
- The Code Tracker tab highlights the active code path (`recv()` → `broadcast()`)

**Step 5 — Inspect a packet:**

- Click on the **Packet Inspector** tab (Tab 8)
- Click on any event in the packet list

✅ **Expected outcome:** The bottom pane shows:
- Event type and timestamp
- Raw **hex dump** (e.g., `48 65 6C 6C 6F ...`)
- **ASCII representation** (e.g., `Hello from the tutorial!`)
- Byte count and metadata

**Step 6 — View the traffic graph:**

- Click on the **Traffic Graph** tab (Tab 9)

✅ **Expected outcome:** A real-time canvas graph plotting:
- **Green line** — connections over time
- **Blue line** — messages over time

**Step 7 — Disconnect the client** (type `quit` in the client terminal):

✅ **Expected outcome (GUI):**
- The client node turns **red** briefly, then disappears from the topology
- Activity Log adds: `🔴 DISCONNECT — 127.0.0.1:XXXXX`
- Socket Table removes the row
- Statistics updates: `Connections: 0`

**Step 8 — Stop the server:**

- Click **■ Stop Server** in the GUI

✅ **Expected outcome:** The server shuts down gracefully, all panels reset, and the Activity Log shows: `🔴 SERVER_STOP`

### 🎬 Quick Demo (One-Click)

Don't want to set up clients manually? Use **Demo Mode**:

```bash
python3 main.py --demo
```

✅ **Expected outcome:** The GUI launches, automatically starts a poll() server, and spawns simulated virtual clients that connect, send messages, and disconnect — giving you a complete live demonstration without needing any extra terminal windows.

You can also click the **🎬 Demo** button inside the GUI to toggle demo mode on/off.

### 💾 Export Events

Click the **💾 Export** button at any time to save all captured events to a JSON file.

✅ **Expected outcome:** A file named `socket_events_YYYYMMDD_HHMMSS.json` is created in the project directory containing all recorded events with timestamps, types, and data.

### 🎛️ Dashboard Panels (9 Tabs)

```
┌───────────────────────────────────────────────────────────────┐
│  🌐 Network Topology     │   📜 Socket Activity Log           │
│  ┌───┐  ═══▶ ┌───┐       │   🟢 accept()  127.0.0.1:43210     │
│  │ C1├───────┤SRV├────┐   │   🔵 recv()    127.0.0.1:43210     │
│  └───┘  ◄═══ └─┬─┘ ┌─┴┐  │   🟠 send()    → broadcast         │
│     animated    │   │C3│  │   🔴 close()   127.0.0.1:43211     │
│     packets  ┌──┴─┐ └──┘  │   🟡 thread    Thread-2 started    │
│              │ C2 │       │   🩵 poll()    2 events ready      │
│              └────┘       │                                    │
├──────────────────────────┼────────────────────────────────────┤
│  📊 Active Socket Table  │   ⏱️ Event Timeline                │
│  FD │ IP          │ Stat │   t0.000  server started           │
│   3 │ 0.0.0.0     │ LIST │   t1.234  client connected         │
│   4 │ 192.168.1.10│ CONN │   t2.567  client connected         │
│   5 │ 192.168.1.11│ CONN │   t3.891  message sent             │
├──────────────────────────┼────────────────────────────────────┤
│  💻 Code Execution       │   📈 Statistics                    │
│  ► poller.poll()         │   Connections: 3                   │
│    for fd, mask in evts: │   Messages:    12                  │
│  ► if fd == server_fd:   │   Bytes:       1,024               │
│      accept()            │   Errors:      0                   │
│  ► elif mask & POLLIN:   │   Uptime:      00:05:32            │
│      recv(4096)          │                                    │
├──────────────────────────┼────────────────────────────────────┤
│  🔬 Packet Inspector     │   📉 Traffic Graph                 │
│  #1 │ CONNECT │ 64 B     │   ┌─────────────────────────┐      │
│  #2 │ MESSAGE │ 128 B    │   │  ▁▃▅▇█▇▅▃▁             │      │
│  Hex: 48 65 6C 6C 6F     │   │  Messages / Connections  │      │
│  ASCII: Hello             │   └─────────────────────────┘      │
│  Architecture Comparison  │                                    │
│  Test Runner              │                                    │
└──────────────────────────┴────────────────────────────────────┘
```

### 🎮 Controls

| Button | Action |
|--------|--------|
| ▶ **Start Server** | Launch your chosen server type (poll/select/thread) |
| ■ **Stop Server** | Gracefully stop the running server |
| ⏸ **Pause** | Freeze the visualization for inspection |
| ▶ **Resume** | Continue live updates |
| ⏭ **Step** | Advance one event at a time (when paused) |
| 🗑 **Clear** | Reset all panels |
| 🎬 **Demo** | Toggle demo mode — auto-starts server & simulated clients |
| 💾 **Export** | Export all captured events to a JSON file |

### ✨ New Features

| Feature | Description |
|---------|-------------|
| 🎬 **Demo Mode** | One-click demo that launches a server and spawns simulated clients that auto-send messages |
| 🎞️ **Animated Topology** | Smooth ease-in-out packet animations on the network topology canvas |
| 🔬 **Packet Inspector** | Select any event to see raw hex dump, ASCII representation, and metadata |
| 📉 **Traffic Graph** | Real-time graph plotting connections and messages over time |
| 💾 **Event Export** | Save all captured socket events to a timestamped JSON file |
| 🛑 **Graceful Shutdown** | Servers respond to stop signals cleanly, closing all client sockets |
| 🚀 **CLI Entry Point** | `main.py` with `--demo`, `--server`, `--host`, `--port` flags |

### 🎨 Color Legend

| Color | Meaning |
|-------|---------|
| 🟢 Green | Client connected / `accept()` |
| 🔵 Blue | Data received / `recv()` |
| 🟠 Orange | Data sent / `broadcast()` |
| 🔴 Red | Client disconnected / Error |
| 🟡 Yellow | Thread events |
| 🩵 Teal | `poll()` / `select()` system calls |

---

## 🖥️ Viewing Everything — All Methods

### 📺 1. Terminal Output (Simplest)

Just run any server + clients and watch the terminal output:

```bash
# See poll() in action:
python3 servers/poll_server.py --port 5000

# In another terminal:
python3 clients/client_cli.py --host 127.0.0.1 --port 5000
```

### 🖼️ 2. GUI Visualization Dashboard

The richest way to observe everything happening:

```bash
python3 main.py

# Or with demo mode (auto-spawns server + simulated clients):
python3 main.py --demo
```

- Select server type from dropdown
- Click "Start Server" or use **Demo** for one-click experience
- Connect clients from other terminals
- Watch real-time topology with animated packet flow
- Inspect packets with hex dump in the Packet Inspector tab
- Monitor traffic trends in the Traffic Graph tab
- Export events to JSON with the **Export** button

### 💬 3. GUI Chat Client

A windowed chat client with colored messages:

```bash
python3 clients/client_gui.py
```

- Enter host/port, click Connect
- Send messages, see broadcasts in color

### 🌐 4. View in Browser (if on remote server)

```bash
# Option 1: Python HTTP server
cd socket-visualizer
python3 -m http.server 8080
# Then open http://localhost:8080 in browser to browse files

# Option 2: Copy PDFs to local machine
scp user@server:~/socket-visualizer/report/report.pdf .
scp user@server:~/socket-visualizer/diagrams/*.pdf .
```

---

## 🌍 LAN Multi-PC Setup

> Run the server on one machine and connect clients from other PCs on the same network

### Step 1: Find Server IP

```bash
hostname -I                           # Linux
ifconfig | grep "inet "               # macOS
ipconfig | findstr "IPv4"             # Windows
```

Example result: `192.168.1.100`

### Step 2: Start Server (bind to all interfaces)

```bash
python3 servers/poll_server.py --host 0.0.0.0 --port 5000
```

### Step 3: Connect from Other PCs

```bash
python3 clients/client_cli.py --host 192.168.1.100 --port 5000
# Or:
python3 clients/client_gui.py   # Enter 192.168.1.100:5000
```

### Step 4: Firewall (if needed)

```bash
sudo ufw allow 5000/tcp                         # Ubuntu UFW
sudo iptables -A INPUT -p tcp --dport 5000 -j ACCEPT  # iptables
# Windows:
netsh advfirewall firewall add rule name="Chat" dir=in action=allow protocol=TCP localport=5000
```

---

## 💬 I/O Format & Examples

### Input
- Plain text messages, one per line (press Enter)
- Type `quit` (CLI) or click **Disconnect** (GUI) to exit

### Output Format
```
[CLIENT_IP:PORT] message_text
[SERVER] notification_text
```

### 💻 Example Session (3 Terminals)

<details>
<summary><b>🖥️ Server Terminal</b></summary>

```
[POLL SERVER] Listening on 0.0.0.0:5000
[POLL SERVER] Server socket fd=3 registered with poll()
[POLL SERVER] Waiting for connections...

[+] Client connected: 127.0.0.1:43210 (fd=4)
[+] Client connected: 127.0.0.1:43211 (fd=5)
[MSG] 127.0.0.1:43210: Hello everyone!
[MSG] 127.0.0.1:43211: Hi there!
[-] Client disconnected: 127.0.0.1:43211 (fd=5)
```

</details>

<details>
<summary><b>💻 Client 1 Terminal</b></summary>

```
[*] Connected to 127.0.0.1:5000
[SERVER] Welcome! You are 127.0.0.1:43210
[SERVER] 127.0.0.1:43211 joined the chat
You: Hello everyone!
[127.0.0.1:43211] Hi there!
[SERVER] 127.0.0.1:43211 left the chat
```

</details>

<details>
<summary><b>💻 Client 2 Terminal</b></summary>

```
[*] Connected to 127.0.0.1:5000
[SERVER] Welcome! You are 127.0.0.1:43211
[127.0.0.1:43210] Hello everyone!
You: Hi there!
You: quit
[*] Disconnected
```

</details>

---

## 📁 Project Structure

```
socket-visualizer/
│
├── � main.py                       ← CLI entry point (--demo, --server, --port)
│
├── 📂 servers/
│   ├── __init__.py
│   ├── 📘 poll_server.py          ← Q1: TCP server using poll()
│   ├── 📗 threaded_server.py      ← Q2: TCP server using threads
│   └── 📙 select_server.py        ← Q3: TCP server using select()
│
├── 📂 clients/
│   ├── __init__.py
│   ├── 💻 client_cli.py           ← Command-line chat client
│   └── 🖼️ client_gui.py           ← Tkinter GUI chat client
│
├── 📂 visualizer/
│   ├── __init__.py
│   ├── 📊 network_visualizer.py   ← Q4: Main GUI dashboard (9 tabs)
│   ├── 📜 event_logger.py         ← Event recording & replay
│   ├── 🔌 socket_monitor.py       ← Socket state tracker
│   ├── 🌐 topology_renderer.py    ← Network graph renderer + animations
│   └── 🎞️ animation_engine.py     ← Smooth packet animation engine
│
├── 📂 simulation/
│   ├── __init__.py
│   └── 🎬 client_simulator.py     ← Demo mode: automated virtual clients
│
├── 📂 report/
│   └── 📄 report.pdf              ← Compiled PDF report
│
├── 📂 diagrams/
│   ├── 📐 architecture.pdf   ← Network topology diagram
│   ├── 📐 poll_flow.pdf      ← poll() flowchart
│   ├── 📐 select_flow.pdf    ← select() flowchart
│   ├── 📐 thread_flow.pdf    ← Thread architecture
│   ├── 📐 broadcast_flow.pdf ← Broadcast flow
│   └── 📐 tcp_handshake.pdf  ← TCP 3-way handshake
│
├── 📋 README.md                   ← This file
└── 📋 requirements.txt            ← Python dependencies
```

---

## 📄 Report & Diagrams

### 📊 Available Diagrams

| Diagram | File | Description |
|---------|------|-------------|
| 🌐 Network Topology | `diagrams/architecture.pdf` | Server-client connection topology |
| 🔄 poll() Flow | `diagrams/poll_flow.pdf` | Complete poll() event loop flowchart |
| 🔄 select() Flow | `diagrams/select_flow.pdf` | Complete select() event loop with fd_set rebuilding |
| 🧵 Thread Architecture | `diagrams/thread_flow.pdf` | Main thread + worker threads + shared state |
| 📨 Broadcast Flow | `diagrams/broadcast_flow.pdf` | Message broadcast algorithm visualization |
| 🤝 TCP Handshake | `diagrams/tcp_handshake.pdf` | TCP 3-way handshake (SYN→SYN-ACK→ACK) |

### 📑 Report Contents

The LaTeX report (`report/report.pdf`) covers:

1. **Introduction** — TCP sockets, multi-client problem
2. **TCP Fundamentals** — System calls, 3-way handshake
3. **Server Architecture Comparison** — poll vs select vs threads
4. **Q1: poll() Implementation** — Flow diagram + code
5. **Q2: Threading Implementation** — Architecture + code
6. **Q3: select() Implementation** — Flow diagram + code
7. **Visualization System** — GUI architecture, 9-tab dashboard, animation engine, packet inspector, traffic graph, demo mode
8. **Network Diagrams** — Topology, broadcast flow
9. **Execution Flow** — Timeline, socket table examples
10. **Results & Conclusion** — Performance comparison

### 🔨 Recompile Everything

```bash
# Compile report (run twice for table of contents)
cd report && pdflatex report.tex && pdflatex report.tex && cd ..

# Compile all diagrams
cd diagrams && for f in *.tex; do pdflatex "$f"; done && cd ..
```

---

<p align="center">
  <b>Built for Computer Networks — Socket Programming Lab</b><br>
  <i>Educational Use</i>
</p>
