import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import config from './../../../config.js'; // Import the config file
import './ChatPage.css';
import IconSideBar from '../IconSidebar/IconSidebar.jsx';
import ArrowUp from "../../assets/up1.png"
import LincolnIcon from "../../assets/lincoln_logo/2.png";


// --- START OF EDITED SECTION ---
// Helper function to create authenticated headers
const getAuthHeaders = () => {
  const token = localStorage.getItem('token');
  return {
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${token}`
  };
};
// --- END OF EDITED SECTION ---


// Utility function to format bot response
function formatBotResponse(response) {
  if (!response || response === 'Processing...') return response;

  const lines = response.split('\n').filter(line => line.trim());
  let formatted = '';
  let inList = false;
  let inCodeBlock = false;

  lines.forEach(line => {
    line = line.trim();

    if (line.match(/^```/)) {
      if (inCodeBlock) {
        formatted += '</pre>';
        inCodeBlock = false;
      } else {
        formatted += '<pre class="bot-message-code-block-1">';
        inCodeBlock = true;
      }
      return;
    }
    if (inCodeBlock) {
      formatted += `${line}\n`;
      return;
    }

    if (line.match(/^$$.*$$.*:$/)) {
      formatted += `<h2 class="bot-message-heading-1">${line}</h2>`;
    } else if (line.match(/^\d+\.\s*\*\*.*\*\*:/)) {
      if (!inList) {
        formatted += '<ol class="bot-message-list-1">';
        inList = true;
      }
      const match = line.match(/^\d+\.\s*\*\*(.*)\*\*:(.*)/);
      formatted += `<li><strong>${match[1]}</strong>:${match[2]}</li>`;
    } else if (line.match(/^\d+\.\s*.*:/)) {
      if (!inList) {
        formatted += '<ol class="bot-message-list-1">';
        inList = true;
      }
      const match = line.match(/^\d+\.\s*(.*):(.*)/);
      formatted += `<li><strong>${match[1]}</strong>:${match[2]}</li>`;
    } else if (line.match(/^>\s*.+/)) {
      const quoteText = line.replace(/^>\s*/, '');
      formatted += `<blockquote class="bot-message-quote-1">${quoteText}</blockquote>`;
    } else if (line.match(/^\s*$/)) {
      if (inList) {
        formatted += '</ol>';
        inList = false;
      }
    } else {
      let processedLine = line
        .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
        .replace(/\*(.*?)\*/g, '<em>$1</em>')
        .replace(/`(.*?)`/g, '<code class="bot-message-inline-code-1">$1</code>')
        .replace(/$$Section \d+.*?$$/g, '<span class="section-citation-1">$&</span>')
        .replace(/$$.*?\d{4}.*?$$/g, '<span class="case-citation-1">$&</span>');
      if (inList) {
        formatted += '</ol>';
        inList = false;
      }
      formatted += `<p class="bot-message-paragraph-1">${processedLine}</p>`;
    }
  });

  if (inList) formatted += '</ol>';
  if (inCodeBlock) formatted += '</pre>';
  return formatted;
}

// Utility function to group threads by time
function groupThreadsByTime(threads) {
  const now = new Date();
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const sevenDaysAgo = new Date(today.getTime() - 7 * 24 * 60 * 60 * 1000);
  const thirtyDaysAgo = new Date(today.getTime() - 30 * 24 * 60 * 60 * 1000);

  const todayThreads = [];
  const past7DaysThreads = [];
  const past30DaysThreads = [];

  if (!Array.isArray(threads)) {
    console.warn('groupThreadsByTime: threads is not an array', threads);
    return { today: [], past7Days: [], past30Days: [] };
  }

  threads.forEach(thread => {
    const threadDate = new Date(thread.created_at);
    if (threadDate >= today) {
      todayThreads.push(thread);
    } else if (threadDate >= sevenDaysAgo) {
      past7DaysThreads.push(thread);
    } else if (threadDate >= thirtyDaysAgo) {
      past30DaysThreads.push(thread);
    }
  });

  return {
    today: todayThreads,
    past7Days: past7DaysThreads,
    past30Days: past30DaysThreads,
  };
}

function ChatPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [prompt, setPrompt] = useState('');
  const [messages, setMessages] = useState([]);
  const [threads, setThreads] = useState([]);
  const [filteredThreads, setFilteredThreads] = useState([]);
  const [error, setError] = useState(null);
  const [chatThreadId, setChatThreadId] = useState(id || null);
  const [newMessage, setNewMessage] = useState('');
  const [threadSearchQuery, setThreadSearchQuery] = useState('');
  const [isSidebarVisible, setIsSidebarVisible] = useState(true);
  const [expandedSections, setExpandedSections] = useState({
    today: true,
    past7Days: true,
    past30Days: true,
  });

  useEffect(() => {
    if (!id) {
      setPrompt('');
      setMessages([]);
      setChatThreadId(null);
      setNewMessage('');
      setThreadSearchQuery('');
      setFilteredThreads(threads);
      setError(null);
    } else if (id && id !== chatThreadId) {
      setChatThreadId(id);
      setMessages([]);
      setNewMessage('');
      setThreadSearchQuery('');
      setFilteredThreads(threads);
      setError(null);
    }

    fetchThreads();
    const intervalId = setInterval(fetchThreads, 5000);
    return () => clearInterval(intervalId);
  }, [id]);

  useEffect(() => {
    if (chatThreadId) {
      fetchChatHistory(chatThreadId);
    }
  }, [chatThreadId]);

  useEffect(() => {
    if (threadSearchQuery) {
      const filtered = (threads || []).filter(thread =>
        thread.prompt?.toLowerCase().includes(threadSearchQuery.toLowerCase())
      );
      setFilteredThreads(filtered);
    } else {
      setFilteredThreads(threads || []);
    }
  }, [threads, threadSearchQuery]);

  const fetchChatHistory = async (threadId) => {
    try {
      const response = await fetch(`${config.backendUrl}/get_chat_history/${threadId}`, {
        headers: getAuthHeaders() // Add auth headers
      });
      if (!response.ok) {
        throw new Error(`HTTP error! Status: ${response.status}`);
      }
      const data = await response.json();
      const fetchedMessages = Array.isArray(data.messages) ? data.messages : [];
    setMessages(fetchedMessages);
    if (fetchedMessages.length > 0 && fetchedMessages[fetchedMessages.length - 1]?.bot_response === 'Processing...') {
      pollForResponse(threadId);
    }
      setError(null);
    } catch (error) {
      console.error('Error fetching chat history:', error.message);
      setError('Failed to fetch chat history. Please try again later.');
    }
  };

  const fetchThreads = async () => {
    try {
      const response = await fetch(`${config.backendUrl}/get_chat_threads`, {
        headers: getAuthHeaders() // Add auth headers
      });
      if (!response.ok) {
        throw new Error(`HTTP error! Status: ${response.status}`);
      }
      const data = await response.json();
      setThreads(Array.isArray(data.threads) ? data.threads : []);
      setError(null);
    } catch (error) {
      console.error('Error fetching chat threads:', error.message);
      if (error.response && error.response.status === 401) {
        setError("Your session has expired. Please log in again.");
        navigate('/login');
      } else {
        setError(error.message);
      }
      setThreads([]);
    }
  };

  const startNewChat = async () => {
    if (!prompt.trim()) {
      alert('Please enter a message to start a new chat.');
      return;
    }
    try {
      const response = await fetch(`${config.backendUrl}/start_chat`, {
        method: 'POST',
        headers: getAuthHeaders(), // Add auth headers
        body: JSON.stringify({ prompt }),
      });
      if (!response.ok) {
        throw new Error(`HTTP error! Status: ${response.status}`);
      }
      const data = await response.json();
      const newChatThreadId = data.chat_id;
      setChatThreadId(newChatThreadId);

      // Add the initial message to the UI immediately
      setMessages([{ user_message: prompt, bot_response: 'Processing...' }]);

      navigate(`/chat/${newChatThreadId}`);
      
      // *** ADD THIS LINE ***
      // Start polling for the final response.
      pollForResponse(newChatThreadId); 
      
      setError(null);
    } catch (error) {
      console.error('Error starting new chat:', error.message);
      setError('Failed to start a new chat. Please try again later.');
    }
  };

  const sendMessage = async () => {
    if (!newMessage.trim()) {
      alert('Please enter a message.');
      return;
    }
    try {
      const response = await fetch(`${config.backendUrl}/send_chat_message`, {
        method: 'POST',
        headers: getAuthHeaders(), // Add auth headers
        body: JSON.stringify({ chat_id: chatThreadId, user_message: newMessage }),
      });
      if (!response.ok) {
        throw new Error(`HTTP error! Status: ${response.status}`);
      }
      const data = await response.json();
      setMessages([...messages, { user_message: newMessage, bot_response: 'Processing...' }]);
      setNewMessage('');
      pollForResponse(chatThreadId);
      setError(null);
    } catch (error) {
      console.error('Error sending message:', error.message);
      setError('Failed to send message. Please try again later.');
    }
  };

  const pollForResponse = async (threadId) => {
    let attempts = 0;
    while (attempts < 10) {
      await new Promise(resolve => setTimeout(resolve, 5000));
      try {
        const response = await fetch(`${config.backendUrl}/get_chat_history/${threadId}`, {
          headers: getAuthHeaders() // Add auth headers
        });
        if (!response.ok) {
          throw new Error(`HTTP error! Status: ${response.status}`);
        }
        const data = await response.json();
        if (data.messages && data.messages[data.messages.length - 1]?.bot_response !== 'Processing...') {
          setMessages(Array.isArray(data.messages) ? data.messages : []);
          setError(null);
          break;
        }
      } catch (error) {
        console.error('Polling error:', error.message);
        setError('Failed to fetch response. Please try again later.');
      }
      attempts++;
    }
  };

  const handleThreadSearch = (e) => {
    setThreadSearchQuery(e.target.value);
  };

  const toggleSection = (section) => {
    setExpandedSections(prev => ({
      ...prev,
      [section]: !prev[section],
    }));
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

  function getCategories(prompt) {
    const lowerPrompt = prompt?.toLowerCase() || '';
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

  const toggleSidebar = () => {
    setIsSidebarVisible(!isSidebarVisible);
  };

  const groupedThreads = groupThreadsByTime(filteredThreads);

  return (
    <div className='chat-main'>

    <div className="chat-page-1">
      <div className={`sidebar-1 ${isSidebarVisible ? 'sidebar-visible-1' : 'sidebar-hidden-1'}`}>
        <div className="sidebar-header-1">
          {/* Changed to be more generic */}
          <p>omar's workspace</p>
        </div>
        <div className="thread-search-container-1">
          <input
            type="text"
            className="thread-search-bar-1"
            value={threadSearchQuery}
            onChange={handleThreadSearch}
            placeholder="Search conversations..."
          />
        </div>
        <div className="threads-section-1">
          {error && <p className="sidebar-error-message-1">Error: {error}</p>}
          {filteredThreads.length === 0 && !error ? (
            <p className="sidebar-no-threads-1">
              {threadSearchQuery ? 'No threads match your search.' : 'No past conversations yet.'}
            </p>
          ) : (
            <>
              <div className="thread-cluster-1">
                <div className="cluster-header-1" onClick={() => toggleSection('today')}>
                  <h3>Today</h3>
                  <span className={`toggle-icon-1 ${expandedSections.today ? 'expanded' : ''}`} />
                </div>
                {expandedSections.today &&
                  groupedThreads.today.map(thread => (
                    <div
                      key={thread.id}
                      className={`thread-card-1 ${String(thread.id) === String(chatThreadId) ? 'active' : ''}`}
                    >
                      {/* <div className="thread-categories-1">
                        {getCategories(thread.prompt).map((cat, index) => (
                          <span key={index} className="category-tag-1">{cat}</span>
                        ))}
                      </div> */}
                      <Link to={`/chat/${thread.id}`} className="thread-link-1">
                        <div className="thread-content-1">
                          <div className="thread-title-1">
                            {thread.prompt && thread.prompt.length > 40
                              ? thread.prompt.substring(0, 30) + '...'
                              : thread.prompt || 'Untitled'}
                          </div>
                          {/* <div className="thread-header-1">
                            <span className="thread-timestamp-1">{formatRelativeTime(thread.created_at)}</span>
                          </div> */}
                        </div>
                      </Link>
                      {hasAiResponded(thread.id) && <span className="ai-badge-1">AI Responded</span>}
                    </div>
                  ))}
              </div>
              <div className="thread-cluster-1">
                <div className="cluster-header-1" onClick={() => toggleSection('past7Days')}>
                  <h3>Previous 7 Days ({groupedThreads.past7Days.length})</h3>
                  <span className={`toggle-icon-1 ${expandedSections.past7Days ? 'expanded' : ''}`} />
                </div>
                {expandedSections.past7Days &&
                  groupedThreads.past7Days.map(thread => (
                    <div
                      key={thread.id}
                      className={`thread-card-1 ${String(thread.id) === String(chatThreadId) ? 'active' : ''}`}
                    >
                      {/* <div className="thread-categories-1">
                        {getCategories(thread.prompt).map((cat, index) => (
                          <span key={index} className="category-tag-1">{cat}</span>
                        ))}
                      </div> */}
                      <Link to={`/chat/${thread.id}`} className="thread-link-1">
                        <div className="thread-content-1">
                          <div className="thread-title-1">
                            {thread.prompt && thread.prompt.length > 40
                              ? thread.prompt.substring(0, 30) + '...'
                              : thread.prompt || 'Untitled'}
                          </div>
                          {/* <div className="thread-header-1">
                            <span className="thread-timestamp-1">{formatRelativeTime(thread.created_at)}</span>
                          </div> */}
                        </div>
                      </Link>
                      {hasAiResponded(thread.id) && <span className="ai-badge-1">AI Responded</span>}
                    </div>
                  ))}
              </div>
              <div className="thread-cluster-1">
                <div className="cluster-header-1" onClick={() => toggleSection('past30Days')}>
                  <h3>Past 30 Days ({groupedThreads.past30Days.length})</h3>
                  <span className={`toggle-icon-1 ${expandedSections.past30Days ? 'expanded' : ''}`} />
                </div>
                {expandedSections.past30Days &&
                  groupedThreads.past30Days.map(thread => (
                    <div
                      key={thread.id}
                      className={`thread-card-1 ${String(thread.id) === String(chatThreadId) ? 'active' : ''}`}
                    >
                      {/* <div className="thread-categories-1">
                        {getCategories(thread.prompt).map((cat, index) => (
                          <span key={index} className="category-tag-1">{cat}</span>
                        ))}
                      </div> */}
                      <Link to={`/chat/${thread.id}`} className="thread-link-1">
                        <div className="thread-content-1">
                          <div className="thread-title-1">
                            {thread.prompt && thread.prompt.length > 40
                              ? thread.prompt.substring(0, 30) + '...'
                              : thread.prompt || 'Untitled'}
                          </div>
                          {/* <div className="thread-header-1">
                            <span className="thread-timestamp-1">{formatRelativeTime(thread.created_at)}</span>
                          </div> */}
                        </div>
                      </Link>
                      {hasAiResponded(thread.id) && <span className="ai-badge-1">AI Responded</span>}
                    </div>
                  ))}
              </div>
            </>
          )}
          <div className="new-thread-button-container-1">
            <Link to="/chat">
              <button className="new-thread-button-1">New Chat</button>
            </Link>
          </div>
        </div>
      </div>
    
      <div className='wrapper-doc-chat'>
      <div className="main-content-1">
        {error && (
          <div className="error-message-1">
            {error}
          </div>
        )}
        <div className="chat-container-1">
          {/* <div className="messages-container-1">
            {messages.map((msg, index) => (
              <div key={index} className="chat-space-1">
                <div className="message-bubble-1 user-message-1">
                  <p className="message-content-1">{msg.user_message}</p>
                </div>
                <div className="message-bubble-1 bot-message-1">
                  {msg.bot_response === 'Processing...' ? (
                    <p className="message-content-1 status-processing-1">
                      Processing<span className="loading-dots-1"></span>
                    </p>
                  ) : (
                    <div
                      className="message-content-1"
                      dangerouslySetInnerHTML={{ __html: formatBotResponse(msg.bot_response) }}
                    />
                  )}
                </div>
              </div>
            ))}
          </div> */}
          <div className="input-bot-1">
            <div className="input-section-1">
              {!chatThreadId && (
                <div>
                  <div className='lincoln-tag'>
                    <img src={LincolnIcon} width='75px' height='75px'style={{marginBottom: '2rem'}}/>
                  </div>
                  <p className='chat-heading'>
                  <span className='chat'>Chat. </span> <span className='edit'>Resolve. </span> <span className='proceed'>Proceed. </span>
                </p>

                <div className="input-container-1-new">
                  <textarea
                    className="message-input-1"
                    value={prompt}
                    onChange={e => setPrompt(e.target.value)}
                    placeholder="Enter your message here..."
                    onKeyPress={e => e.key === 'Enter' && !e.shiftKey && (e.preventDefault(), startNewChat())}
                  />
                  <button className="send-button-1-chat" onClick={startNewChat}>
                    <img src={ArrowUp} width='20px' height='20px'/>
                  </button>
                </div>
                </div>
              )}
              {chatThreadId && (
                <div>
                   <div className="messages-container-1">
            {messages.map((msg, index) => (
              <div key={index} className="chat-space-1">
                <div className="message-bubble-1 user-message-1">
                  <p className="message-content-1">{msg.user_message}</p>
                </div>
                <div className="message-bubble-1 bot-message-1">
                  {msg.bot_response === 'Processing...' ? (
                    <p className="message-content-1 status-processing-1">
                      Processing<span className="loading-dots-1"></span>
                    </p>
                  ) : (
                    <div
                      className="message-content-1"
                      dangerouslySetInnerHTML={{ __html: formatBotResponse(msg.bot_response) }}
                    />
                  )}
                </div>
              </div>
            ))}
          </div>
                <div className="input-container-1">
                  <textarea
                    className="message-input-1"
                    value={newMessage}
                    onChange={e => setNewMessage(e.target.value)}
                    placeholder="Type your message..."
                    onKeyPress={e => e.key === 'Enter' && !e.shiftKey && (e.preventDefault(), sendMessage())}
                  />
                  <button className="send-button-1-chat" onClick={sendMessage}>
                    <img src={ArrowUp} width='20px' height='20px'/>
                  </button>
                </div>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
      </div>
      {/* {here goes wrapper doc} */}
    </div>
    </div>
  );
}

export default ChatPage;