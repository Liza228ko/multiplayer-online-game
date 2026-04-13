import socket
import logging

# logging.basicConfig(level=logging.INFO)
# logging.basicConfig(level=logging.DEBUG)

liza_logger = logging.getLogger('Lizaaaa')
logger = logging.getLogger('NetworkClass')


class Network: 
  """Client socket interface to communicate with s aserver."""

  def __init__(self, ip_address: str = "localhost"):
    self.client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    self.server = ip_address
    self.port = 63333
    self.addr = (self.server, self.port)
  
  def connect(self):
    try: 
      self.client.connect(self.addr)
    except:
      logging.error('Failed to connect')
      liza_logger.info('lalalalal')
      liza_logger.debug('my debug')
      liza_logger.error('my error')

  def accept(self):
    try: 
      self.client.accept(self.addr)
    except:
      logging.error('Failed to connect')
      liza_logger.info('lalalalal')
      liza_logger.debug('my debug')
      liza_logger.error('my error')
  
  # def send(self, data: str) -> str:
  #   """Sends string data to a server and returns responce."""
  #   try:
  #     self.client.send(str.encode(data))
  #     return self.client.recv(2048).decode("utf-8")
  #   except socket.error as e:
  #     print(e)
  

  def send(self, message: str):
    """Sends string data to a server"""
    data = message.encode()
    logger.debug('Sending: %s', data)
    try:
      self.client.send(data)
    except (socket.error, OSError) as e:
      logging.error('Failed to connect')
      raise ConnectionError("A network error occurred during communication.") from e

  def recieve(self) -> str:
    """Returns response"""
    try:
      data = self.client.recv(2048).decode("utf-8")
    except (socket.error, OSError) as e:
      logging.error('Failed to connect')
      raise ConnectionError("A network error occurred during communication.") from e
    logger.debug('Recieved: %s', data )
    return data
  
