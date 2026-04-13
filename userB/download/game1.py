# Developer: a
# Description: eferfer
import socket
import logging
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
    self.client_conn = None
    server_logger.info("Server started on port %s", self.port)
    self.server_points = 0
    self.client_points = 0
    self.rounds_played = 0
    self.total_rounds = 10

  def safe_send(self, message):
    """Safely send a message with error handling"""
    try:
      self.client_conn.send(message.encode("utf-8"))
      return True
    except (socket.error, AttributeError):
      server_logger.error("Connection error while sending message")
      return False

  def safe_receive(self):
    """Safely receive a message with error handling"""
    try:
      message = self.client_conn.recv(1024).decode("utf-8")
      if not message:
        raise socket.error("Connection closed by client")
      return message
    except (socket.error, AttributeError) as e:
      server_logger.error(f"Connection error while receiving message: {e}")
      return None

  def cleanup(self):
    """Clean up socket connections"""
    try:
      if self.client_conn:
        self.client_conn.close()
      if self._server_socket:
        self._server_socket.close()
    except socket.error as e:
      server_logger.error(f"Error during cleanup: {e}")

  def play(self):
    try:
      server_logger.info("Waiting for connections")
      self.client_conn, addr = self._server_socket.accept()
      server_logger.info(f"Connected to {addr}")

      while self.rounds_played < self.total_rounds:
        # Input validation loop for the server
        while True:
          server_choice = input("Enter your choice (rock/paper/scissors or 'exit' to quit): ").strip().lower()
          if server_choice in ["rock", "paper", "scissors", "exit"]:
            break
          print("Invalid choice. Please enter 'rock', 'paper', 'scissors', or 'exit'.")

        if server_choice == "exit":
          server_logger.info("Exiting the game...")
          self.safe_send("exit")
          break

        if not self.safe_send(server_choice):
          break

        server_logger.info("Choice sent")
        client_choice = self.safe_receive()

        if not client_choice or client_choice == "exit":
          server_logger.info("Client has left the game.")
          break

        server_logger.info(f"Client choice: {client_choice}")
        self.determine_winner(server_choice, client_choice)

        self.rounds_played += 1
        current_results = f"Current scores: Server: {self.server_points}, Client: {self.client_points}"
        if not self.safe_send(current_results):
          break
        server_logger.info(current_results)

    except Exception as e:
      server_logger.error(f"Error in game: {e}")
    finally:
      final_results = f"Game over! Final scores: Server: {self.server_points}, Client: {self.client_points}"
      server_logger.info(final_results)
      self.safe_send(final_results)
      self.cleanup()

  def determine_winner(self, server_choice, client_choice):
    if server_choice == client_choice:
      server_winner = "It's a tie!"
      client_winner = "It's a tie!"
    elif (server_choice == 'rock' and client_choice == 'scissors') or \
         (server_choice == 'scissors' and client_choice == 'paper') or \
         (server_choice == 'paper' and client_choice == 'rock'):
      server_winner = "You win!"
      client_winner = "You lose"
    else:
      server_winner = "You lose!"
      client_winner = "You win!"

    server_logger.info(server_winner)
    self.server_points += (server_winner == "You win!")
    self.client_points += (client_winner == "You win!")
    self.safe_send(client_winner)
    return server_winner

class Client:
  def __init__(self, server_host, server_port):
    self._client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
      self._client_socket.connect((server_host, int(server_port)))
      client_logger.info(f"Connected to server at {server_host}:{server_port}")
    except socket.error as e:
      client_logger.error(f"Failed to connect to server: {e}")
      raise

    self.rounds_played = 0
    self.total_rounds = 10

  def safe_send(self, message):
    """Safely send a message with error handling"""
    try:
      self._client_socket.send(message.encode("utf-8"))
      return True
    except socket.error:
      client_logger.error("Connection error while sending message")
      return False

  def safe_receive(self):
    """Safely receive a message with error handling"""
    try:
      message = self._client_socket.recv(1024).decode("utf-8")
      if not message:
        raise socket.error("Connection closed by server")
      return message
    except socket.error as e:
      client_logger.error(f"Connection error while receiving message: {e}")
      return None

  def cleanup(self):
    """Clean up socket connection"""
    try:
      if self._client_socket:
        self._client_socket.close()
    except socket.error as e:
      client_logger.error(f"Error during cleanup: {e}")

  def play(self):
    try:
      while self.rounds_played < self.total_rounds:
        # Input validation loop for the client
        while True:
          client_choice = input("Enter your choice (rock/paper/scissors or 'exit' to quit): ").strip().lower()
          if client_choice in ["rock", "paper", "scissors", "exit"]:
            break
          print("Invalid choice. Please enter 'rock', 'paper', 'scissors', or 'exit'.")

        if client_choice == "exit":
          client_logger.info("Exiting the game...")
          self.safe_send("exit")
          break

        if not self.safe_send(client_choice):
          break
        client_logger.info("Choice sent")

        server_choice = self.safe_receive()
        if not server_choice or server_choice == "exit":
          client_logger.info("Server has left the game.")
          break

        client_logger.info(f"Server choice: {server_choice}")
        
        winner = self.safe_receive()
        if not winner:
          break
        client_logger.info(f"Round result: {winner}")

        self.rounds_played += 1

        current_results = self.safe_receive()
        if not current_results:
          break
        client_logger.info(current_results)

      final_results = self.safe_receive()
      if final_results:
        client_logger.info("Game over!")
        client_logger.info(final_results)

    except Exception as e:
      client_logger.error(f"Error in game: {e}")
    finally:
      self.cleanup()


if __name__ == '__main__':
  game_run.start_game(ServerClass=Server, ClientClass=Client)
