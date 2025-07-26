import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, Link, useLocation } from 'react-router-dom';
import config from './../../../config.js'; // Import the config file
import './CasePage.css';
import IconSideBar from '../IconSidebar/IconSidebar.jsx';

// MODIFICATION: Add an import for your logo.
// Please ensure the path to your logo is correct.
import logo from './../../assets/LOGO_BG_REMOVE.png'; 

// MODIFICATION: The LoadingOverlay is now a full-screen sequential step indicator.
function LoadingOverlay({ isRunning, steps }) {
  if (!isRunning) return null;

  const containerStyle = {
    position: 'fixed',
    top: 0,
    left: 0,
    width: '100vw',
    height: '100vh',
    background: '#ffffff',
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    justifyContent: 'center',
    zIndex: 1000,
    gap: '1rem',
  };

  const contentStyle = {
    textAlign: 'center',
    width: '100%',
    maxWidth: '550px',
    padding: '20px',
  };

  const stepsContainerStyle = {
    textAlign: 'left',
    marginTop: '2rem',
    width: '100%',
  };
  
  const getStepStyle = (status) => ({
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    padding: '12px 0',
    borderBottom: '1px solid #e5e7eb',
    opacity: status === 'completed' ? 0.5 : 1,
    transition: 'opacity 0.4s ease-in-out',
    fontSize: '1rem',
  });

  return (
    <div style={containerStyle}>
      <div style={contentStyle}>
        {/* MODIFICATION: Using the logo and specific paragraph as requested */}
        <img src={logo} style={{height: '40%' , width: '40%'}} alt="Processing Logo" />
        <p style={{ fontSize: '1rem', color: '#666', marginTop: '0.5rem' }}>
          Processing.....
        </p>
        <div style={stepsContainerStyle}>
          {(steps.length > 0 ? steps : [{ text: 'Initializing...', status: 'running' }]).map((step, index) => (
            <div key={index} style={getStepStyle(step.status)}>
              <span>{step.text}</span>
              <div style={{ marginLeft: '20px' }}>
                {step.status === 'running' && <div className="spinner"></div>}
                {step.status === 'completed' && <span style={{ color: '#10b981', fontSize: '20px' }}>✓</span>}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

// Utility function to format bot response (no changes)
function formatBotResponse(response) {
  if (!response || response === 'Processing...') return response;
  const lines = response.split('\n').filter(line => line.trim());
  let formatted = '';
  let inList = false;
  lines.forEach(line => {
    line = line.trim();
    if (line.match(/^\[.*\].*:$/)) {
      formatted += `<h2 class="bot-message-heading">${line}</h2>`;
    } else if (line.match(/^\d+\.\s*\*\*.*\*\*:/)) {
      if (!inList) { formatted += '<ol class="bot-message-list">'; inList = true; }
      const match = line.match(/^\d+\.\s*\*\*(.*)\*\*:(.*)/);
      formatted += `<li><strong>${match[1]}</strong>:${match[2]}</li>`;
    } else if (line.match(/^\d+\.\s*.*:/)) {
      if (!inList) { formatted += '<ol class="bot-message-list">'; inList = true; }
      const match = line.match(/^\d+\.\s*(.*):(.*)/);
      formatted += `<li><strong>${match[1]}</strong>:${match[2]}</li>`;
    } else if (line.match(/^\s*$/)) {
      if (inList) { formatted += '</ol>'; inList = false; }
    } else {
      let processedLine = line
        .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
        .replace(/\(Section \d+.*?\)/g, '<span class="section-citation">$&</span>')
        .replace(/\(.*?\d{4}.*?\)/g, '<span class="case-citation">$&</span>');
      if (inList) { formatted += '</ol>'; inList = false; }
      formatted += `<p>${processedLine}</p>`;
    }
  });
  if (inList) formatted += '</ol>';
  return formatted;
}

// Utility function to deduplicate messages (no changes)
function deduplicateMessages(messages) {
  const seen = new Set();
  return messages.filter(msg => {
    const key = `${msg.user_message}|${msg.bot_response}`;
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

function CasePage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const [prompt, setPrompt] = useState('');
  const [messages, setMessages] = useState([]);
  const [summaries, setSummaries] = useState([]);
  const [filteredSummaries, setFilteredSummaries] = useState([]);
  const [threads, setThreads] = useState([]);
  const [error, setError] = useState(null);
  const [caseThreadId, setCaseThreadId] = useState(id || null);
  const [newMessage, setNewMessage] = useState('');
  const [selectedSummary, setSelectedSummary] = useState(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const [taskId, setTaskId] = useState(null);
  const [isPipelineRunning, setIsPipelineRunning] = useState(false);
  
  // MODIFICATION: Replaced loadingMessage with progressSteps
  const [progressSteps, setProgressSteps] = useState([]);

  useEffect(() => {
    const isNewCasePage = location.pathname === '/case' && !id;
    if (isNewCasePage) {
      setPrompt('');
      setMessages([]);
      setCaseThreadId(null);
      setError(null);
    } else if (id && id !== caseThreadId) {
      setCaseThreadId(id);
      setMessages([]);
    }
    fetchThreads();
    const intervalId = setInterval(fetchThreads, 5000);
    return () => clearInterval(intervalId);
  }, [location.pathname, id, caseThreadId]);

  useEffect(() => {
    if (caseThreadId && caseThreadId !== 'undefined') {
      fetchCaseHistory(caseThreadId);
    }
  }, [caseThreadId]);

  // MODIFICATION: Updated polling logic to manage the steps array
  useEffect(() => {
    if (!taskId) return;
    const intervalId = setInterval(async () => {
      try {
        const response = await fetch(`${config.backendUrl}/case/task_status/${taskId}`);
        const data = await response.json();
        if (data.state === 'PROGRESS') {
          const newStepText = data.details.status || 'Processing...';
          setProgressSteps(prevSteps => {
            if (prevSteps.length > 0 && prevSteps[prevSteps.length - 1].text === newStepText) {
              return prevSteps;
            }
            const updatedSteps = prevSteps.map(step => ({ ...step, status: 'completed' }));
            return [...updatedSteps, { text: newStepText, status: 'running' }];
          });
        } else if (data.state === 'SUCCESS') {
          clearInterval(intervalId);
          setProgressSteps(prevSteps => prevSteps.map(step => ({ ...step, status: 'completed' })));
          
          setTimeout(() => {
            setIsPipelineRunning(false);
            setTaskId(null);
            navigate(`/case/${data.result.case_thread_id}`);
          }, 1000); // Wait a second before navigating

        } else if (data.state === 'FAILURE') {
          clearInterval(intervalId);
          setIsPipelineRunning(false);
          setTaskId(null);
          setError(`Case analysis failed: ${data.details || 'An unknown error occurred.'}`);
        }
      } catch (err) {
        clearInterval(intervalId);
        setIsPipelineRunning(false);
        setError('Failed to get task status.');
      }
    }, 2500);
    return () => clearInterval(intervalId);
  }, [taskId, navigate]);

  const fetchCaseHistory = async (threadId) => {
    try {
      const response = await fetch(`${config.backendUrl}/get_case_history/${threadId}`);
      if (!response.ok) throw new Error(`HTTP error! Status: ${response.status}`);
      const data = await response.json();
      setMessages(deduplicateMessages(data.messages || []));
      setSummaries(data.summaries || []);
      setFilteredSummaries(data.summaries || []);
      setError(null);
    } catch (error) {
      setError('Failed to fetch case history.');
    }
  };

  const fetchThreads = async () => {
    try {
      const response = await fetch(`${config.backendUrl}/get_case_threads`);
      if (!response.ok) throw new Error(`HTTP error! Status: ${response.status}`);
      const data = await response.json();
      const sortedThreads = (data.threads || []).sort((a, b) => new Date(b.created_at) - new Date(a.created_at));
      setThreads(sortedThreads);
    } catch (error) {
      setError('Failed to fetch case threads.');
    } finally {
      setIsLoading(false);
    }
  };

  // MODIFICATION: Initialize progressSteps on new case start
  const startNewCase = async () => {
    if (!prompt.trim()) return;
    setIsPipelineRunning(true);
    setProgressSteps([{ text: 'Initiating case analysis...', status: 'running' }]);
    setError(null);
    try {
      const response = await fetch(`${config.backendUrl}/start_case`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt }),
      });
      if (response.status === 202) {
        const data = await response.json();
        setTaskId(data.task_id);
      } else {
        const errorData = await response.json();
        throw new Error(errorData.error || `HTTP error! Status: ${response.status}`);
      }
    } catch (error) {
      setError(`Failed to start a new case: ${error.message}`);
      setIsPipelineRunning(false);
    }
  };

  const sendMessage = async () => {
    if (!newMessage.trim()) return;
    try {
      const response = await fetch(`${config.backendUrl}/send_case_message`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ case_thread_id: caseThreadId, user_message: newMessage }),
      });
      if (!response.ok) throw new Error(`HTTP error! Status: ${response.status}`);
      const data = await response.json();
      const newMsg = { user_message: newMessage, bot_response: data.bot_response || 'Processing...' };
      setMessages(prev => deduplicateMessages([...prev, newMsg]));
      setNewMessage('');
    } catch (error) {
      setError('Failed to send message.');
    }
  };

  const truncateSummary = (summaryObj, h3Words = 10, pWords = 10) => {
    const text = summaryObj.content || '';
    const words = text.split(/\s+/).filter(Boolean);
    if (words.length <= h3Words) return { h3: words.join(' '), p: '' };
    const h3Text = words.slice(0, h3Words).join(' ');
    const pText = words.slice(h3Words, h3Words + pWords).join(' ');
    return { h3: h3Text, p: pText ? (words.length > h3Words + pWords ? `${pText}...` : pText) : '' };
  };

  const openModal = (summary) => setSelectedSummary(summary);
  const closeModal = () => setSelectedSummary(null);

  const handleSearch = (e) => {
    const query = e.target.value.toLowerCase();
    setSearchQuery(query);
    setFilteredSummaries(summaries.filter(s => s.content.toLowerCase().includes(query)));
  };

  return (
    <div className="case-page">
      {/* MODIFICATION: Pass 'steps' prop to the overlay */}
      <LoadingOverlay isRunning={isPipelineRunning} steps={progressSteps} />
      <div className="icon-sidebar-container"><IconSideBar /></div>

      <div className="sidebar-2">
        <div className="sidebar-header">
          <Link to="/case" className="new-case-button">
            <span className="plus-icon">+</span> New Case
          </Link>
        </div>
        <div className="threads-section">
          <h3 className="recent-title">Recent</h3>
          {isLoading ? (
            <p className="sidebar-info-text">Loading...</p>
          ) : threads.length > 0 ? (
            threads.map(thread => (
              <div key={thread.id} className={`thread-card ${String(thread.id) === String(caseThreadId) ? 'active' : ''}`}>
                <Link to={`/case/${thread.id}`} className="thread-link">
                  <div className="thread-title">
                    {thread.prompt.length > 50 ? thread.prompt.substring(0, 50) + '...' : thread.prompt}
                  </div>
                </Link>
              </div>
            ))
          ) : (
            <p className="sidebar-info-text">No recent cases.</p>
          )}
        </div>
      </div>

      <div className="main-content">
        {error && <div className="error-message">{error}</div>}
        {!caseThreadId && !isPipelineRunning ? (
          <div className="case-initiation-view">
            <div className="greeting">
              <h1 className="greeting-title">Lincoln Case</h1>
              <p className="greeting-subtitle">Describe your legal scenario!</p>
            </div>
            <div className="input-bot standalone-input">
              <div className="input-section">
                <div className="input-container">
                  <textarea
                    className="message-input"
                    value={prompt}
                    onChange={e => setPrompt(e.target.value)}
                    placeholder="Enter a case scenario to begin analysis..."
                    onKeyPress={e => e.key === 'Enter' && !e.shiftKey && (e.preventDefault(), startNewCase())}
                    rows="1"
                  />
                  <button className="send-button" onClick={startNewCase} disabled={!prompt.trim()}>
                    <div className="icon send-icon"></div>
                  </button>
                </div>
              </div>
            </div>
          </div>
        ) : (
          <div className="case-history">
            <div className="case-history-container">
              <div className="messages-container">
                {messages.map((msg, index) => (
                  <div key={index} className="chat-space">
                    <div className="message-bubble user-message">
                      <p className="message-content">{msg.user_message}</p>
                    </div>
                    <div className="message-bubble bot-message">
                      {msg.bot_response === 'Processing...' ? (
                        <div className="message-content status-processing">
                          <div className="typing-indicator"><span></span><span></span><span></span></div>
                        </div>
                      ) : (
                        <div className="message-content" dangerouslySetInnerHTML={{ __html: formatBotResponse(msg.bot_response) }} />
                      )}
                    </div>
                  </div>
                ))}
              </div>
              <div className="input-bot">
                <div className="input-section">
                  <div className="input-container">
                    <textarea
                      className="message-input"
                      value={newMessage}
                      onChange={e => setNewMessage(e.target.value)}
                      placeholder="Enter a follow-up message..."
                      onKeyPress={e => e.key === 'Enter' && !e.shiftKey && (e.preventDefault(), sendMessage())}
                      rows="1"
                    />
                    <button className="send-button" onClick={sendMessage} disabled={!newMessage.trim()}>
                      <div className="icon send-icon"></div>
                    </button>
                  </div>
                </div>
              </div>
            </div>
            <div className="summaries-section">
              <div className="summaries-container">
                <h3 className="side-panel-header">Relevant Cases</h3>
                <input
                  type="text"
                  className="search-bar"
                  value={searchQuery}
                  onChange={handleSearch}
                  placeholder="Search summaries..."
                />
                {filteredSummaries.length > 0 ? (
                  filteredSummaries.map((summary, index) => {
                    const { h3, p } = truncateSummary(summary);
                    return (
                      <div key={summary.id || index} className="summary-bubble" onClick={() => openModal(summary)}>
                        <h4 className="summary-title">{h3}</h4>
                        {p && <p className="summary-preview">{p}</p>}
                      </div>
                    );
                  })
                ) : (
                  <p className="info-text">No summaries available.</p>
                )}
              </div>
            </div>
          </div>
        )}

        {selectedSummary && (
          <div className="modal" onClick={closeModal}>
            <div className="modal-content" onClick={e => e.stopPropagation()}>
              <span className="modal-close" onClick={closeModal}>×</span>
              <h3>Summary</h3>
              <p>{selectedSummary.content}</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default CasePage;