// StartNewCasePage.js
import React, { useState, useEffect } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';

function StartNewCasePage() {
  const [prompt, setPrompt] = useState('');
  const [messages, setMessages] = useState([]);
  const [caseThreadId, setCaseThreadId] = useState(null);
  const [newMessage, setNewMessage] = useState('');
  const navigate = useNavigate();
  const location = useLocation();

  useEffect(() => {
    if (location.pathname === '/new-case') {
      setPrompt('');
      setMessages([]);
      setCaseThreadId(null);
      setNewMessage('');
    }
  }, [location.pathname]);

  useEffect(() => {
    if (caseThreadId) {
      fetchCaseHistory(caseThreadId);
    }
  }, [caseThreadId]);

  const startNewCase = async () => {
    if (!prompt.trim()) {
      alert("Please enter a case scenario to start.");
      return;
    }
    try {
      const response = await fetch('http://127.0.0.1:5000/start_case', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt }),
      });
      if (!response.ok) {
        throw new Error(`HTTP error! Status: ${response.status}`);
      }
      const data = await response.json();
      const newCaseThreadId = data.case_thread_id;
      setCaseThreadId(newCaseThreadId);
      navigate(`/case/${newCaseThreadId}`);
    } catch (error) {
      console.error("Error starting new case:", error.message);
      alert("Failed to connect to the server. Ensure it’s running and try again.");
    }
  };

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
    }
  };

  const sendMessage = async () => {
    if (!newMessage.trim()) {
      alert("Please enter a message.");
      return;
    }
    try {
      const response = await fetch('http://127.0.0.1:5000/send_case_message', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ case_thread_id: caseThreadId, user_message: newMessage }),
      });
      if (!response.ok) {
        throw new Error(`HTTP error! Status: ${response.status}`);
      }
      const data = await response.json();
      setMessages([...messages, { user_message: newMessage, bot_response: data.bot_response || "Processing..." }]);
      setNewMessage("");
      pollForResponse(caseThreadId);
    } catch (error) {
      console.error('Error sending message:', error.message);
    }
  };

  const pollForResponse = async (threadId) => {
    let attempts = 0;
    while (attempts < 10) {
      await new Promise(resolve => setTimeout(resolve, 5000));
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
    <div>
      <h2>{caseThreadId ? `Case Thread ID: ${caseThreadId}` : "Start New Case"}</h2>
      {caseThreadId && (
        <div>
          {messages.map((msg, index) => (
            <div key={index} style={{ marginBottom: "10px", padding: "10px", border: "1px solid #ccc" }}>
              <p><strong>You:</strong> {msg.user_message}</p>
              <p><strong>AI:</strong> {msg.bot_response || "Processing..."}</p>
            </div>
          ))}
        </div>
      )}
      {!caseThreadId && (
        <div>
          <textarea
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="Enter your case scenario here..."
          />
          <button onClick={startNewCase}>Start Case</button>
        </div>
      )}
      {caseThreadId && (
        <div>
          <input
            type="text"
            value={newMessage}
            onChange={(e) => setNewMessage(e.target.value)}
            placeholder="Type your follow-up message..."
          />
          <button onClick={sendMessage}>Send</button>
        </div>
      )}
    </div>
  );
}

export default StartNewCasePage;