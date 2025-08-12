import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, Link, useLocation } from 'react-router-dom';
import config from './../../../config.js';
import './CasePage.css';
import logo from './../../assets/LOGO_BG_REMOVE.png';
import LincolnIcon from "../../assets/lincoln_logo/2.png";
import ArrowUp from "../../assets/up1.png";

const getAuthHeaders = () => {
  const token = localStorage.getItem('token');
  return {
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${token}`
  };
};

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
    width: '40%',
    height: '40%',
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
  const [progressSteps, setProgressSteps] = useState([]);
  const [threadSearchQuery, setThreadSearchQuery] = useState('');
  const [filteredThreads, setFilteredThreads] = useState([]);
  const [isSidebarVisible, setIsSidebarVisible] = useState(true);

  useEffect(() => {
    const isNewCasePage = location.pathname === '/case' && !id;
    if (isNewCasePage) {
      setPrompt('');
      setMessages([]);
      setCaseThreadId(null);
      setThreadSearchQuery('');
      setFilteredThreads(threads);
      setError(null);
    } else if (id && id !== caseThreadId) {
      setCaseThreadId(id);
      setThreadSearchQuery('');
      setMessages([]);
      setFilteredThreads(threads);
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

  useEffect(() => {
    if (!taskId) return;
    const intervalId = setInterval(async () => {
      try {
        const response = await fetch(`${config.backendUrl}/case/task_status/${taskId}`, {
          headers: getAuthHeaders()
        });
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
          }, 1000);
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
      const response = await fetch(`${config.backendUrl}/get_case_history/${threadId}`, {
        headers: getAuthHeaders()
      });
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
      const response = await fetch(`${config.backendUrl}/get_case_threads`, {
        headers: getAuthHeaders()
      });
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

  const startNewCase = async () => {
    if (!prompt.trim()) return;
    setIsPipelineRunning(true);
    setProgressSteps([{ text: 'Initiating case analysis...', status: 'running' }]);
    setError(null);
    try {
      const response = await fetch(`${config.backendUrl}/start_case`, {
        method: 'POST',
        headers: getAuthHeaders(),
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

  const handleThreadSearch = (e) => {
    setThreadSearchQuery(e.target.value);
  };

  const sendMessage = async () => {
    if (!newMessage.trim()) return;
    try {
      const response = await fetch(`${config.backendUrl}/send_case_message`, {
        method: 'POST',
        headers: getAuthHeaders(),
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

  const toggleSidebar = () => {
    setIsSidebarVisible(!isSidebarVisible);
  };

  return (
    <div className="case-page">
      <LoadingOverlay isRunning={isPipelineRunning} steps={progressSteps} />
      <div className="case-page-1">
        <div className={`sidebar-2 ${isSidebarVisible ? 'sidebar-visible-2' : 'sidebar-hidden-2'}`}>
          <div className="sidebar-header">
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
          <div className="threads-section">
            <h3 className="recent-title">Recent</h3>
            {isLoading ? (
              <p className="sidebar-info-text">Loading...</p>
            ) : threads.length > 0 ? (
              threads.map(thread => (
                <div key={thread.id} className={`thread-card ${String(thread.id) === String(caseThreadId) ? 'active' : ''}`}>
                  <Link to={`/case/${thread.id}`} className="thread-link">
                    <div className="thread-title">
                      {thread.prompt.length > 40 ? thread.prompt.substring(0, 30) + '...' : thread.prompt}
                    </div>
                  </Link>
                </div>
              ))
            ) : (
              <p className="sidebar-info-text">No recent cases.</p>
            )}
            <div className="new-case-button-container">
              <Link to="/case">
                <button className="new-case-button">New Case</button>
              </Link>
            </div>
          </div>
        </div>
        <div className='wrapper-doc-case'>
          <div className="main-content">
            {error && <div className="error-message">{error}</div>}
            {!caseThreadId && !isPipelineRunning ? (
              <div>
                <div className='lincoln-tag'>
                  <img src={LincolnIcon} width='75px' height='75px' style={{marginBottom: '2rem'}}/>
                </div>
                <p className='case-heading'>
                  <span className='case'>State. </span> <span className='edit'>Analyze. </span> <span className='proceed'>Act. </span>
                </p>
                <div className="input-container-2-new">
                  <textarea
                    className="message-input-2"
                    value={prompt}
                    onChange={e => setPrompt(e.target.value)}
                    placeholder="Enter a case scenario to begin analysis..."
                    onKeyPress={e => e.key === 'Enter' && !e.shiftKey && (e.preventDefault(), startNewCase())}
                    rows="1"
                  />
                  <button className="send-button-2-case" onClick={startNewCase} disabled={!prompt.trim()}>
                    <img src={ArrowUp} width='19px' height='19px'/>
                  </button>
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
                  <div className='prompt-container-2'>
                    <div className="input-container-2">
                      <textarea
                        className="message-input"
                        value={newMessage}
                        onChange={e => setNewMessage(e.target.value)}
                        placeholder="Enter a follow-up message..."
                        onKeyPress={e => e.key === 'Enter' && !e.shiftKey && (e.preventDefault(), sendMessage())}
                        rows="1"
                      />
                      <button className="send-button-2-case" onClick={sendMessage} disabled={!newMessage.trim()}>
                        <img src={ArrowUp} width='20px' height='20px'/>
                      </button>
                    </div>
                  </div>
                </div>
                <div className="summaries-section">
                  <div className="summaries-container">
                    <h3 className="side-panel-header">Relevant Judgements</h3>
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
      </div>
    </div>
  );
}

export default CasePage;