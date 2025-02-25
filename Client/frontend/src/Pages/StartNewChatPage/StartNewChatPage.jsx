import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';

function StartNewChatPage() {
  const [prompt, setPrompt] = useState(''); // Initial prompt to start the chat
  const [messages, setMessages] = useState([]); // Chat history
  const [chatThreadId, setChatThreadId] = useState(null); // Store the thread ID after starting
  const [newMessage, setNewMessage] = useState(''); // For sending new messages
  const navigate = useNavigate();

  // Fetch chat history when chatThreadId changes
  useEffect(() => {
    if (chatThreadId) {
      fetchChatHistory(chatThreadId);
    }
  }, [chatThreadId]);

  // Function to start a new chat thread
  const startNewChat = async () => {
    if (!prompt.trim()) {
      alert("Please enter a case scenario to start a new chat.");
      return;
    }

    try {
      const response = await fetch('http://localhost:5000/start-chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt }),
      });

      if (response.ok) {
        const data = await response.json();
        setChatThreadId(data.chat_thread_id); // Set the thread ID to enable chatting
        // Don’t navigate away; stay on this page and start chatting
      } else {
        alert("Failed to start a new chat. Please try again.");
      }
    } catch (error) {
      console.error("Error starting new chat:", error);
      alert("An error occurred. Please try again.");
    }
  };

  // Fetch the chat history for the thread
  const fetchChatHistory = async (threadId) => {
    try {
      const response = await fetch(`http://localhost:5000/get_chat_history/${threadId}`);
      const data = await response.json();
      setMessages(data.messages);
    } catch (error) {
      console.error('Error fetching chat history:', error);
    }
  };

  // Function to send a message in the chat thread
  const sendMessage = async () => {
    if (!newMessage.trim()) {
      alert("Please enter a message.");
      return;
    }

    try {
      const response = await fetch('http://localhost:5000/send_message', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ chat_thread_id: chatThreadId, user_message: newMessage }),
      });

      const data = await response.json();
      setMessages([...messages, { user_message: newMessage, bot_response: "Processing..." }]);
      setNewMessage(""); // Clear input field
      pollForResponse(chatThreadId);

      // Handle case study checksum warning
      if (data.checksum) {
        alert(data.checksum); // Inform user if a second case study was attempted
      }
    } catch (error) {
      console.error('Error sending message:', error);
    }
  };

  // Poll for AI response after sending a message
  const pollForResponse = async (threadId) => {
    let attempts = 0;
    while (attempts < 10) {
      await new Promise(resolve => setTimeout(resolve, 5000)); // Wait 5 seconds
      const response = await fetch(`http://localhost:5000/get_chat_history/${threadId}`);
      const data = await response.json();

      if (data.messages[data.messages.length - 1].bot_response !== "Processing...") {
        setMessages(data.messages);
        break;
      }
      attempts++;
    }
  };

  return (
    <div>
      <h2>{chatThreadId ? `Chat Thread ID: ${chatThreadId}` : "Start New Chat"}</h2>

      {/* Show chat history once the thread starts */}
      {chatThreadId && (
        <div>
          {messages.map((msg, index) => (
            <div key={index} style={{ marginBottom: "10px", padding: "10px", border: "1px solid #ccc" }}>
              <p><strong>You:</strong> {msg.user_message}</p>
              <p><strong>AI:</strong> {msg.bot_response || "Processing..."}</p>
              {msg.case_study && <p><strong>Case Study:</strong> Yes</p>}
            </div>
          ))}
        </div>
      )}

      {/* Initial prompt input (hidden after starting the chat) */}
      {!chatThreadId && (
        <div>
          <textarea
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="Enter your case scenario here..."
          />
          <button onClick={startNewChat}>Start Chat</button>
        </div>
      )}

      {/* Message input for continuing the chat (shown after starting) */}
      {chatThreadId && (
        <div>
          <input
            type="text"
            value={newMessage}
            onChange={(e) => setNewMessage(e.target.value)}
            placeholder="Type your message..."
          />
          <button onClick={sendMessage}>Send</button>
        </div>
      )}
    </div>
  );
}

export default StartNewChatPage;