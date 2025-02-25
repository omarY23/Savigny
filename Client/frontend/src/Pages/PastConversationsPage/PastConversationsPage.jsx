import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import './PastConversationsPage.css';

function PastConversationsPage() {
  const [threads, setThreads] = useState([]);

  useEffect(() => {
    fetchChatThreads(); // Initial fetch
    const intervalId = setInterval(fetchChatThreads, 5000); // Poll every 5 seconds

    return () => clearInterval(intervalId); // Cleanup on unmount
  }, []);

  const fetchChatThreads = async () => {
    try {
      const response = await fetch('http://localhost:5000/get_chat_threads');
      if (!response.ok) {
        throw new Error(`HTTP error! Status: ${response.status}`);
      }
      const data = await response.json();
      setThreads(data.threads);
    } catch (error) {
      console.error('Error fetching chat threads:', error.message);
      // Optionally set an error state to display to the user
    }
  };

  return (
    <div className="past-conversations-container">
      <h2>Past Conversations</h2>
      {threads.length === 0 ? (
        <p>No past conversations yet.</p>
      ) : (
        <ul className="threads-list">
          {threads.map((thread) => (
            <li key={thread.id} className="thread-item">
              <Link to={`/chat/${thread.id}`} className="thread-link">
                {thread.prompt} (ID: {thread.id})
                {thread.case_study && <span className="case-study-badge">Case Study</span>}
              </Link>
            </li>
          ))}
        </ul>
      )}
      <Link to="/new-chat">
        <button className="new-chat-button">Start a New Chat</button>
      </Link>
    </div>
  );
}

export default PastConversationsPage;