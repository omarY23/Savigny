import React, { useState, useEffect } from 'react';
import { useParams } from 'react-router-dom';
import './CaseHistoryPage.css';
function CaseHistoryPage() {
  const { id } = useParams(); // Get the case thread ID from the URL
  const [messages, setMessages] = useState([]);
  const [prompt, setPrompt] = useState('');
  // Fetch case history when the component mounts or the ID changes
  useEffect(() => {
    fetchCaseHistory(id);
  }, [id]);
  const fetchCaseHistory = async (threadId) => {
    try {
      const response = await fetch(`http://127.0.0.1:5000/get_case_history/${threadId}`);
      if (!response.ok) {
        throw new Error(`HTTP error! Status: ${response.status}`);
      }
      const data = await response.json();
      setMessages(data.messages);
    } catch (error) {
      console.error('Error fetching case history:', error.message);
      alert("Failed to fetch case history. Ensure the server is running and try again.");
    }
  };
  // Function to send a follow-up message in the case thread
  const sendMessage = async () => {
    if (!prompt.trim()) {
      alert("Please enter a message.");
      return;
    }
    try {
      const response = await fetch('http://127.0.0.1:5000/send_case_message', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ case_thread_id: id, user_message: prompt }),
      });
      if (!response.ok) {
        throw new Error(`HTTP error! Status: ${response.status}`);
      }
      const data = await response.json();
      setMessages([...messages, { user_message: prompt, bot_response: data.bot_response || "Processing..." }]);
      setPrompt(""); // Clear input field
      pollForResponse(id);
    } catch (error) {
      console.error('Error sending message:', error.message);
      alert("Failed to send message. Ensure the server is running and try again.");
    }
  };
  // Poll for Lincoln's response after sending a message
  const pollForResponse = async (threadId) => {
    let attempts = 0;
    while (attempts < 10) {
      await new Promise(resolve => setTimeout(resolve, 5000)); // Wait 5 seconds
      try {
        const response = await fetch(`http://127.0.0.1:5000/get_case_history/${threadId}`);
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
    <div className="case-history-container">
      <div className="case-header">
        <h2>Case History</h2>
        <span className="case-id">Thread ID: {id}</span>
      </div>
      
      <div className="messages-container">
        {messages.map((msg, index) => (
          <div key={index}>
            <div className="message-bubble user-message">
              <div className="message-header">You</div>
              <p className="message-content">{msg.user_message}</p>
            </div>
            
            <div className="message-bubble bot-message">
              <div className="message-header">Lincoln</div>
              <p className="message-content">
                {msg.bot_response || <span className="status-processing">Processing<span className="loading-dots"></span></span>}
              </p>
            </div>
          </div>
        ))}
      </div>
      
      <div className="input-container">
        <input
          type="text"
          className="message-input"
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          placeholder="Type your follow-up..."
        />
        <button className="send-button" onClick={sendMessage}>Send</button>
      </div>
    </div>
  );
}
export default CaseHistoryPage;