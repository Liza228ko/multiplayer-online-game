import json

class UserDataManager:
  def __init__(self, file_path):
    """Initialize with the path to the data file."""
    self.file_path = file_path
    self.user_data = self.load_user_data()


  def save_user_data(self):
    """Save the user data dictionary to a file."""
    try:
      with open(self.file_path, 'w') as file:
          json.dump(self.user_data, file)  # Serialize the dictionary to JSON
          print(self.user_data)
      print("User data saved successfully.")
    except Exception as e:
      print(f"Error saving user data: {e}")


  def load_user_data(self):
    """Load user data from the file."""
    try:
      with open(self.file_path, 'r') as file:
          data = json.load(file)  # Deserialize JSON data into a dictionary
          print(data)
      print("User data loaded successfully.")
      return data
    except FileNotFoundError:
      print("No saved user data found.")
      return {}  # Return an empty dictionary if the file doesn't exist
    except Exception as e:
      print(f"Error loading user data: {e}")
      return {}