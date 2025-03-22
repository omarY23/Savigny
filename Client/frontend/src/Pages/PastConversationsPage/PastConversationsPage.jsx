import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import './PastConversationsPage.css';
function PastConversationsPage({ activeTab }) {
  const [threads, setThreads] = useState([]);
  const [error, setError] = useState(null);
  useEffect(() => {
    fetchThreads(); // Initial fetch
    const intervalId = setInterval(fetchThreads, 5000); // Poll every 5 seconds
    return () => clearInterval(intervalId);
  }, [activeTab]);
  const fetchThreads = async () => {
    try {
      const endpoint = activeTab === 'chat' ? '/get_chat_threads' : '/get_case_threads';
      const response = await fetch(`http://127.0.0.1:5000${endpoint}`);
      if (!response.ok) {
        throw new Error(`HTTP error! Status: ${response.status}`);
      }
      const data = await response.json();
      setThreads(data.threads);
      setError(null);
    } catch (error) {
      console.error(`Error fetching ${activeTab} threads:`, error.message);
      setError(error.message);
    }
  };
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
    return date.toLocaleDateString();
  }
  function getInitials(userId) {
    const users = { 1: 'J S', 2: 'T D', 3: 'R' };
    return users[userId] || 'U';
  }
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
  function hasAiResponded(threadId) {
    const thread = threads.find(t => t.id === threadId);
    return thread?.messages?.some(msg => msg.bot_response && msg.bot_response.trim() !== '');
  }
  return (
    <div className="past-conversations-container">
      <div className="header">
        <h2>{activeTab === 'chat' ? 'Chat Threads' : 'Case Threads'}</h2>
        <span className="see-all">See all ({threads.length || 0})</span>
      </div>
      <div className="threads-section">
        {error && <p className="error-message">Error: {error}. Ensure the server is running.</p>}
        {threads.length === 0 && !error ? (
          <p className="no-threads">No past {activeTab === 'chat' ? 'conversations' : 'case scenarios'} yet.</p>
        ) : (
          threads.map((thread) => (
            <div key={thread.id} className="thread-card">
              <div className="thread-header">
                <span className="initials">{getInitials(thread.user_id)}</span>
                <span className="timestamp">{formatRelativeTime(thread.created_at)}</span>
              </div>
              <Link to={`/${activeTab}/${thread.id}`} className="thread-link">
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
      <Link to={activeTab === 'chat' ? "/new-chat" : "/new-case"}>
        <button className="new-chat-button">Start a New {activeTab === 'chat' ? 'Chat' : 'Case'}</button>
      </Link>
    </div>
  );
}
export default PastConversationsPage;