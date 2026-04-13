from __future__ import annotations
import socket
import logging
import threading
import time
from dataclasses import dataclass, field
import json
import os
from typing import List

from user_data_manager import UserDataManager

# logging.basicConfig(level=logging.INFO)
logging.basicConfig(level=logging.DEBUG)



@dataclass
class UserStatus:
    invitations: List[str] = field(default_factory=list)
    broadcasts: List[str] = field(default_factory=list)



@dataclass
class GameRoom:
  """All public game rooms (including the creator, game type, and room status)."""
  name: str
  status: str = 'waiting'
  game_type: str = 'default'
  visibility: str = 'public'
  creator: str = 'default'
  joined_player: str = 'default'
  player_to_invite: str = 'default'
  creator_handler: ClientHandler = None
  joined_player_handler: ClientHandler = None
  current_port: int = 'default'
  max_number_of_users: int = 2
  current_number_users: int = 0

  @staticmethod 
  def find_room_by_name(rooms: list[GameRoom], name: str) -> GameRoom:
    for room in rooms:
      if room.name == name:
        return room
    return None
  
  @staticmethod 
  def find_room_by_creator(rooms: list[GameRoom], creator: str) -> GameRoom:
    for room in rooms:
      if room.creator == creator:
        return room
    return None
  
  def to_string(self) -> str:
    """Gets a string representation of the room."""
    return f"Room name: {self.name}, Status: {self.status}, Game Type: {self.game_type}, Creator: {self.creator}"


class LobbyServer:
    
  def __init__(self, server: str = "localhost", port: int = 10001):
    self.user_manager = UserDataManager("user_accounts.csv")
    self._user_dict = self.user_manager.user_data
    #self._user_dict = {'a': 'b', 'c': 'd'}  # login/password
    self._online_users = {}  # {alex: idle}
    self._game_rooms: list[GameRoom] = []
    # self._game_rooms.append(GameRoom(name='myroom1'))
    self._client_handlers: list[ClientHandler] = []
    self._public_rooms = {}
    self._private_rooms = {}
    self._ip_address = None
    self._port = None
    self._conn = None
    self.local_folder = os.getcwd()
    self.room_current_port = 60001
    #self._USERS_BASE_FOLDER = 'users'
    self._dict_user_status: dict[str, UserStatus] = {}


    self._socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    try: 
      self._socket.bind((server,port))
    except socket.error as e:
      raise RuntimeError('Cannot bind socket.') from e

    self._socket.listen(5)
    logging.info("Server Started.")

  def show_public_rooms(self):
    public_rooms = [room for room in self._game_rooms if room.visibility == 'public']
    print(public_rooms)
    
  
  def accept_clients_loop(self):
    """Accepts client connections in a prallel thread."""
    client_id = 1
    while True:
      logging.info("Waiting for clients to connect ...")
      conn, addr = self._socket.accept()
      self._ip_address, self._port = addr
      self._conn = conn
  
      logging.info("Connected to: %s", addr)

      new_client = ClientHandler(conn=conn, server=self, id=client_id)
      try:
        t = threading.Thread(target=new_client.loop, daemon=True)
        t.start()
      except Exception:
        conn.close()
        print(f"Connection close {conn}")
      client_id +=1


  def loop(self):
    threading.Thread(target=self.accept_clients_loop, daemon=True).start()
    while True:
      time.sleep(10)
      logging.debug('sync')


class ClientHandler:
  
  def __init__(self, conn: socket.socket, server: LobbyServer, id: int = 0):
    self.logger = logging.getLogger(f'ClientHandler-{id}')
    self.logger.info('Created new client handler.')
    self._socket = conn
    self._server = server
    self._username = None
    self._games_new_versions: set[str] = set()
    self._is_client_waiting_for_game = False
    self._broadcast_messages: list[str] = []
    self._server._client_handlers.append(self)
    self._uploaded_games: dict[str, dict] = {} 
    self._my_invitations: list[str] = []

  def get_ip_of_my_client(self) -> str:
     """Find an ip address of the given client."""
     return self._socket.getpeername()[0]

  def close(self):
    self.logger.warning("Lost connection")
    online_users = self._server._online_users
    username = self._username
    #self._server.user_manager.save_user_data()

    if username in online_users:
      # removes the user from online status
      logout_message = f"Player {username} leaves the lobby." 
      self.broadcast(logout_message)
      del online_users[username]  

    # for room in self._server._game_rooms:
    #   if room.creator == username and room.joined_player in online_users:
    #       online_users[room.joined_player] = 'idle'
    #       self._server._game_rooms.remove(room)
    #   elif room.creator == username and room.player_to_invite in online_users:
    #       online_users[room.player_to_invite] = 'idle'
    #       self._server._game_rooms.remove(room)

    #   if room.joined_player == username and room.creator in online_users:
    #       online_users[room.creator] = 'idle'
    #       self._server._game_rooms.remove(room)
    # Remove any rooms created by or joined by the user 



    # rooms_to_remove = [room for room in self._server._game_rooms 
    #                    if room.creator == username or room.joined_player == username] 
    # for room in rooms_to_remove: 
    #   self._server._game_rooms.remove(room) 
    #   if room.joined_player in online_users: 
    #     online_users[room.joined_player] = 'idle' 
    #   if room.creator in online_users: 
    #       online_users[room.creator] = 'idle'



    for room in self._server._game_rooms:
        if room.creator == username:
            if room.joined_player:
               # online_users[room.joined_player] = 'idle'
                room.status = 'waiting'
            else:
                self._server._game_rooms.remove(room)
        elif room.joined_player == username:
            if room.creator:
                #online_users[room.creator] = 'idle'
                room.status = 'waiting'

     
    self.leave_room()

    # Remove this handler from the server's list of client handlers 
    if self in self._server._client_handlers: 
      self._server._client_handlers.remove(self)
    #self._server.user_manager.save_user_data()
    self._socket.close()

  def _send(self, message: str):
    data = message.encode()
    self.logger.debug('Sending: %s', data)
    self._socket.sendall(data)

  def _recieve(self) -> str:
    data = self._socket.recv(2048).decode("utf-8")
    self.logger.debug('Recieved: %s', data )
    # self._send('ok')
    return data
  
  def loop(self):
    # self._send("Register or Login")  # client doesn;t read this
    try:
      while True: 
        if self._is_client_waiting_for_game == True:
          continue
        # gets registeration or loop should be performed 
        action = self._recieve()
        if not action: 
          self.logger.warning("no action recieved.")
          
          return
        
        # Choose action
        if action == "register":
          self._send('ok')
          self.register()
        elif action == "login": 
          self._send('ok')
          self.login() 
        elif action == "view_status":
          self.view_status()
        elif action == "check_invitations":
          self.check_invitations()
        elif action == "check_broadcasts":
           self.check_broadcasts()
        elif action == "view_invitations":
           self.view_invitations()
        elif action == "get_feature":
          self.get_feature()
        elif action == "create game room":
          self._send('ok')
          self.create_game_room()
        elif action == "join public room":
          self.join_public_room()
        elif action == "join private room":
          self._send('ok')
          self.join_private_room()
        elif action == "publish game":
          self._send('ok')
          self.publish_game()
        elif action == "logout":
          self.logout()
        elif action == "end game":
          self._send('ok')
          self.end_game()
        elif action == "list all games":
          self.list_all_games()
        elif action == "request game file":
          self._send('ok')
          self.request_game_file()
        elif action == "decline_invitation":
          # for all rooms
          # if im invited
          # creator -> decline
          # delete room
          self.decline_invitation()
          self._send('ok')
        elif action == "invite_player":
          self._send('ok')
          self.invite_player()
        elif action == "leave room":
          self.leave_room()
        elif action == "room status":
          self.get_room_status()
        elif action =="check room status":
          self.check_room_status()
        elif action =="start game":
          self.start_game()
        elif action == "get games new version":
          self.send_games_new_version()
        elif action == "list uploaded games":
          self.list_uploaded_games()
        else:
           self.logger.warning('Unknown action.')
    except ConnectionError as ce:
        self.logger.error(f"Connection error occurred: {ce}")
        self.close()
        raise ce
    except ValueError as ve:
        self.logger.error(f"Value error occurred: {ve}")
        self.close()
        raise ve
    except BaseException as e:
        self.logger.error(f"An unexpected error occurred: {e}")
        self.close()
        raise

  def broadcast(self, message: str): 
    """Broadcast a message to all connected clients.""" 
    for handler in self._server._client_handlers: 
      handler._broadcast_messages.append(message)


  def add_new_game_to_set(self, game:str):
    for handler in self._server._client_handlers: 
      if handler != self:
        handler._games_new_versions.add(game)


  def remove_game_from_set(self, game: str): 
    if game in self._games_new_versions: 
      self._games_new_versions.remove(game)

  
  def register(self):
    # self._send(" ")
    data = self._recieve()  # gets username and password 
    
    args = data.split()
    if len(args) != 2:
      self._send('Bad username password format ')
      return

    username, password = args
    self.logger.info(f"Receive username `{username}` and password `{password}`")

    # check if username already exists 
    if username in self._server._user_dict:
      reply = "Username already exists"
    else: 
      self._server._user_dict[username] = password
      reply = "Info stored"
      self._server.user_manager.save_user_data()


    # check if username already exists 
    # if not self._server.user_account_manager.register_user(username, password):
    #   reply = "Username already exists" 
    # else: 
    #   self._server._user_dict[username] = password 
    #   self._server.user_account_manager.save_users()
    #   reply = "Info stored"

    # Use the account manager to register
    # if self._server._account_manager.register_user(username, password):
    #     reply = "Info stored"
    # else:
    #     reply = "Username already exists"

    self._send(reply)

     
  def login(self):
    user_dict = self._server._user_dict
    # self._send('Enter user: ')  # no
    username = self._recieve()

    if username not in user_dict:
      self._send(f"User does not exist.")
      return

    # if not self._server._account_manager.user_exists(username):
    #   self._send(f"User does not exist.")
    #   return

    self._send("Enter password: ")
    
    # Recieve - send
    password = self._recieve()
    if user_dict[username] != password:
      self._send("Incorrect password")
      return

    # if not self._account_manager.authenticate_user(username, password):
    #   self._send("Incorrect password")
    #   return
    
    self._username = username
    self._server._online_users[username] = "idle"

    login_message = f"Player {self._username} joins the lobby server." 
    self.broadcast(login_message)

    self._server._dict_user_status[self._username] = UserStatus()
    self._send("Login successful")


  def send_games_new_version(self):
      games_new_version_list = list(self._games_new_versions)  # Convert set to list for serialization
      json_data = json.dumps(games_new_version_list) # Serialize data to JSON self._network.send(json_data)
      self._send(json_data)


  def view_status(self):
    reply = ''

    # Show users
    online_users = self._server._online_users
    if online_users:
      reply += str(online_users)
    else:
      reply += "Currently, no players are online."
    
    # Show rooms
    reply += "\nPublic Game Rooms:\n"
    public_rooms = [room for room in self._server._game_rooms if room.visibility == 'public']
    if not public_rooms:
      reply += 'No public rooms waiting for players.\n'
    else:
      for room in public_rooms:
        reply += f"Room ID: {room.name} , Status: {room.status}, Game Type: {room.game_type}, Creator: {room.creator}\n"
        
    self._send(reply)


  # def check_invitations(self):
  #   # reply = ''
  #   # private_rooms = [
  #   #   room for room in self._server._game_rooms
  #   #   if room.visibility == 'private' and room.player_to_invite == self._username
  #   #   #if room.player_to_invite == self._username
  #   # ]
    
  #   # if not private_rooms:
  #   #   reply = 'No invitations.'
  #   # else:
  #   #   last_invitation = private_rooms[-1]
  #   #   #reply = f"Room ID: {last_invitation.name + 1}, Game Type: {last_invitation.game_type}, Creator: {last_invitation.creator}\n"
  #   #   reply = f"You got a new invitation from {last_invitation.creator}, please go to the invitation management room to reply\n"

  #   if self._server._dict_user_status[self._username]:
  #     user_status = self._server._dict_user_status[self._username]
      
  #     invitations_only = user_status.invitations
  #     last_invitation = invitations_only[-1]

  #     reply = f"You got a new invitation from {last_invitation}, please go to the invitation management room to reply\n"
        
  #     self._send(reply)
  def check_invitations(self):
    user_status = self._server._dict_user_status.get(self._username)
    
    if not user_status or not user_status.invitations:
        reply = "No invitations."
    else:
        last_invitation = user_status.invitations[-1]
        reply = f"You got a new invitation from {last_invitation}, please go to the invitation management room to reply."
        
    self._send(reply)



  #def view_invitations(self):
    # reply = ''
    # private_rooms = [
    #   room for room in self._server._game_rooms
    #   if room.visibility == 'private' and room.player_to_invite == self._username
    # ]

    # if not private_rooms:
    #   reply = 'No invitations.'
    # else: 
    #   # Create a formatted list of invitations
    #   for room in private_rooms:
    #     reply += f"Game Type: {room.game_type}, Creator: {room.creator}\n"    
    
  def view_invitations(self):
      # Get the UserStatus object for the current user
      user_status = self._server._dict_user_status[self._username]
      
      # Extract only the invitations
      invitations_only = user_status.invitations
      
      # Convert invitations to JSON and send
      json_data = json.dumps(invitations_only)
      self._send(json_data)
      

  def check_broadcasts(self):
    if not self._broadcast_messages:
      reply = 'No new broadcast messages.'
    else:
      reply = ''
      for message in self._broadcast_messages:
        reply += f"Lobby broadcasting: {message}\n"
      self._broadcast_messages.clear()
    self._send(reply)

  
  def get_room_status(self):
    room = None
    for game_room in self._server._game_rooms:
      if game_room.creator == self._username or game_room.joined_player == self._username:
        room = game_room
        break
  
    if not room:
      self._send(json.dumps({
        "status": "error",
        "message": "No active room found"
      }))
      return
    
    if room.creator == self._username: 
      my_status = 'host'
    
    if room.joined_player == self._username:
      my_status = 'player'
    
    room_fullness = 'full' if (room.creator != 'default' and room.joined_player != 'default') else 'not full'
    suggested_port = room.current_port
    
    status_response = {
      "my_status": my_status,
      "room_fullness": room_fullness,
      "port": suggested_port,
      "room_name": room.name,
      "game_type": room.game_type,
      "room_status": room.status, 
      # 420 add host ip
      "creator_ip": room.creator_handler.get_ip_of_my_client()
      ##"games_new_version": list(self._games_new_versions)
    }
    
    self._send(json.dumps(status_response))

  def publish_game(self):
    self.receive_file()
    self._send("File Published")    


  # def list_of_idle_players(self) -> bool:
  #   online_users = self._server._online_users
  #   idle_players = [username for username, status in online_users.items() 
  #                   if status == 'idle' and username != self._username]
    
  #   # Prepare the list of idle players
  #   idle_players_list = "\n".join(idle_players) if idle_players else "No idle players available."
    
  #   # Send the list of idle players
  #   self._send(idle_players_list)
  #   if idle_players_list == "No idle players available.":
  #     return False
  #   return True

  def list_of_idle_players(self) -> bool:
    online_users = self._server._online_users
    idle_players = [username for username, status in online_users.items() 
                    if status == 'idle' and username != self._username]
    
    # Prepare the list of idle players
    idle_players_list = idle_players if idle_players else "No idle players available."
    
    # Send the list of idle players
    self._send(json.dumps(idle_players_list))
    if idle_players_list == "No idle players available.":
        self.logger.info("No idle players available.")
        return False
    self.logger.info(f"Idle players list sent: {idle_players_list}")
    return True

    

  def invite_player(self):
    # show list of idle player
    request = self._recieve()
    if request == "List of idle players":
      if not self.list_of_idle_players():
        return 

    player_name = self._recieve()
    if player_name not in self._server._online_users or self._server._online_users[player_name] != 'idle':
      self._send("Such player doesn't exist or is not available.")
      return
    
    room = GameRoom.find_room_by_creator(self._server._game_rooms, self._username)
    #print(room)
    self.logger.info(self._server._dict_user_status)
    self._server._dict_user_status[player_name].invitations.append(self._username)
    
    room.player_to_invite = player_name

  
  def leave_room(self):
      room = None

      # Find the room the user belongs to
      for game_room in self._server._game_rooms:
          if game_room.creator == self._username or game_room.joined_player == self._username:
              room = game_room
              break

      # If no room found, notify and return
      if not room:
          self._send("no_room_found")
          return

      self.handle_leave_room(room)  # Handle leaving the room
      room.current_number_users -=1
      self._send("left_room")       # Notify the client about successful leave

  
  def handle_leave_room(self, room: GameRoom):
      if self._username == room.creator:
          # Check for available players to transfer host role
          available_players = [p for p in [room.joined_player] if p and p != 'default']
          
          if available_players:
              # Transfer host role
              new_host = available_players[0]
              room.creator = new_host
              room.creator_handler = self  # Update the creator handler (ensure correctness)
              room.joined_player = 'default'  # Adjust for two-player rooms
              #self._send("Host left. You've become a host. Press Enter to continue")
          else:
              # Remove the room if no players are left
              self._server._game_rooms.remove(room)
      
      # Update the user's status to idle
      self._server._online_users[self._username] = "idle"

      # Clear room references for the leaving player
      if self._username == room.creator:
          room.creator = 'default'
          room.creator_handler = None
      elif self._username == room.joined_player:
          #self._send("The other player left")
          room.joined_player = 'default'



  def create_game_room(self):

  #   # maybe no need to send it on server side 
  #   data_to_choice = {
  #     "game_type_prompt": "\nSelect a game type:\n1.Rock Paper Scissors.\n2.Ping-pong. \n3.Game to practice your typing speed. ",
  #     "room_type_prompt": "\nSelect a room type:\n -public room.\n -private room"
  #   }

  #   self._send(json.dumps(data_to_choice))

    data = self._recieve()
    game_room_data = json.loads(data)
    
  #   if game_room_data["room_type"] == "private" and game_room_data["player_to_invite"] not in self._server._online_users:
  #       self._send("Such player doesn't exist")
  #       return
   
    self.get_new_room_port()
    my_new_room = GameRoom(
        name = game_room_data["room_name"],
        game_type=game_room_data['game_name'],
        status='waiting',
        visibility = game_room_data["visibility"],
        player_to_invite = "",
        creator= self._username,
        creator_handler=self,
        current_port = self._server.room_current_port,
        current_number_users=+1
        )
    self._server._game_rooms.append(my_new_room)

    self._server._online_users[self._username] = "In Room"
    #self._is_client_waiting_for_game = True

    if game_room_data["visibility"] == "public": 
      room_creation_message = f"User {self._username} has created a public room: {my_new_room.name}" 
      self.broadcast(room_creation_message)

    self._send("ok")


  def join_public_room(self):
    """Joins room"""

    while True:
      available_rooms = [room for room in self._server._game_rooms 
                   if room.status != "In Game" 
                   and room.visibility == 'public' 
                   and room.current_number_users < room.max_number_of_users]
      
      if not available_rooms:
        self._send("No available game rooms. Please try again later.")
        return
      
      # Send room list to client
      room_list = self._create_room_list(available_rooms)
      self._send(f"Available game rooms:\n{room_list}\n\nWhich game room do you want to join? (Enter name or 'cancel' to exit)")

      room_name = self._recieve()

      # Handle cancellation
      if room_name == 'cancel':
        self._send("Room joining cancelled.")
        return
      
      # Validate room choice
      room = GameRoom.find_room_by_name(self._server._game_rooms, room_name)

      if not room:
        self._send("Invalid room name. Please try again.")

      if self.try_join_room(room):
        room.joined_player = self._username
        self._server._online_users[self._username] = "In Room"
        
        break

      #self.try_join_room(room)

  # def join_private_room(self):
  #   private_rooms = [
  #     room for room in self._server._game_rooms
  #     if room.visibility == 'private' and room.player_to_invite == self._username
  #   ]
  #   self.try_join_room(private_rooms[-1])
  # def join_private_room(self) ->bool:

  #   creator_name= self._recieve().strip()

  #   # private_rooms = [
  #   #   room for room in self._server._game_rooms
  #   #   if room.visibility == 'private' and room.player_to_invite == self._username and room.creator == creator_name
  #   # ]

  #   # self.try_join_room(private_rooms[0])

  #   if not self._server._dict_user_status[self._username].invitations[creator_name]:
  #     self._send("No such invitor")
  #     return
  #   self._send("ok")

  def join_private_room(self) -> bool:
    creator_name = self._recieve().strip()

    # Check if the invitation exists
    user_status = self._server._dict_user_status[self._username]
    flag = True
    if creator_name not in user_status.invitations:
        self._send("No such invitor")
        flag = False
        return 

    # Indicate successful join request
    #self._send("ok")
    room = GameRoom.find_room_by_creator(self._server._game_rooms, creator_name)
    if not flag:
       return
    user_status.invitations.remove(creator_name)
    self.try_join_room(room)

  def check_room_availability(self, room):
    if room not in self._server._game_rooms or room.status == "playing" or room.current_number_users == room.max_number_of_users:
        self._send("This room is no longer available. Please try again.")
        return False
    return True


  def try_join_room(self, room: GameRoom):
    # try:
    
      if not self.check_room_availability(room):
         return False
      
      self._send("ok")

      # if room.creator_handler:
      #   room.creator_handler._send("Send IP address and port of the game server")
      # else:
      #   self._send("Room creator is no longer available. Please try again.")
      #   return False

      #check if the player has the game 

      request = self._recieve()

      if request != "Ask game type":
        return False
      
      self._send(room.game_type)

      request = self._recieve()
      self._send("ok")
      if request == "request game file":
         self.request_game_file()

      room.joined_player = self._username
      room.joined_player_handler = self
      room.current_number_users +=1
      return True


    #   try:
    #     data = room.creator_handler._recieve()
    #     json_data = json.loads(data)
    #     json_data['game_type'] = room.game_type
    #     self._send(json.dumps(json_data))
    #   except json.JSONDecodeError:
    #     self._send("Error receiving game server details. Please try again.")
    #     return False

    #   room.joined_player = self._username
    #   room.status = "In Game"
    #   self._server._online_users[room.creator] = "In Game"
    #   self._server._online_users[self._username] = "In Game"
    #   room.creator_handler._is_client_waiting_for_game = False

    #   return True

    # except Exception as e:
    #   self._send(f"An error occurred while joining the room. Please try again.")
    #   self.logger.error(f"Error joining room: {e}")
    #   return False


  def _create_room_list(self, rooms: list[GameRoom]):
    """Creates a formatted list of available rooms."""
    room_list = [room.to_string() for room in rooms]
    return "\n".join(room_list)
  

  def check_room_status(self):
    room = GameRoom.find_room_by_creator(self._server._game_rooms, self._username)
    
    if room and room.joined_player != 'default':
      self._send("room full")
    else:
      self._send("room not full")

  def get_new_room_port(self):
    self._server.room_current_port += 1 


  def start_game(self):
    room = GameRoom.find_room_by_creator(self._server._game_rooms, self._username)
    room.status = "playing"
    self._send("ok")

    # if room and room.joined_player != 'default':
    #   room.status = "In Game"
    #   self._server._online_users[room.creator] = "In Game"
    #   self._server._online_users[room.joined_player] = "In Game"


  def logout(self): 
    online_users = self._server._online_users
    username = self._username
    if username is None:
        reply = 'Cannot find username'
    if username in online_users:
        # removes the user from online status
        del online_users[username]  
        reply = "Logout successful"
    else:
        reply = "User not found in online list"
    self._send(reply)
  
  def end_game(self):
    room = GameRoom.find_room_by_creator(self._server._game_rooms, self._username) 
    if room: 
      room.status = "waiting"

  # def game_cleanup(self):
  #   for room in self._server._game_rooms: 
  #     if room.creator_handler == self:
  #       self._server._online_users[room.creator] = 'idle'
  #       self._server._online_users[room.joined_player] = 'idle'
  #       room.status = 'waiting'

  # def delete_room_by_handler(self, handler): 
  #   for room in self._server._game_rooms:
  #       if room.creator_handler == handler or room.joined_player_handler == handler:
  #           if room.creator_handler == handler:
  #               self._server._online_users[room.creator] = 'idle'
  #           if room.joined_player_handler == handler:
  #               self._server._online_users[room.joined_player] = 'idle'

  #           if room.creator_handler == handler and room.joined_player_handler == handler:
  #               # Both clients left, delete the room
  #               self._server._game_rooms.remove(room)
  #               logging.info(f"Room {room.name} deleted as both handlers disconnected.")
  #           else:
  #               # Only one client left, update the room status
  #               room.status = 'waiting'
  #               logging.info(f"Room {room.name} status set to 'waiting' as one handler disconnected.")

    
    #self._server._game_rooms.remove(room)


  def decline_invitation(self):
    """Declines invitation for another client thru foreign handler."""
    for room in self._server._game_rooms: 
      if room.player_to_invite == self._username:

        room.creator_handler._send("declined invitation.")
        room.creator_handler._is_client_waiting_for_game = False
        self._server._online_users[room.creator] = 'idle'
    
    self._server._game_rooms.remove(room)


  def list_all_games(self):
      user_folder = os.path.join(self._server.local_folder, "my_games")
      if not os.path.exists(user_folder):
          self._send("No games folder found")
          return
      
      games = os.listdir(user_folder)
      if not games:
          self._send("No games found")
      else:
          game_details = []
          for game in games:
              game_path = os.path.join(user_folder, game)
              if os.path.isfile(game_path) and game.endswith('.py'):
                  try:
                      with open(game_path, 'r') as file:
                          developer = file.readline().strip().replace("# Developer: ", "")
                          description = file.readline().strip().replace("# Description: ", "")
                          game_details.append(f"Game: {game}\nDeveloper: {developer}\nDescription: {description}\n{'-'*40}")
                  except Exception as e:
                      game_details.append(f"Game: {game}\nError reading file: {e}\n{'-'*40}")
          
          games_list = "\n\n".join(game_details)
          self._send(games_list)

  
  def list_uploaded_games(self):
      self.logger.info("Listing all games uploaded by the user")
      
      # Prepare the games list
      if not self._uploaded_games:
          games_list = []  # Send an empty JSON array
      else:
          games_list = [
              {"name": name, "details": details}
              for name, details in self._uploaded_games.items()
          ]
      # Convert to JSON and send
      json_data = json.dumps(games_list)
      self._send(json_data)
      
      # Log the result
      self.logger.info(f"Uploaded games sent: {games_list}")



  def request_game_file(self):
    game_name = self._recieve()
    self.send_file(game_name)


  # def receive_file(self):
  #   file_name = self._recieve()
  #   self._send("ok")
  #   file_size = self._recieve()

  #   file_path = os.path.join(self._server.local_folder, "my_games", file_name)

  #   file = open(file_path, "wb")

  #   file_bytes = b""
  #   total_received = 0

  #   while True:
  #     if total_received >= int(file_size):
  #       break
  #     else: 
  #       data = self._socket.recv(1024)
  #       file_bytes += data
  #       total_received += len(data)
        
  #   file.write(file_bytes)

  #   file.close()

  def receive_file(self):
      # Receive developer name
      developer = self._recieve()
      self._send("ok")
      
      # Receive file description
      description = self._recieve()
      self._send("ok")
      
      # Receive file name
      file_name = self._recieve()
      self._send("ok")

      #add game to our set
      self.add_new_game_to_set(file_name)
      
      # Add the uploaded game with details self.save_file(game_name, file_content)
      self._uploaded_games[file_name] = {"publisher": self._username, 
                                         "description": description} 
      
      # Receive file size
      file_size = self._recieve()

      # Prepare file path
      file_path = os.path.join(self._server.local_folder, "my_games", file_name)

      # Open file for writing
      with open(file_path, "wb") as file:
          # Write metadata as first two lines of the file
          metadata_header = f"# Developer: {developer}\n# Description: {description}\n"
          file.write(metadata_header.encode())

          file_bytes = b""
          total_received = 0

          # Receive file data
          while total_received < int(file_size):
              data = self._socket.recv(1024)
              file_bytes += data
              total_received += len(data)
          
          # Write file bytes
          file.write(file_bytes)

      return file_path


  def send_file(self, file_name: str):
    if not file_name.endswith('.py'):
      file_name += '.py' 
    file_path = os.path.join(self._server.local_folder, "my_games", file_name)
    file = open(file_path, "rb")
    file_size = os.path.getsize(file_path) 

    self.remove_game_from_set(file_name)

    self._send(file_name)
    time.sleep(1)
    self._recieve()
    self._send(str(file_size))

    data = file.read()
    self._socket.sendall(data)

    file.close()

  # def send_file(self, file_name: str):
  #   if not file_name.endswith('.py'):
  #       file_name += '.py'
        
  #   file_path = os.path.join(self._server.local_folder, "my_games", file_name)
    
  #   try:
  #       with open(file_path, "rb") as file:
  #           file_size = os.path.getsize(file_path)
            
  #           self._send(file_name)  # Send the file name
  #           self._send(str(file_size))  # Send file size as a string
            
  #           while True:
  #               data = file.read(1024)
  #               if not data:
  #                   break
  #               self._socket.sendall(data)
                
  #   except FileNotFoundError:
  #       self.logger.error(f"File {file_path} not found.")
  #   except Exception as e:
  #       self.logger.error(f"An error occurred while sending the file: {e}")



def main():
  server = LobbyServer(server="0.0.0.0", port=63333)
  server.loop()
   

if __name__ == '__main__':
  main()