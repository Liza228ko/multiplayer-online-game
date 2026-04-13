# Multi-Threaded P2P Game Lobby System

This project implements a centralized lobby server that manages user state, file distribution, and direct peer-to-peer (P2P) game handshaking. It is built using Python's `socket` API and `threading` library, designed to handle multiple concurrent clients across a network.

## System Architecture

The system is built on a hybrid **Client-Server / Peer-to-Peer (P2P)** topology, divided into three distinct operational phases:

### 1. The Centralized Lobby (State & Matchmaking)
*   **Protocol:** TCP (Port 63333).
*   **Concurrency:** The Lobby Server implements a thread-per-client model. A main loop (`accept_clients_loop`) continuously listens for incoming TCP connections, immediately offloading each new socket to a dedicated `ClientHandler` thread.
*   **State Management:** The server maintains a global, memory-resident state of all authenticated users (`_online_users`), active game rooms (`_game_rooms`), and pending invitations. User credentials are persisted to disk via a CSV database (`user_accounts.csv`).

### 2. The File Distribution Pipeline (Sync)
*   **Mechanism:** Custom byte-stream protocol over the existing TCP lobby connection.
*   **Validation:** When a client creates or joins a room, the system verifies their local game library. If the required game script (e.g., `game1.py`) is missing or outdated, the server pushes the authoritative version from its master `my_games/` directory to the client's isolated `download/` folder.
*   **Metadata Tracking:** Uploaded games are parsed for custom header tags (`# Developer`, `# Description`) which are broadcasted to users querying the global game list.

### 3. Peer-to-Peer Game Execution (Decentralized)
*   **Handshake:** Upon the host issuing the "start" command, the Lobby Server transmits the Host's IP address and a dynamically assigned port to the Guest client.
*   **Subprocess Isolation:** Both clients utilize the `game_run.py` orchestrator to spawn the game script as an independent Python subprocess. This ensures that an error or crash within the game logic does not terminate the primary lobby client.
*   **Direct Connection:** The game subprocesses establish a direct, low-latency TCP connection between the Host (acting as a temporary Game Server) and the Guest, completely bypassing the Lobby Server for all subsequent game traffic.

![Sequence Diagram](docs/sequence_diagram.svg)

## Technical Features

### Continuous Connection Monitoring
The server maintains a dedicated `accept_clients_loop` that runs indefinitely. Using a blocking `self._socket.accept()` call within a `while True` loop, the server remains in a "listening" state, ready to intercept new client handshake requests.

### Role & Host Transfer Logic
The system maintains room integrity through an automated promotion system. If a Host disconnects abruptly, the `handle_leave_room` logic identifies the next available player and transfers administrative privileges (Start/Invite).

```python
# lobby_server.py
def handle_leave_room(self, room: GameRoom):
    if self._username == room.creator:
        available_players = [p for p in [room.joined_player] if p and p != 'default']
        if available_players:
            # Automatic promotion of the next player to Host
            new_host = available_players[0]
            room.creator = new_host
            room.joined_player = 'default'
        else:
            self._server._game_rooms.remove(room)
```

## Internal Communication Protocol

The lobby uses a string-based action protocol for simple commands and JSON for complex data exchange.

| Action | Payload Type | Direction | Description |
| :--- | :--- | :--- | :--- |
| `login` | String | Client -> Server | Initiates authentication handshake. |
| `room status` | JSON | Server -> Client | Returns room fullness, Host IP, and session port. |
| `publish game` | Byte-stream | Client -> Server | Uploads game script with metadata headers. |
| `start game` | String | Client -> Server | Triggers the P2P handshake for all room members. |

## Detailed Game Logic

### 1. Rock Paper Scissors (`game1.py`)
*   **Engine:** Synchronous TCP state machine.
*   **Logic:** Both clients send their choice (`rock`, `paper`, `scissors`) to the Host's game server. The Host calculates the winner based on a standard win-matrix and broadcasts the updated score.

### 2. Ping-Pong (`game2.py`)
*   **Engine:** Latency-sensitive timing loop.
*   **Logic:** The Host sends a "ping" packet. The Guest must respond with "pong" immediately. The system uses `time.time()` to measure the exact delta between packet arrival and user input, rewarding the player with the lowest average response time over 10 rounds.

### 3. Typing Speed (`game3.py`)
*   **Engine:** Content validation engine.
*   **Logic:** Pulls random strings from a library. Scored by comparing user input strings against the master string using basic equality checks and measuring the `total_time` taken to complete the paragraph.

## Directory Map and Component Roles

```text
lab3_demo_linux/
├── lobby/
│   ├── lobby_server.py      # Multi-threaded hub; manages the global registry.
│   ├── user_accounts.csv    # Persistent storage for credentials.
│   └── my_games/            # Master repository for distributed game scripts.
├── userA/, userB/, userC/   # Independent client environments.
│   ├── client.py            # Main UI loop and state manager (LOGIN -> LOBBY -> ROOM).
│   ├── network.py           # TCP socket wrapper with connection error handling.
│   ├── game_run.py          # Subprocess orchestrator; passes IP/Port as CLI args.
│   ├── game/                # Source folder for games authored by this user.
│   └── download/            # Target folder for games synced from the lobby.
└── docs/                    # Visual architecture and sequence diagrams.
```

## How to Use

1.  **Start Lobby:** Run `python3 lobby_server.py` in the `lobby/` folder.
2.  **Start Clients:** Run `python3 client.py` from `userA/` and `userB/` in separate terminals.
3.  **Authentication:** Register or log in.
4.  **Matchmaking:** Host creates a room; Guest joins via the public room list.
5.  **Execution:** Host types `start`. The system automatically syncs missing files and launches the P2P game session.
