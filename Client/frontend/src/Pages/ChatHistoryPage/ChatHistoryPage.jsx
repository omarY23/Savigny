import React, { useState, useEffect } from 'react';
import { useParams } from 'react-router-dom';
import './ChatHistoryPage.css';

function ChatHistoryPage() {
  const { id } = useParams();
  const [messages, setMessages] = useState([]);
  const [prompt, setPrompt] = useState('');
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
  const sendMessage = async () => {
    if (!prompt.trim()) {
      alert("Please enter a message.");
      return;
    }
    try {
      const response = await fetch('http://127.0.0.1:5000/send_chat_message', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ chat_id: id, user_message: prompt }),
      });
      if (!response.ok) {
        throw new Error(`HTTP error! Status: ${response.status}`);
      }
      const data = await response.json();
      setMessages([...messages, { user_message: prompt, bot_response: "Processing..." }]);
      setPrompt("");
      pollForResponse(id);
    } catch (error) {
      console.error('Error sending message:', error.message);
    }
  };
  const pollForResponse = async (threadId) => {
    let attempts = 0;
    while (attempts < 10) {
      await new Promise(resolve => setTimeout(resolve, 5000));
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
        <h2>Chat History</h2>
        <span className="thread-id">Thread ID: {id}</span>
      </div>
      
      <div className="messages-container">
        {messages.map((msg, index) => (
          <div key={index} className="message-wrapper">
            <div className="message-bubble user-message">
              <div className="message-header">You</div>
              <p className="message-content">{msg.user_message}</p>
              <div className="timestamp">Just now</div>
            </div>
            
            <div className="message-bubble bot-message">
              <div className="message-header">AI</div>
              <p className="message-content">
                {msg.bot_response === "Processing..." ? (
                  <span className="status-processing">
                    Processing<span className="loading-dots"></span>
                  </span>
                ) : (
                  msg.bot_response
                )}
              </p>
              <div className="timestamp">Just now</div>
            </div>
          </div>
        ))}
      </div>
      
      <div className="input-area">
        <div className="input-container">
          <input
            type="text"
            className="message-input"
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="Type your message..."
            onKeyPress={(e) => e.key === 'Enter' && sendMessage()}
          />
          <button className="send-button" onClick={sendMessage}>Send</button>
        </div>
      </div>
    </div>
  );
}
export default ChatHistoryPage;