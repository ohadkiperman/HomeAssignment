class ChatStateManager:
    def __init__(self, max_messages=20):
        self.phase = "info"
        self.messages = []
        self.user_info = None
        self.max_messages = max_messages

    def add_message(self, role: str, content: str):
        """
        Add a new message to the conversation history.
        Keeps the number of stored messages under the max_messages limit.
        """
        self.messages.append({"role": role, "content": content})
        if len(self.messages) > self.max_messages:
            self.messages.pop(0)

    def transition_to_qa(self, profile):
        """Update state when user profile is confirmed"""
        self.user_info = profile
        self.phase = "qa"


    def reset(self):
        """
        Reset the conversation state.
        Clears messages, user info, and sets phase back to 'info'.
        """
        self.phase = "info"
        self.messages = []
        self.user_info = None