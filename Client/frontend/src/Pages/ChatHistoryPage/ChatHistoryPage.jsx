import React, { useState, useEffect } from 'react';
import { useParams } from 'react-router-dom';
import './ChatHistoryPage.css'; // Import the CSS file

function ChatHistoryPage() {
  const { id } = useParams(); // Get the chat thread ID from the URL
  const [messages, setMessages] = useState([]);
  const [prompt, setPrompt] = useState('');

  // Fetch the chat history for the selected thread
  useEffect(() => {
    fetchChatHistory(id);
  }, [id]);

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

  // Function to send a message in the selected chat thread
  const sendMessage = async () => {
    if (!prompt.trim()) {
      alert("Please enter a message.");
      return;
    }

    try {
      const response = await fetch('http://127.0.0.1:5000/send_message', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ chat_thread_id: id, user_message: prompt }),
      });

      if (!response.ok) {
        throw new Error(`HTTP error! Status: ${response.status}`);
      }

      const data = await response.json();
      setMessages([...messages, { user_message: prompt, bot_response: "Processing..." }]);
      setPrompt(""); // Clear input field
      pollForResponse(id);
    } catch (error) {
      console.error('Error sending message:', error.message);
    }
  };

  // Poll for AI response after sending a message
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
    <div className="chat-container">
      <div className="chat-header">
        <span className="version">v1.1 RAG</span>
      </div>
      <div className="chat-messages">
        {messages.map((msg, index) => (
          <div key={index} className="message-bubble">
            {msg.user_message && (
              <div className="user-message">
                <p><strong>You:</strong> {msg.user_message}</p>
              </div>
            )}
            {msg.bot_response && (
              <div className="bot-message">
                <p><strong>AI:</strong> {msg.bot_response}</p>
              </div>
            )}
          </div>
        ))}
      </div>
      <div className="input-section">
        <input
          type="text"
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          placeholder="Type your legal scenario..."
          className="message-input"
        />
        <button onClick={sendMessage} className="send-button">
          <span className="paperclip-icon">📎</span>
        </button>
      </div>
    </div>
  );
}

export default ChatHistoryPage;