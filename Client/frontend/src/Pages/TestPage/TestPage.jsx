import React, { useState, useEffect, useRef } from 'react';
import { useParams, useNavigate, Link, useLocation } from 'react-router-dom';
import config from './../../../config.js';
// import './CasePage.css';
import IconSideBar from '../IconSidebar/IconSidebar.jsx';

// --- NEW: Loading Overlay Component ---
function LoadingOverlay({ isRunning, message }) {
  if (!isRunning) return null;

  return (
    <div className="loading-overlay">
      <div className="loading-box">
        <div className="spinner"></div>
        <p>{message}</p>
      </div>
    </div>
  );
}


// Utility function to format bot response (no changes)
function formatBotResponse(response) {
  if (!response || response === 'Processing...') return response;
  // ... (rest of the function is the same)
  const lines = response.split('\n').filter(line => line.trim());
  let formatted = '';
  let inList = false;

  lines.forEach(line => {
    line = line.trim();
    if (line.match(/^\[.*\].*:$/)) {
      formatted += `<h2 class="bot-message-heading">${line}</h2>`;
    } else if (line.match(/^\d+\.\s*\*\*.*\*\*:/)) {
      if (!inList) {
        formatted += '<ol class="bot-message-list">';
        inList = true;
      }
      const match = line.match(/^\d+\.\s*\*\*(.*)\*\*:(.*)/);
      formatted += `<li><strong>${match[1]}</strong>:${match[2]}</li>`;
    } else if (line.match(/^\d+\.\s*.*:/)) {
      if (!inList) {
        formatted += '<ol class="bot-message-list">';
        inList = true;
      }
      const match = line.match(/^\d+\.\s*(.*):(.*)/);
      formatted += `<li><strong>${match[1]}</strong>:${match[2]}</li>`;
    } else if (line.match(/^\s*$/)) {
      if (inList) {
        formatted += '</ol>';
        inList = false;
      }
    } else {
      let processedLine = line
        .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
        .replace(/\(Section \d+.*?\)/g, '<span class="section-citation">$&</span>')
        .replace(/\(.*?\d{4}.*?\)/g, '<span class="case-citation">$&</span>');
      if (inList) {
        formatted += '</ol>';
        inList = false;
      }
      formatted += `<p>${processedLine}</p>`;
    }
  });

  if (inList) formatted += '</ol>';
  return formatted;
}

// ... (other utility functions like deduplicateMessages, groupThreadsByTime, etc. remain the same)
function deduplicateMessages(messages) {
    const seen = new Set();
    return messages.filter(msg => {
      const key = `${msg.user_message}|${msg.bot_response}`;
      if (seen.has(key)) {
        return false;
      }
      seen.add(key);
      return true;
    });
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
      return {
        today: todayThreads,
        past7Days: past7DaysThreads,
        past30Days: past30DaysThreads,
      };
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
  
function CasePage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const [prompt, setPrompt] = useState('');
  const [messages, setMessages] = useState([]);
  const [summaries, setSummaries] = useState([]);
  const [threads, setThreads] = useState([]);
  const [error, setError] = useState(null);
  const [caseThreadId, setCaseThreadId] = useState(id || null);
  const [newMessage, setNewMessage] = useState('');
  const [selectedSummary, setSelectedSummary] = useState(null);
  const [isLoading, setIsLoading] = useState(true);

  // --- NEW STATE FOR PIPELINE LOADING ---
  const [taskId, setTaskId] = useState(null);
  const [isPipelineRunning, setIsPipelineRunning] = useState(false);
  const [loadingMessage, setLoadingMessage] = useState('');

  useEffect(() => {
    // ... (existing useEffect for location changes)
  }, [location.pathname, id]);

  useEffect(() => {
    if (caseThreadId && caseThreadId !== 'undefined') {
      fetchCaseHistory(caseThreadId);
    }
  }, [caseThreadId]);

  // --- NEW: useEffect for polling the pipeline status ---
  useEffect(() => {
    if (!taskId) return;

    const intervalId = setInterval(async () => {
      try {
        const response = await fetch(`${config.backendUrl}/case/task_status/${taskId}`);
        const data = await response.json();

        if (data.state === 'PROGRESS') {
          setLoadingMessage(data.details.status || 'Processing...');
        } else if (data.state === 'SUCCESS') {
          clearInterval(intervalId);
          setIsPipelineRunning(false);
          setTaskId(null);
          const finalResult = data.result;
          // Navigate to the new case page now that it's ready
          navigate(`/case/${finalResult.case_thread_id}`);
        } else if (data.state === 'FAILURE') {
          clearInterval(intervalId);
          setIsPipelineRunning(false);
          setTaskId(null);
          setError(`Case analysis failed: ${data.details || 'An unknown error occurred.'}`);
        }
      } catch (err) {
        clearInterval(intervalId);
        setIsPipelineRunning(false);
        setError('Failed to get task status. Please check your connection.');
      }
    }, 2500); // Poll every 2.5 seconds

    return () => clearInterval(intervalId); // Cleanup
  }, [taskId, navigate]);


  const fetchCaseHistory = async (threadId) => {
    // ... (existing function, no changes needed)
  };

  const fetchThreads = async () => {
    // ... (existing function, no changes needed)
  };

  // --- UPDATED: startNewCase function ---
  const startNewCase = async () => {
    if (!prompt.trim()) {
      alert('Please enter a case scenario to start.');
      return;
    }
    
    setIsPipelineRunning(true);
    setLoadingMessage('Initiating case analysis...');
    setError(null);

    try {
      const response = await fetch(`${config.backendUrl}/start_case`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt }),
      });

      if (response.status === 202) { // 202 Accepted means the task has started
        const data = await response.json();
        setTaskId(data.task_id); // Store the task ID to start polling
      } else {
        const errorData = await response.json();
        throw new Error(errorData.error || `HTTP error! Status: ${response.status}`);
      }
    } catch (error) {
      console.error('Error starting new case:', error.message);
      setError(`Failed to start a new case: ${error.message}`);
      setIsPipelineRunning(false);
    }
  };


  const sendMessage = async () => {
    // ... (existing function, no changes needed)
  };
  
  // ... (all other helper functions and rendering logic remain the same)

  return (
    <div className="case-page">
      {/* --- RENDER THE LOADING OVERLAY --- */}
      <LoadingOverlay isRunning={isPipelineRunning} message={loadingMessage} />

      {isLoading ? (
        <p>Loading threads...</p>
      ) : (
        <>
          {/* All your existing sidebar and main content JSX */}
          <div className={`sidebar-2 ${true ? 'sidebar-visible' : 'sidebar-hidden'}`}>
            {/* ... sidebar content ... */}
          </div>
          <div>
            <IconSideBar />
          </div>
          <div className="main-content">
            {/* ... main content with messages, summaries, input box etc. ... */}
             {error && (
              <div className="error-message">
                {error}
              </div>
            )}
            <div className="case-history">
              <div className="case-history-container">
                <div className="content-container">
                  <div className="messages-container">
                    {messages.map((msg, index) => (
                      <div key={`${msg.user_message}|${msg.bot_response}|${index}`} className="chat-space">
                        <div className="message-bubble user-message">
                          <p className="message-content">{msg.user_message}</p>
                        </div>
                        <div className="message-bubble bot-message">
                          {msg.bot_response === 'Processing...' ? (
                            <p className="message-content status-processing">
                              Processing<span className="loading-dots"></span>
                            </p>
                          ) : (
                            <div
                              className="message-content"
                              dangerouslySetInnerHTML={{ __html: formatBotResponse(msg.bot_response) }}
                            />
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
                <div className="input-bot">
                  <div className="input-section">
                    {!caseThreadId && (
                      <div className="input-container">
                        <textarea
                          className="message-input"
                          value={prompt}
                          onChange={e => setPrompt(e.target.value)}
                          placeholder="Enter your case scenario here..."
                          onKeyPress={e => e.key === 'Enter' && !e.shiftKey && (e.preventDefault(), startNewCase())}
                        />
                        <button className="send-button" onClick={startNewCase}>
                          <div className="icon send-icon"></div>
                        </button>
                      </div>
                    )}
                    {caseThreadId && (
                      <div className="input-container">
                        <textarea
                          className="message-input"
                          value={newMessage}
                          onChange={e => setNewMessage(e.target.value)}
                          placeholder="Type your follow-up..."
                          onKeyPress={e => e.key === 'Enter' && !e.shiftKey && (e.preventDefault(), sendMessage())}
                        />
                        <button className="send-button" onClick={sendMessage}>
                          <div className="icon send-icon"></div>
                        </button>
                      </div>
                    )}
                  </div>
                </div>
                {selectedSummary && (
                  <div className="modal">
                    {/* ... modal content */}
                  </div>
                )}
              </div>
              <div className="summaries-section">
                {/* ... summaries content */}
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

export default CasePage;