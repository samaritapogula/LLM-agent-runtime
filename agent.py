from llm import get_response

class Agent:
    def __init__(self, client, model, max_tokens=300):
        self.client = client
        self.model = model
        self.max_tokens = max_tokens

        # Conversation history starts with a system prompt.
        self.messages = [
            {
                "role": "system",
                "content": (
                    "You are a helpful assistant. "
                    "Always use the conversation history to answer follow-up questions."
                ),
            }
        ]

    def chat(self, user_input):
        """Process one user message and return the assistant response."""
        # Add user message to history.
        self.messages.append(
            {
                "role": "user",
                "content": user_input,
            }
        )

        try:
            # Get assistant response.
            assistant_text = get_response(
                self.client,
                self.model,
                self.messages,
                self.max_tokens,
            )

            # Save assistant response.
            self.messages.append(
                {
                    "role": "assistant",
                    "content": assistant_text,
                }
            )

            return assistant_text

        except Exception:
            # Remove the last user message if the request failed.
            self.messages.pop()
            raise
