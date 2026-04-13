import socket
import logging
import time
import sys
import os

# Get the path of the current script
current_folder = os.path.dirname(os.path.abspath(__file__))

# Move one folder back
parent_folder = os.path.dirname(current_folder)
sys.path.append(parent_folder)
import game_run

# Configure logging
logging.basicConfig(level=logging.INFO)
server_logger = logging.getLogger("Server")
client_logger = logging.getLogger("Client")

class Server:
  def __init__(self, host="localhost", port=0):
    self._server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    self._server_socket.bind((host, port))
    self.host = self._server_socket.getsockname()[0]
    self.port = self._server_socket.getsockname()[1]
    self._server_socket.listen(1)
    server_logger.info("Server started. Waiting for connections")

  def play(self):
    total_time = 0
    rounds = 10  # Total number of rounds
    conn, addr = self._server_socket.accept()
    self._server_socket = conn
    server_logger.info(f"Connected to {addr}")
    
    print("\nGame Rules:")
    print("1. Wait for the client to send 'ping'")
    print("2. When you see 'ping', type 'pong' as quickly as possible")
    print("3. The game consists of 10 rounds")
    print("4. The player with the lowest average response time wins!\n")
    
    for i in range(rounds):
      ping = self._server_socket.recv(1024).decode("utf-8")
      server_logger.info(f"Round {i + 1}: Received '{ping}'")
      print(f"\nRound {i + 1}: Your turn! Type 'pong'!")
      
      start_time = time.time()
      while True:
        pong = input("Enter 'pong': ").strip().lower()
        if pong == "pong":
          break
        print("Invalid input! Please type 'pong'")
        
      end_time = time.time()
      round_time = end_time - start_time
      total_time += round_time
      server_logger.info(f"Round {i + 1} response time: {round_time:.5f} seconds")
      self._server_socket.send(pong.encode("utf-8"))

    average_time = total_time / rounds
    server_logger.info(f"Server's average time: {average_time:.5f} seconds")
    self._server_socket.send(str(average_time).encode("utf-8"))

    self.winner(average_time)
    self._server_socket.close()

  def winner(self, average_time):
    client_avg_time = float(self._server_socket.recv(1024).decode("utf-8"))
    server_logger.info(f"Client's average time: {client_avg_time:.5f} seconds")

    if average_time < client_avg_time:
      self._server_socket.send("Server wins!".encode("utf-8"))
      server_logger.info("Server wins!")
    elif average_time > client_avg_time:
      self._server_socket.send("Client wins!".encode("utf-8"))
      server_logger.info("Client wins!")
    else:
      self._server_socket.send("It's a tie!".encode("utf-8"))
      server_logger.info("It's a tie!")

class Client:
  def __init__(self, server_host, server_port):
    self._client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    self._client_socket.connect((server_host, int(server_port)))

  def play(self):
    total_time = 0
    rounds = 10  # Total number of rounds

    print("\nGame Rules:")
    print("1. Type 'ping' to start each round")
    print("2. Wait for the server to respond with 'pong'")
    print("3. The game consists of 10 rounds")
    print("4. The player with the lowest average response time wins!\n")

    for i in range(rounds):
      print(f"\nRound {i + 1}: Your turn! Type 'ping'!")
      
      start_time = time.time()
      while True:
        ping = input("Enter 'ping': ").strip().lower()
        if ping == "ping":
          break
        print("Invalid input! Please type 'ping'")

      end_time = time.time()
      round_time = end_time - start_time
      total_time += round_time
      client_logger.info(f"Round {i + 1} response time: {round_time:.5f} seconds")
      
      self._client_socket.send(ping.encode("utf-8"))
      pong = self._client_socket.recv(1024).decode("utf-8")
      client_logger.info(f"Round {i + 1}: Received '{pong}'")

    average_time = total_time / rounds
    client_logger.info(f"Client's average time: {average_time:.5f} seconds")
    
    server_avg_time = float(self._client_socket.recv(1024).decode("utf-8"))
    client_logger.info(f"Server's average time: {server_avg_time:.5f} seconds")
    
    self._client_socket.send(str(average_time).encode("utf-8"))
    result = self._client_socket.recv(1024).decode("utf-8")
    client_logger.info(result)

    self._client_socket.close()
    
if __name__ == '__main__':
  game_run.start_game(ServerClass=Server, ClientClass=Client)