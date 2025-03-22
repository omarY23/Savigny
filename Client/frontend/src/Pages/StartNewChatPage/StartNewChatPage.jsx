import React, { useState, useEffect } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
function StartNewChatPage() {
  const [prompt, setPrompt] = useState('');
  const [messages, setMessages] = useState([]);
  const [chatThreadId, setChatThreadId] = useState(null);
  const [newMessage, setNewMessage] = useState('');
  const navigate = useNavigate();
  const location = useLocation();
  // Reset state when navigating to /new-chat (fresh start)
  useEffect(() => {
    if (location.pathname === '/new-chat') {
      setPrompt('');
      setMessages([]);
      setChatThreadId(null);
      setNewMessage('');
    }
  }, [location.pathname]);
  useEffect(() => {
    if (chatThreadId) {
      fetchChatHistory(chatThreadId);
    }
  }, [chatThreadId]);
  const startNewChat = async () => {
    if (!prompt.trim()) {
      alert("Please enter a message to start a new chat.");
      return;
    }
    try {
      const response = await fetch('http://127.0.0.1:5000/start_chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt }),
      });
      if (!response.ok) {
        throw new Error(`HTTP error! Status: ${response.status}`);
      }
      const data = await response.json();
      const newChatThreadId = data.chat_id; // Updated to match backend response
      setChatThreadId(newChatThreadId);
      // Redirect to /chat/:id after starting the chat
      navigate(`/chat/${newChatThreadId}`);
    } catch (error) {
      console.error("Error starting new chat:", error.message);
      alert("Failed to connect to the server. Ensure it’s running and try again.");
    }
  };
  const fetchChatHistory = async (threadId) => {
    try {
      const response = await fetch(`http://127.0.0.1:5000/get_chat_history/${threadId}`);
      if (!response.ok) {
        throw new Error(`HTTP error! Status: ${response.status}`);
      }
      const data = await response.json();
      setMessages(data.messages);
    } catch (error) {
      console.error('Error fetching chat history:', error.message);
    }
  };
  const sendMessage = async () => {
    if (!newMessage.trim()) {
      alert("Please enter a message.");
      return;
    }
    try {
      const response = await fetch('http://127.0.0.1:5000/send_chat_message', { // Updated endpoint
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ chat_id: chatThreadId, user_message: newMessage }), // Updated key to chat_id
      });
      if (!response.ok) {
        throw new Error(`HTTP error! Status: ${response.status}`);
      }
      const data = await response.json();
      setMessages([...messages, { user_message: newMessage, bot_response: data.bot_response || "Processing..." }]);
      setNewMessage("");
      pollForResponse(chatThreadId);
    } catch (error) {
      console.error('Error sending message:', error.message);
    }
  };
  const pollForResponse = async (threadId) => {
    let attempts = 0;
    while (attempts < 10) {
      await new Promise(resolve => setTimeout(resolve, 5000)); // Wait 5 seconds
      try {
        const response = await fetch(`http://127.0.0.1:5000/get_chat_history/${threadId}`);
        if (!response.ok) {
          throw new Error(`HTTP error! Status: ${response.status}`);
        }
        const data = await response.json();
        if (data.messages[data.messages.length - 1].bot_response !== "Processing...") {
          setMessages(data.messages);
          break;
        }
      } catch (error) {
        console.error('Polling error:', error.message);
      }
      attempts++;
    }
  };
  return (
    <div>
      <h2>{chatThreadId ? `Chat Thread ID: ${chatThreadId}` : "Start New Chat"}</h2>
      {chatThreadId && (
        <div>
          {messages.map((msg, index) => (
            <div key={index} style={{ marginBottom: "10px", padding: "10px", border: "1px solid #ccc" }}>
              <p><strong>You:</strong> {msg.user_message}</p>
              <p><strong>AI:</strong> {msg.bot_response || "Processing..."}</p>
            </div>
          ))}
        </div>
      )}
      {!chatThreadId && (
        <div>
          <textarea
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="Enter your message here..."
          />
          <button onClick={startNewChat}>Start Chat</button>
        </div>
      )}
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