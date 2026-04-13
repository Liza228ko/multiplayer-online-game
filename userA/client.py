import socket
import network
import time
import logging
import enum
import threading
import json
# import game1
import os
import game_run 


@enum.unique
class ClientState(enum.IntEnum):
  LOGIN = enum.auto()
  LOBBY = enum.auto()
  ROOM_HOST = enum.auto()
  ROOM_PLAYER = enum.auto()
  GAME = enum.auto()
  INVITATION_ROOM = enum.auto()
  GAME_MANAGEMENT_ROOM = enum.auto()


logging.basicConfig(level=logging.INFO)
# logging.basicConfig(level=logging.DEBUG)

server_logger = logging.getLogger('LobbyServer')
client_logger = logging.getLogger('GameClient')
game_server_logger = logging.getLogger('GameServer')


class GameClient:

  def __init__(self, server_ip = "localhost"):
    self._network = network.Network(ip_address = server_ip )
    self._network.connect()
    self._state = ClientState.LOGIN
    self._waiting_for_input = False
    self._prev_invitation = ''
    self._username = ''
    
    self.game_folder = ''
    self.my_room_status = {
      "my_status": None,
      "room_fullness": None,
      "port": None,
      "room_name": None,
      "game_type": None,
      "room_status": None
      # "games_new_version": []
    }
    self._my_games: set[str] = set()
    self._my_download_games: set[str] = set()
    self._games_new_version: set[str] = set()


  def send_action(self, action: str) -> str:
    """Sends an action."""
    client_logger.debug('Sending: %s', action)
    self._network.send(action)
    data = self._network.recieve()
    client_logger.debug('Received: %s', data)
    return data


  def register(self):
    client_logger.info("REGISTRATION")
    user_name_and_password = input(
      "Enter username and password (with space delimiter): ")
    ok = self.send_action("register")
    response = self.send_action(user_name_and_password)

    if response == "Username already exists":
      client_logger.error("This username already exists. Please try another.")
    elif response == 'Info stored':
      client_logger.info("Registration successful!")
    else:
      client_logger.error("Register error.")


  def login(self):
    client_logger.info("LOGIN")
    ok = self.send_action('login')

    user_name = input("Enter username: ").strip()
    response = self.send_action(user_name)

    if response == "User does not exist.":
      client_logger.error("User does not exist.")
      return

    if response == "Enter password: ":
      password = input("Enter password: ").strip()
      response = self.send_action(password)
      if response == "Login successful":
        client_logger.info(response)
        self.view_status()
        self._state = ClientState.LOBBY
        # self.local_folder = f"users/{user_name}/"
        # os.makedirs(self.local_folder, exist_ok=True)
        self._username = user_name
        return
      if response == "Incorrect password":
        client_logger.error("Incorrect password. Try to log in again")
    



  def status_monitoring(self):
    """Checks if there are invitations for the player"""
    while True:
      if self._waiting_for_input:
        self.check_invitations()
        self.check_broadcasts()
        self.get_room_status()
        time.sleep(1)


  def loop(self):
    threading.Thread(target=self.status_monitoring, daemon=True).start()
    while True:
      if self._state == ClientState.LOGIN:
        self.login_input()
      elif self._state == ClientState.LOBBY:
        self.lobby_input()
      elif self._state == ClientState.ROOM_HOST:
        self.room_host_input()
      elif self._state == ClientState.ROOM_PLAYER:
        self.room_player_input()
      elif self._state == ClientState.INVITATION_ROOM:
        self.invitation_room()
      elif self._state == ClientState.GAME_MANAGEMENT_ROOM:
        self.game_management_room()
      elif self._state == ClientState.GAME:
        pass


  def login_input(self):
    client_logger.info('------- LOGIN Select action: \n-register \n-login')
    action = input().lower()
    if action == 'register':
      self.register()
    elif action == 'login':
      self.login()
    else:
      client_logger.warning('Unknown action :(')


  def lobby_input(self):
    # Display lobby menu options to the user
    client_logger.info(
      '------- LOBBY Select action:\n'
      '1. View Status\n'
      '2. Create Game\n'
      '3. Join Public Game\n'
      '4. View Invitations\n'
      '5. Game Management\n'
      '6. Logout'
    )

    self._waiting_for_input = True
    action = input().strip()
    self._waiting_for_input = False

    try:
      # Handle logout action
      if action == '6':
        while True:
          try:
            response = self.send_action('logout')
            
            if response != "Logout successful":
              raise RuntimeError("Logout failed. Server returned an error.")
            
            client_logger.info("Logout successful.")
            
            self._state = ClientState.LOGIN   
            break  
          
          except (RuntimeError, ConnectionError) as e:
            client_logger.error("Error during logout: %s", e)
            print("An error occurred while logging out. Would you like to retry? (yes/no)")
            
            retry = input().strip().lower()
            if retry == 'no':
              break

      elif action == '1':      # View current game/user status
        self.view_status()

      elif action == '2':    # Create a new game
        #self.create_and_play()
        self.create_game_room()

      elif action == '3':   # Join a public game
        self.join_and_play('public')

      elif action == '4':   # View game invitations
        self._state = ClientState.INVITATION_ROOM
        self.view_invitations()

      elif action == '5':
        self._state = ClientState.GAME_MANAGEMENT_ROOM

        # TODO: Implement game management functionality

      # Handle invitation responses
      elif action == 'yes':
        self.join_and_play('private')
      elif action == 'no':
        self.send_action("decline_invitation")

      # Handle invalid input
      else:
        client_logger.warning('Unknown action :(')

    except BaseException as e:
      # Catch any unexpected errors
      # should we close the socket here?
      client_logger.error(f"An unexpected error occurred: {e}")
      
      


  def room_host_input(self):
    client_logger.info(
      '------- In the room... (Role: Host) \n-invite \n-start \n-leave ')
    self._waiting_for_input = True
    action = input().strip()
    self._waiting_for_input = False

    if action == 'invite':
      self.invite_player()
      
    
    elif action == "start":
      self.start_game()
    elif action == 'leave':
      self.leave_room()
    else:
      client_logger.warning('Unknown action :(')


  def room_player_input(self):
    client_logger.info(
      '------- In the room... (Role: Player) \n-leave ')
    self._waiting_for_input = True
    action = input().strip()
    self._waiting_for_input = False

    if action == 'leave':
      self.leave_room()

    elif self.my_room_status["room_status"] == "playing":
      game_name = self.my_room_status['game_type'] + '.py'

      # Run the game
      try:
        # 420 need also give a server_ip of the game host
        creator_ip = self.my_room_status['creator_ip']
        game_run.run_game(
          game_name=game_name,
          args=game_run.GameArgs(
            client_or_server='client',
            port=self.my_room_status['port'],
            creator_ip=creator_ip),  # 420 give gameclient a creator ip too
          game_folder=self.game_folder
        )
      except FileNotFoundError:
        client_logger.error(f"Game script {game_name} not found in {self.game_folder}.")
      except Exception as e:
        client_logger.error(f"An unexpected error occurred while starting the game: {e}")

    else:
      client_logger.warning('Unknown action :(')  


  def invitation_room(self):
    client_logger.info('------- INVITATION MANAGEMENT ROOM Select action: \n-list \n-accept \n-back')
    action = input().lower()

    if action == 'list':
      self.view_invitations()
    
    elif action == "accept":
      self.join_and_play('private')

    elif action == 'back':
      self._state = ClientState.LOBBY
    
    else:
      client_logger.warning('Unknown action :(')


  def game_management_room(self):
    client_logger.info('------- GAME MANAGEMENT ROOM Select action: \n-list \n-publish \n-back')
    action = input().lower()

    if action == 'list':
      self.list_uploaded_games()
    
    elif action == "publish":
      self.publish_game()

    elif action == 'back':
      self._state = ClientState.LOBBY
    
    else:
      client_logger.warning('Unknown action :(')


  def list_uploaded_games(self):
      data = self.send_action("list uploaded games")
      list_games = json.loads(data)  # Parse JSON response

      if not list_games:  # Check if the list is empty
          client_logger.info("No uploaded games available")
          return

      output = "Uploaded Games:\n"
      output += "-" * 50 + "\n"

      for game in list_games:  # Iterate over the list directly
          output += f"Game Name     : {game['name']}\n"
          output += f"Publisher     : {game['details']['publisher']}\n"
          output += f"Description   : {game['details']['description']}\n"
          output += "-" * 50 + "\n"

      # Log the formatted output
      client_logger.info(output)


  def publish_game(self):

    action = "publish game"
    response = self.send_action(action)

    my_name = self._username
    self._network.send(my_name)
    client_logger.info(f"Sending my {my_name}")
    self._network.recieve()

    client_logger.info("Some message")
    client_logger.info("Enter your file name: ")
    file_name = input()

    client_logger.info("Introduction of your game:")
    game_intro = input()

    self._network.send(game_intro)
    self._network.recieve()

    self.send_file(file_name)
    self._network.recieve()
    #self.send(game_intro)



  def view_status(self):
    status = self.send_action("view_status")
    client_logger.info('Lobby Server status: \n%s', status)


  def check_invitations(self):
    status = self.send_action("check_invitations")
    if status == 'No invitations.' or self._prev_invitation == status:
      return
    client_logger.info(status)
    self._prev_invitation = status


  def check_broadcasts(self):
    status = self.send_action("check_broadcasts")
    if status == 'No new broadcast messages.': 
      return
    client_logger.info(status)

    
  def get_room_status(self):
    data = self.send_action("room status")

    # Parse the JSON response safely
    try:
      status_json = json.loads(data)
    except json.JSONDecodeError:
      # Handle case where JSON is invalid
      self.my_room_status = {
        "my_status": None,
        "room_fullness": None,
        "port": None,
        "room_name": None,
        "game_type": None,
        "room_status": None
       # "games_new_version": []  
      }
      return

    # Check for an error in the response
    if "status" in status_json and status_json["status"] == "error":
      self.my_room_status = {
        "my_status": None,
        "room_fullness": None,
        "port": None,
        "room_name": None,
        "game_type": None,
        "room_status": None
        #"games_new_version": []
      }
      return

    # Update the room status
    self.my_room_status = {
      "my_status": status_json.get("my_status"), 
      "room_fullness": status_json.get("room_fullness"),  
      "port": status_json.get("port"),
      "room_name": status_json.get("room_name"),
      "game_type": status_json.get("game_type"),
      "room_status": status_json.get("room_status"),
      # 420 add get creator host ip from server
      "creator_ip": status_json.get("creator_ip")
      #"games_new_version": status_json['games_new_version']
    }

    # Access the games_new_version data
    #print(set(status_json['games_new_version']))
    #client_logger.info(""status_json['games_new_version'])
    #print(self.my_room_status["games_new_version"])
    # Update the client's state

    if self.my_room_status["my_status"] == "host":
      self._state = ClientState.ROOM_HOST
    elif self.my_room_status["my_status"] == "player":
      self._state = ClientState.ROOM_PLAYER


  def view_invitations(self):
    data = self.send_action("view_invitations")
    # client_logger.info(status)
    my_invitations = json.loads(data)
    if my_invitations == []: 
      client_logger.info("No Invitations")
    else:
      client_logger.info(my_invitations)


  def leave_room(self):
    response = self.send_action('leave room')
    if response == 'left_room':
        self._state = ClientState.LOBBY
    else:
        client_logger.error("Failed to leave room")    


  def create_game_room(self):
    client_logger.info("Room name: ")
    room_name = input()

    client_logger.info(f"Is {room_name} public/private?: ")
    visibility = input()

    list_all_games = self.send_action("list all games")
    if list_all_games == "No games folder found" or list_all_games == "No games found":
      print(list_all_games)
      return
    print(list_all_games)

    client_logger.info(f"Which game you'd like to play? (enter game name): ")
    game_name = input()

    self.request_game_file(game_name, "create")

    response = self.send_action("create game room")

    game_room_data = {
      "room_name": room_name,
      "game_name": game_name,
      "visibility": visibility
    }
    
    json_data = json.dumps(game_room_data)
    
    self._network.send(json_data)

    reply = self._network.recieve()

    if reply != "ok":
      client_logger.error("Error with game room creation")
      self._state = ClientState.LOBBY
      return
    
    self._state = ClientState.ROOM_HOST
    

  def is_file_in_folder(self, file_name: str) -> bool:
    #game_folder_path = os.path.join("game", file_name)
    download_folder_path = os.path.join("download", file_name)

    # if os.path.exists(game_folder_path):
    #   self.game_folder = os.path.join("game")
    #   return True

    if os.path.exists(download_folder_path):
      self.game_folder = os.path.join( "download")
      return True

    return False
  
  def check_game_new_version(self, game_name: str) -> bool:
    if game_name in self._my_games:
      client_logger.info(self.my_room_status)
      client_logger.info(f"{game_name} found in games_new_version")
      return True
    
    client_logger.info(f"{game_name} not found in games_new_version")
    return False


  def request_game_file(self, game_name: str, caller: str):
    client_logger.info(f"Requesting game file {game_name} with caller {caller}")
    
    # Firstly check if there is this file in my folder
    if not game_name.endswith('.py'):
      game_name += '.py'
    
    flag = self.is_file_in_folder(game_name)
    client_logger.info(f"File {game_name} in folder: {flag}")
    
    if flag and caller == "join":
      #client_logger.info("Caller is 'join' and file is in folder")
      self._network.send("file is in folder")
      self._network.recieve()
      #print(self.my_room_status["games_new_version"])
      data = self.send_action("get games new version")
      response = json.loads(data)
      client_logger.info(f"Games new version: {response}")
      if not response:
        return
      print(response)
      self._my_games = set(response)

      if not self.check_game_new_version(game_name):
        return
    
    if flag and caller == "create":
      #client_logger.info("Caller is 'create' and file is in folder")
      #print(self.my_room_status["games_new_version"])
      data = self.send_action("get games new version")
      response = json.loads(data)
      client_logger.info(f"Games new version: {response}")
      if not response:
        return
      self._my_games = set(response)

      if not self.check_game_new_version(game_name):
        return
      
      # Check if the file is in games_new_version
      # if game_name in self.my_room_status.get("games_new_version", []):
      #   self.logger.info(f"{game_name} is in games_new_version")
      #   self.request_and_save_game_file(game_name)
      #   return
    
    client_logger.info("Sending action 'request game file'")
    self.send_action("request game file")
    self._network.send(game_name)
    
    client_logger.info("Receiving file")
    self.receive_file()
    
    self.game_folder = os.path.join("download")


  # def invite_player(self):
  #   # Send invite player action
  #   action = self.send_action("invite_player")
  #   # Receive the list of idle players
  #   self._network.send("List of idle players")
  #   idle_players_list = self._network.recieve()
    
  #   client_logger.info(idle_players_list)
  #   if idle_players_list == "No idle players available.":
  #     return
    
  #   # Prompt user to choose a player to invite
  #   client_logger.info("Player name to invite: ")
  #   player_name = input()
    
  #   # Send the chosen player name
  #   self._network.send(player_name)
  

  def invite_player(self):
    # Send invite player action
    self.send_action("invite_player")
    
    # Receive the list of idle players
    self._network.send("List of idle players")
    idle_players_list = json.loads(self._network.recieve())  # Assuming the list is received as JSON
    
    client_logger.info(f"Idle players: {idle_players_list}")
    
    if not idle_players_list:
        client_logger.info("No idle players available.")
        return

    # Prompt user to choose a player to invite
    client_logger.info("Please enter the name of the player you want to invite:")
    player_name = input().strip()
    
    # Check if the chosen player name is in the list of idle players
    if player_name not in idle_players_list:
        client_logger.info(f"Player {player_name} not found in idle players list.")
        return
    
    # Send the chosen player name
    self._network.send(player_name)


  # def create_and_play(self):
  #   game_room_data = self.create_game_room()
  #   reply = self._network.recieve()
  #   client_logger.info(reply)
  #   if reply == 'declined invitation.':
  #     self._state = ClientState.LOBBY
  #     return

  #   game_choice = game_room_data["game_type"]
  #   if game_choice == "1":
  #     game_server = game1.Server()
  #   elif game_choice == "2":
  #     game_server = game2.Server()
  #   elif game_choice == "3":
  #     game_server = game3.Server()

  #   data = {
  #     "ip_address": game_server.host,
  #     "port": str(game_server.port)
  #   }

  #   self._network.send(json.dumps(data))
  #   game_server.play()
  #   client_logger.info("Game Ended")
  #   response = self.send_action("game_ended")
  #   self._state = ClientState.LOBBY


  def try_join_public_room(self) -> bool:
    action = "join public room"
    self._network.send(action)
    response = self._network.recieve()
    client_logger.info(response)

    if response == "No available game rooms. Please try again later.": 
      return False

    room_name = input()
    self._network.send(room_name)
    if room_name.lower() == 'cancel':
      client_logger.info("Room joining cancelled by user")
      self._network.recieve()
      return False
    
    return True


  def join_and_play(self, room_type: str):
    if room_type == 'public':
      if not self.try_join_public_room():
        return

    else: 
      action = "join private room"
      response = self.send_action(action)
      client_logger.info("Accept invitation (enter invitor name):")
      invitor_name = input()
      self._network.send(invitor_name)
      # response = self._network.recieve()
      # if response != "ok":
      #   client_logger.warning(response)
      #   return

    reply = self._network.recieve()
    if reply != "ok":
      client_logger.error("Cannot join this room")
      return
    
    self._network.send("Ask game type")
    game_type = self._network.recieve()
    
    self._state = ClientState.ROOM_PLAYER
    self.request_game_file(game_type, "join")


  def start_game(self):
      """
      Starts the game as the host if the room is full.
      """
      # Check if the room is full
      if self.my_room_status['room_fullness'] == "not full":
        client_logger.error("Cannot start game. Room is not full.")
        self._state = ClientState.ROOM_HOST
        return

      # Attempt to start the game
      response = self.send_action("start game")
      # if response.get("my_status") == "error":
      #   client_logger.error("Failed to start the game: %s", response.get("error_message", "Unknown error"))
      #   return

      # Resolve the game path
      game_name = self.my_room_status['game_type'] + '.py'
      # game_file_path = os.path.join(self.game_folder, game_name)
      print(self.game_folder)

      # Run the game
      try:
        game_run.run_game(
          game_name=game_name,
          args=game_run.GameArgs(client_or_server='server', port=self.my_room_status['port']),
          game_folder=self.game_folder
        )

        game_end_response = self.send_action("end game")

      except FileNotFoundError:
        client_logger.error(f"Game script {game_name} not found in {self.game_folder}.")
      except Exception as e:
        client_logger.error(f"An unexpected error occurred while starting the game: {e}")
      


    # if response == "game_started":
    #   # Transition to game state or prepare for game initialization
    #   self._state = ClientState.GAME
    # else:
    #   client_logger.error("Failed to start the game.")




    
    # data = self._network.recieve()
    # json_data = json.loads(data)
    # data = self._network.recieve()
    # json_data = json.loads(data)

    # if json_data["game_type"] == "1":
    #   client = game1.Client(json_data["ip_address"], json_data["port"])
    # elif json_data["game_type"] == "2":
    #   client = game2.Client(json_data["ip_address"], json_data["port"])
    # elif json_data["game_type"] == "3":
    #   client = game3.Client(json_data["ip_address"], json_data["port"])

    # client.play()
    # client_logger.info("Game Ended")


  def send_file(self, file_name: str) -> bool:
    if not file_name.endswith('.py'):
      file_name += '.py' 

    file_path = os.path.join('game', file_name)
    # Check if the file exists

    print(file_path)    
    #action = "publish game"
    #response = self.send_action(action)
    file = open(file_path, "rb")
    file_size = os.path.getsize(file_path) 

    self._network.send(file_name)
    self._network.recieve()
    self._network.send(str(file_size))

    data = file.read()
    self._network.client.sendall(data)

    file.close()
    return 


  def receive_file(self):
    file_name = self._network.recieve()
    self._network.send("ok")
    file_size = self._network.recieve()
    print(file_name)
    print(file_size)

    file_path = os.path.join("download", file_name)

    file = open(file_path, "wb")

    file_bytes = b""
    total_received = 0

    while True:
      if total_received >= int(file_size):
        break
      else: 
        data = self._network.client.recv(1024)
        file_bytes += data
        total_received += len(data)
        
    file.write(file_bytes)

    file.close()



  # def receive_file(self):
  #     try:
  #         file_name = self._network.recieve().strip()  # Make sure to strip any unwanted whitespace or newlines
  #         file_size = self._network.recieve().strip()  # Make sure to strip any unwanted whitespace or newlines

  #         file_path = os.path.join(self.local_folder, "download", file_name)
  #         os.makedirs(os.path.dirname(file_path), exist_ok=True)  # Ensure the directory exists

  #         with open(file_path, "wb") as file:
  #             total_received = 0
  #             file_size = int(file_size)

  #             while total_received < file_size:
  #                 data = self._network.client.recv(1024)
  #                 if not data:
  #                     break
  #                 file.write(data)
  #                 total_received += len(data)

  #         client_logger.info(f"File {file_name} received successfully.")
          
  #     except Exception as e:
  #       client_logger.error(f"An error occurred while receiving the file: {e}")




# python3 client.py --server_ip=140.113.235.151
def main():
  # DEMO server is on linux1 140.113.235.151
  # server_ip = "140.113.235.151"  # Get a new server_ip from args
  server_ip = "localhost"
  client = GameClient(server_ip=server_ip)
  try:
    client.loop()
  except:
    # closes the socket of smth goes wrong.
    client._network.client.close()

if __name__ == "__main__":
  main()
