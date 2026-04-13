"""Run game and parse args

1. GameArgs - dataclass
2. subprocess.run with encode(GameArgs)
3. use sys.args to game_args: GameArgs = decode(args)

"""

import argparse
import subprocess
import dataclasses
import logging
import os

# logging.basicConfig(level=logging.INFO)
#logging.basicConfig(level=logging.DEBUG)


@dataclasses.dataclass
class GameArgs:
  """Typed game args."""
  client_or_server: str  # --client_or_server=server
  port: int
  creator_ip: str = ""  # --creator_ip=1.2.3.4


def get_args() -> GameArgs:
  """Parses / Decodes sys args."""
  # Create an argument parser
  parser = argparse.ArgumentParser(description="Process game args.")
  
  # Define arguments
  parser.add_argument("--client_or_server", type=str, help="select client or server.")
  parser.add_argument("--port", type=int, help="socket port.")
  parser.add_argument('--creator_ip', type=str, default="")  # 420
  # parser.add_argument("--greet", action="store_true", help="Include a greeting message")
  
  # Parse the arguments
  args = parser.parse_args()
  logging.debug('Game args: %s', args)
  
  # Retunrs the arguments dataclass.
  return GameArgs(client_or_server=args.client_or_server, port=args.port, creator_ip=args.creator_ip)


def start_game(ServerClass, ClientClass):
  """Starts a game as a server or a client from args."""
  args = get_args()
  logging.warning('Game args: %s', args)
  if args.client_or_server == 'server':
    server = ServerClass(host="0.0.0.0", port=args.port)
    server.play()
  elif args.client_or_server == 'client':
    # 420 add creator ip as server host when starting game
    client = ClientClass(server_host=args.creator_ip, server_port=args.port)
    client.play()
  else:
    raise ValueError(f'Unknown client server args {args}')


def run_game(game_name: str, args: GameArgs, game_folder: str):
  """Runs some game as a subprocess and Encodes the args."""
  # Change directory to the game path 
  #full_game_path = os.path.join(game_folder, game_name)
  # full_game_path = os.path.join(os.getcwd(), game_folder)
  full_game_path = os.path.join(game_folder, game_name)
  logging.info('Current working directory: %s', os.getcwd()) 
  logging.info('Changing to game folder: %s', full_game_path) 
  # Change directory to the game path 
  #os.chdir(full_game_path)
  logging.info('New working directory: %s', os.getcwd())  
  logging.info('Starting game %s as a subprocess.', game_name)
  command = ['python3']
  command.append(full_game_path)
  #command.append(game_name)
  # Encode the args.
  command.append(f'--client_or_server={args.client_or_server}')
  command.append(f'--port={args.port}')
  if args.creator_ip:
    # 420 give creator ip when running a game
    command.append(f'--creator_ip={args.creator_ip}')

  logging.info(command)
  subprocess.run(command)
  # Running the subprocess and capturing output and errors 
  # result = subprocess.run(command, capture_output=True, text=True)
  # logging.info('Subprocess output: %s', result.stdout) 
  # logging.error('Subprocess error: %s', result.stderr)

# def run_game(game_name: str, args: GameArgs, game_folder: str):
#     """Runs a game as a subprocess and ensures paths are correctly resolved."""
#     import os
    
#     # Resolve the full path of the game file
#     full_game_path = os.path.abspath(os.path.join(game_folder, game_name))
#     if not os.path.isfile(full_game_path):
#         raise FileNotFoundError(f"Game file not found: {full_game_path}")

#     logging.info('Resolved game file path: %s', full_game_path)
    
#     # Run the subprocess directly with the absolute path
#     command = ['python3', full_game_path, f'--client_or_server={args.client_or_server}', f'--port={args.port}']
    
#     # Run the command and capture the output
#     result = subprocess.run(command, capture_output=True, text=True)
    
#     logging.info('Subprocess output:\n%s', result.stdout)
#     if result.stderr:
#         logging.error('Subprocess error:\n%s', result.stderr)
    
#     if result.returncode != 0:
#         raise RuntimeError(f"Subprocess failed with return code {result.returncode}")




if __name__ == '__main__':
  run_game(game_name='game1.py', args=GameArgs(client_or_server='server', 
                                               port=65534), game_folder = f"users/a/game")