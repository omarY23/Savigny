import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import './PastConversationsPage.css';

function PastConversationsPage() {
  const [threads, setThreads] = useState([]);
  const [error, setError] = useState(null); // State for error display

  useEffect(() => {
    fetchChatThreads(); // Initial fetch
    const intervalId = setInterval(fetchChatThreads, 5000); // Poll every 5 seconds
    return () => clearInterval(intervalId); // Cleanup on unmount
  }, []);

  const fetchChatThreads = async () => {
    try {
      const response = await fetch('http://127.0.0.1:5000/get_chat_threads');
      if (!response.ok) {
        throw new Error(`HTTP error! Status: ${response.status}`);
      }
      const data = await response.json();
      setThreads(data.threads);
      setError(null); // Clear error on success
    } catch (error) {
      console.error('Error fetching chat threads:', error.message);
      setError(error.message);
    }
  };

  // Function to format timestamp relative to now (e.g., "3 minutes ago")
  function formatRelativeTime(dateStr) {
    const now = new Date();
    const date = new Date(dateStr);
    const diffMs = now - date;
    
    const diffSeconds = Math.floor(diffMs / 1000);
    const diffMinutes = Math.floor(diffSeconds / 60);
    const diffHours = Math.floor(diffMinutes / 60);
    const diffDays = Math.floor(diffHours / 24);

    if (diffSeconds < 60) return `${diffSeconds} seconds ago`;
    if (diffMinutes < 60) return `${diffMinutes} minutes ago`;
    if (diffHours < 24) return `${diffHours} hours ago`;
    if (diffDays < 7) return `${diffDays} days ago`;
    return date.toLocaleDateString(); // Fallback to date if older
  }

  // Function to get initials from user_id (simplified, assuming user_id maps to initials)
  function getInitials(userId) {
    const users = {
      1: 'J S', // Example: User 1 has initials "J S"
      2: 'T D', // Example: User 2 has initials "T D"
      3: 'R',   // Example: User 3 has initials "R"
    };
    return users[userId] || 'U'; // Default to 'U' for unknown users
  }

  // Function to determine categories/tags (simplified, based on prompt content)
  function getCategories(prompt) {
    const lowerPrompt = prompt.toLowerCase();
    const categories = [];
    if (lowerPrompt.includes('privacy')) categories.push('Privacy');
    if (lowerPrompt.includes('healthcare')) categories.push('Healthcare');
    if (lowerPrompt.includes('campaign')) categories.push('Marketing');
    if (lowerPrompt.includes('product')) categories.push('Product Development');
    if (lowerPrompt.includes('support')) categories.push('Customer Support');
    return categories.length ? categories : ['General'];
  }

  // Function to check if AI responded (simplified, based on bot_response presence in messages)
  function hasAiResponded(threadId) {
    const thread = threads.find(t => t.id === threadId);
    return thread?.messages?.some(msg => msg.bot_response && msg.bot_response.trim() !== '');
  }

  return (
    <div className="past-conversations-container">
      <div className="header">
        <h2>Chat Threads</h2>
        <span className="see-all">See all ({threads.length || 0})</span>
      </div>
      
      {/* Main Threads Section */}
      <div className="threads-section">
        {error && <p className="error-message">Error: {error}. Ensure the server is running at http://127.0.0.1:5000.</p>}
        {threads.length === 0 && !error ? (
          <p className="no-threads">No past conversations yet.</p>
        ) : (
          threads.map((thread) => (
            <div key={thread.id} className="thread-card">
              <div className="thread-header">
                <span className="initials">{getInitials(thread.user_id)}</span>
                <span className="timestamp">{formatRelativeTime(thread.created_at)}</span>
              </div>
              <Link to={`/chat/${thread.id}`} className="thread-link">
                <div className="thread-content">
                  <div className="thread-title">{thread.prompt.length > 50 ? thread.prompt.substring(0, 50) + '...' : thread.prompt}</div>
                  <div className="thread-categories">
                    {getCategories(thread.prompt).map((cat, index) => (
                      <span key={index} className="category-tag">{cat}</span>
                    ))}
                  </div>
                </div>
              </Link>
              {hasAiResponded(thread.id) && <span className="ai-badge">AI Responded</span>}
            </div>
          ))
        )}
      </div>

      {/* Forum Discussions Section (Optional, can be expanded with real data) */}
      <div className="forum-section">
        <div className="forum-header">
          <h3>Forum Discussions</h3>
          <Link to="/forum" className="see-all-link">See all ({threads.length || 0})</Link>
        </div>
        {threads.slice(0, 3).map((thread) => (
          <div key={thread.id} className="thread-card forum-thread">
            <div className="thread-header">
              <span className="initials">{getInitials(thread.user_id)}</span>
              <span className="timestamp">{formatRelativeTime(thread.created_at)}</span>
            </div>
            <Link to={`/chat/${thread.id}`} className="thread-link">
              <div className="thread-content">
                <div className="thread-title">{thread.prompt.length > 50 ? thread.prompt.substring(0, 50) + '...' : thread.prompt}</div>
                <div className="thread-categories">
                  {getCategories(thread.prompt).map((cat, index) => (
                    <span key={index} className="category-tag">{cat}</span>
                  ))}
                </div>
              </div>
            </Link>
            {hasAiResponded(thread.id) && <span className="ai-badge">AI Responded</span>}
            <span className="comments">12 comments</span>
          </div>
        ))}
      </div>

      {/* Re-added Start a New Chat button */}
      <Link to="/new-chat">
        <button className="new-chat-button">Start a New Chat</button>
      </Link>
    </div>
  );
}

export default PastConversationsPage;