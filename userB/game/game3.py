import sys
import socket
import logging
import time
import random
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

# Sample library of different texts
text_library = [
  "The quick brown fox jumps over the lazy dog.",
  "A journey of a thousand miles begins with a single step.",
  "To be or not to be, that is the question.",
  "All that glitters is not gold.",
  "The pen is mightier than the sword.",
  "When in Rome, do as the Romans do.",
  "Knowledge is power.",
  "Time and tide wait for no man.",
  "Actions speak louder than words.",
  "Better late than never."
]

class Server:
  def __init__(self, host="localhost", port=0):
    self._server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    self._server_socket.bind((host, port))
    self.host = self._server_socket.getsockname()[0]
    self.port = self._server_socket.getsockname()[1]
    self._server_socket.listen(1)
    server_logger.info("Server started. Waiting for connections")
    self.points = 0
    self.client_socket = None
  
  def cleanup(self):
    try:
      if self.client_socket:
        self.client_socket.close()
      self._server_socket.close()
      server_logger.info("Server connection closed")
    except Exception as e:
      server_logger.error(f"Error during cleanup: {e}")
  
  def play(self):
    
    try:
      conn, addr = self._server_socket.accept()
      self.client_socket = conn
      server_logger.info(f"Connected to {addr}")

      print("\nGame Rules:")
      print("1. Players take turns typing randomly selected texts from a library of quotes")
      print("2. Each round, both players type the same text")
      print("3. Players can type 'exit' at any time to end the game")
      print("4. The player with the fastest response time wins!\n")

      client_points = 0

      while True:
        text_to_type = random.choice(text_library)
        self.client_socket.send(text_to_type.encode("utf-8"))

        print(f"Type the following text as fast as you can:\n{text_to_type}")
        
        start_time = time.time()
        typed_text = input("Your input: ")
        time_taken = time.time() - start_time

        if typed_text.lower() == "exit":
          server_logger.info("Server initiated exit.")
          self.client_socket.send("exit".encode("utf-8"))
          break

        self.client_socket.send(typed_text.encode("utf-8"))
        
        try:
          client_response = self.client_socket.recv(2048).decode('utf-8')
          if client_response.lower() == "exit":
            server_logger.info("Client initiated exit.")
            break
        except socket.error:
          server_logger.info("Client disconnected")
          break

        self.client_socket.send(str(time_taken).encode("utf-8"))
        
        try:
          client_time_taken = float(self.client_socket.recv(2048).decode('utf-8'))
        except socket.error:
          server_logger.info("Client disconnected")
          break

        client_logger.info(f"Client's time taken: {client_time_taken:.5f} seconds.")
        client_logger.info(f"Server's time taken: {time_taken:.5f} seconds.")

        if client_response != text_to_type:
          winner = "Client typed incorrectly. Server wins!"
          self.points += 1
        elif typed_text != text_to_type:
          winner = "Server typed incorrectly. Client wins!"
          client_points += 1
        elif time_taken > client_time_taken:
          winner = "Client wins"
          client_points += 1
        elif time_taken < client_time_taken:
          winner = "Server wins"
          self.points += 1
        else:
          winner = "It's a tie"

        self.client_socket.send(str(winner).encode("utf-8"))
        print(winner)
        print(f"Score - Server: {self.points}, Client: {client_points}")

    except Exception as e:
      server_logger.error(f"Error during game: {e}")
    finally:
      self.cleanup()

class Client:
  def __init__(self, server_host, server_port):
    self._client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    self._client_socket.connect((server_host, int(server_port)))
    self.points = 0
  
  def cleanup(self):
    try:
      self._client_socket.close()
      client_logger.info("Client connection closed")
    except Exception as e:
      client_logger.error(f"Error during cleanup: {e}")
  
  def play(self):
    print("\nGame Rules:")
    print("1. Players take turns typing randomly selected texts from a library of quotes")
    print("2. Each round, both players type the same text")
    print("3. Players can type 'exit' at any time to end the game")
    print("4. The player with the fastest response time wins!\n")

    try:
      server_points = 0

      while True:
        try:
          text_to_type = self._client_socket.recv(2048).decode("utf-8")
          if text_to_type.lower() == "exit":
            client_logger.info("Server initiated exit.")
            break
        except socket.error:
          client_logger.info("Server disconnected")
          break

        print(f"Type the following text as fast as you can:\n{text_to_type}")

        start_time = time.time()
        typed_text = input("Your input: ")
        time_taken = time.time() - start_time

        if typed_text.lower() == "exit":
          client_logger.info("Client initiated exit.")
          self._client_socket.send("exit".encode("utf-8"))
          break

        try:
          self._client_socket.send(typed_text.encode("utf-8"))
          server_response = self._client_socket.recv(2048).decode('utf-8')

          if server_response.lower() == "exit":
            client_logger.info("Server initiated exit.")
            break

          server_time_taken = float(self._client_socket.recv(2048).decode("utf-8"))
          self._client_socket.send(str(time_taken).encode("utf-8"))
          result = self._client_socket.recv(2048).decode("utf-8")
        except socket.error:
          client_logger.info("Server disconnected")
          break

        client_logger.info(f"Client's time taken: {time_taken:.5f} seconds.")
        client_logger.info(f"Server's time taken: {server_time_taken:.5f} seconds.")

        if "Server wins" in result:
          server_points += 1
        elif "Client wins" in result:
          self.points += 1

        print(result)
        print(f"Score - Server: {server_points}, Client: {self.points}")

    except Exception as e:
      client_logger.error(f"Error during game: {e}")
    finally:
      self.cleanup()
if __name__ == '__main__':
  game_run.start_game(ServerClass=Server, ClientClass=Client)