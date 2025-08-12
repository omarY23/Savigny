import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import './EmailPage.css';

// --- Create a configured axios instance ---
// This instance will be used for all API calls that require JWT authentication.
const apiClient = axios.create({
  baseURL: 'https://api.lincolnai.in', // Your backend URL
  withCredentials: true
});

// Use an interceptor to automatically add the JWT token to every request header.
apiClient.interceptors.request.use(config => {
  // --- IMPROVEMENT: Use a consistent token key across your app ---
  // Make sure this key ('jwt_token') matches what you use in ChatPage.jsx and your login logic.
  const token = localStorage.getItem('jwt_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
}, error => {
  return Promise.reject(error);
});

// --- Helper Functions and Components ---

function linkify(text) {
  if (!text) return '';
  let linkedText = text.replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer" class="email-body-link-bw">$1</a>');
  const urlRegex = /(\b(https?|ftp|file):\/\/[-A-Z0-9+&@#\/%?=~_|!:,.;]*[-A-Z0-9+&@#\/%=~_|])|(\bwww\.[-A-Z0-9+&@#\/%?=~_|!:,.;]*[-A-Z0-9+&@#\/%=~_|])/ig;
  linkedText = linkedText.replace(urlRegex, (url) => {
    if (linkedText.includes(`>${url}<`)) return url;
    let fullUrl = url;
    if (!fullUrl.match(/^https?:\/\//i)) {
        fullUrl = 'https://' + fullUrl;
    }
    return `<a href="${fullUrl}" target="_blank" rel="noopener noreferrer" class="email-body-link-bw">${url}</a>`;
  });
  return linkedText;
}

// Define loader styles once outside the component to avoid re-creation on re-renders.
const loaderStyle = `
  .loading-overlay-bw {
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    bottom: 0;
    background-color: rgba(255, 255, 255, 0.95);
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    z-index: 1000;
    color: #333;
    font-size: 1.2rem;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
  }
  .loading-spinner-bw {
    border: 5px solid #f3f3f3;
    border-top: 5px solid #555;
    border-radius: 50%;
    width: 50px;
    height: 50px;
    animation: spin 1s linear infinite;
    margin-bottom: 20px;
  }
  @keyframes spin {
    0% { transform: rotate(0deg); }
    100% { transform: rotate(360deg); }
  }
`;

function EmailPage() {
  const [threads, setThreads] = useState({});
  const [expandedThreadId, setExpandedThreadId] = useState(null);
  const [error, setError] = useState(null);
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [showCompose, setShowCompose] = useState(false);
  const [showLincolnPrompt, setShowLincolnPrompt] = useState(false);
  const [lincolnPrompt, setLincolnPrompt] = useState('');
  const [newEmail, setNewEmail] = useState({ to: '', subject: '', body: '', cc: '', bcc: '', message_id: '', thread_id: '' });
  const [selectedEmail, setSelectedEmail] = useState(null);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [isSidebarVisible, setIsSidebarVisible] = useState(true);
  const [isLoading, setIsLoading] = useState(true); // For initial page load and login
  const emailDetailRef = useRef(null);
  const pollingRef = useRef(null); // Ref to hold the polling timer

  useEffect(() => {
    checkAuthAndFetchEmails();
    // Cleanup polling on component unmount
    return () => {
      if (pollingRef.current) {
        clearTimeout(pollingRef.current);
      }
    };
  }, []);

  const checkAuthAndFetchEmails = () => {
    fetchEmails();
  };

  const handleLogin = () => {
    setIsLoading(true); // Show full-page loader when initiating login
    axios.get('https://api.lincolnai.in/google-login', { withCredentials: true })
      .then(response => {
        window.location.href = response.data.auth_url;
      })
      .catch(() => {
        setError('Failed to initiate login.');
        setIsLoading(false); // Hide loader on error
      });
  };

  // --- NEW: Polling function to check task status ---
  const pollTaskStatus = (statusUrl, isInitialLoad) => {
    apiClient.get(statusUrl)
      .then(response => {
        const { state, result } = response.data;
        if (state === 'SUCCESS') {
          // Task succeeded, process the emails
          const emailList = result.emails || [];
          const groupedThreads = emailList.reduce((acc, email) => {
            acc[email.threadId] = acc[email.threadId] || [];
            acc[email.threadId].push(email);
            return acc;
          }, {});
          Object.values(groupedThreads).forEach(thread => thread.sort((a, b) => new Date(b.date) - new Date(a.date)));
          setThreads(groupedThreads);
          setIsAuthenticated(true); // Ensure authenticated state is set
          setError(null);
          // Hide loaders
          if (isInitialLoad) setIsLoading(false);
          setIsRefreshing(false);
        } else if (state === 'FAILURE') {
          // Task failed, show an error
          setError('Failed to fetch emails from the background task.');
          if (isInitialLoad) setIsLoading(false);
          setIsRefreshing(false);
        } else {
          // Task is still pending, poll again after a delay
          pollingRef.current = setTimeout(() => pollTaskStatus(statusUrl, isInitialLoad), 3000); // Poll every 3 seconds
        }
      })
      .catch(() => {
        setError('Error checking task status.');
        if (isInitialLoad) setIsLoading(false);
        setIsRefreshing(false);
      });
  };


  // --- MODIFIED: fetchEmails to handle the new async flow ---
  const fetchEmails = () => {
    // If it's the first time loading, show the full-page loader
    const isInitialLoad = !isAuthenticated && Object.keys(threads).length === 0;
    if (isInitialLoad) {
      setIsLoading(true);
    } else {
      setIsRefreshing(true);
    }

    apiClient.get('/api/emails')
      .then(response => {
        // A 202 status code means the task was accepted
        if (response.status === 202 && response.data.status_url) {
          // Start polling for the result
          pollTaskStatus(response.data.status_url, isInitialLoad);
        } else {
          // Fallback for unexpected successful responses
          setError('Received an unexpected response from the server.');
          if (isInitialLoad) setIsLoading(false);
          setIsRefreshing(false);
        }
      })
      .catch((err) => {
        if (err.response && err.response.status === 401) {
            setError('Google authentication required. Please log in.');
            setIsAuthenticated(false);
        } else {
            setError('Failed to fetch emails.');
        }
        // Ensure loaders are turned off on error
        if (isInitialLoad) setIsLoading(false);
        setIsRefreshing(false);
      });
  };

  // --- MODIFIED: handleSendEmail to refetch after sending ---
  const handleSendEmail = () => {
      const endpoint = newEmail.message_id ? '/api/emails/reply' : '/api/emails';
      setIsRefreshing(true); // Show a loading indicator
      apiClient.post(endpoint, newEmail)
          .then(() => {
              setShowCompose(false);
              setNewEmail({ to: '', subject: '', body: '', cc: '', bcc: '', message_id: '', thread_id: '' });
              // Refetch emails to see the newly sent one
              setTimeout(fetchEmails, 1000); // Brief delay to allow Gmail to process
          })
          .catch(() => {
            setError('Failed to send email.');
            setIsRefreshing(false);
          });
  };

  const handleReply = (email) => {
    setNewEmail({
      to: email.from,
      subject: email.subject.startsWith('Re:') ? email.subject : `Re: ${email.subject}`,
      body: '',
      cc: '',
      bcc: '',
      message_id: email.id,
      thread_id: email.threadId
    });
    setShowCompose(true);
  };
    
  const handleLincolnReply = (email) => {
    setNewEmail({
        to: email.from,
        subject: email.subject.startsWith('Re:') ? email.subject : `Re: ${email.subject}`,
        body: '',
        cc: '',
        bcc: '',
        message_id: email.id,
        thread_id: email.threadId,
    });
    setShowLincolnPrompt(true);
  };

  // --- MODIFIED: submitLincolnPrompt to handle polling ---
  const submitLincolnPrompt = () => {
    setIsRefreshing(true); // Use refresh state to show loading
    setShowLincolnPrompt(false);

    apiClient.post('/api/emails/lincoln/preview', {
      thread_id: newEmail.thread_id,
      to: newEmail.to,
      body: lincolnPrompt
    })
    .then(response => {
      if (response.status === 202 && response.data.status_url) {
        // Poll for the AI-generated reply
        const pollAiReply = (statusUrl) => {
          apiClient.get(statusUrl).then(res => {
            if (res.data.state === 'SUCCESS') {
              setNewEmail(prev => ({ ...prev, body: res.data.result.body }));
              setLincolnPrompt('');
              setShowCompose(true);
              setIsRefreshing(false);
            } else if (res.data.state === 'FAILURE') {
              setError('Failed to generate Lincoln preview.');
              setIsRefreshing(false);
            } else {
              // If still pending, poll again
              pollingRef.current = setTimeout(() => pollAiReply(statusUrl), 2000);
            }
          }).catch(() => {
            setError('Error fetching AI reply.');
            setIsRefreshing(false);
          });
        };
        pollAiReply(response.data.status_url);
      }
    })
    .catch(() => {
      setError('Failed to start AI preview task.');
      setIsRefreshing(false);
    });
  };

  const handleDeleteEmail = (emailId) => {
    apiClient.delete(`/api/emails/${emailId}`)
      .then(() => {
        fetchEmails(); 
        setSelectedEmail(null);
      })
      .catch(() => setError('Failed to delete email.'));
  };

  const handleInputChange = (e) => setNewEmail({ ...newEmail, [e.target.name]: e.target.value });
  const handleLincolnPromptChange = (e) => setLincolnPrompt(e.target.value);

  const handleSelectEmail = (email) => {
    setSelectedEmail(email);
    setExpandedThreadId(email.threadId);
    emailDetailRef.current?.scrollTo({ top: 0, behavior: 'smooth' });
  };
    
  const toggleSidebar = () => setIsSidebarVisible(!isSidebarVisible);

  return (
    <div className="email-page-bw">
      <style>{loaderStyle}</style>
      {isLoading ? (
        <div className="loading-overlay-bw">
          <div className="loading-spinner-bw"></div>
          <p>Loading emails...</p>
        </div>
      ) : !isAuthenticated ? (
        <div className="login-container-bw">
          <h3>Connect to Gmail</h3>
          <p>To view and manage your emails, please connect your Google account.</p>
          <button className="login-btn-bw" onClick={handleLogin}>Log in with Google</button>
          {error && <div className="error-message-bw" style={{marginTop: '1rem'}}>{error}</div>}
        </div>
      ) : (
        <>
          <div className={`sidebar-bw ${isSidebarVisible ? '' : 'hidden'}`}>
            <div className="sidebar-header-bw">
              <h2>Inbox</h2>
              <button onClick={fetchEmails} disabled={isRefreshing} className="refresh-btn-bw">
                {isRefreshing ? '...' : 'Refresh'}
              </button>
            </div>
            <button className="compose-btn-bw" onClick={() => setShowCompose(true)}>Compose</button>
            <div className="threads-section-bw">
              {Object.keys(threads).map(threadId => {
                const latestEmail = threads[threadId][0];
                return (
                  <div key={threadId} className={`thread-card-bw ${expandedThreadId === threadId ? 'active' : ''}`} onClick={() => handleSelectEmail(latestEmail)}>
                    <div className="thread-sender-bw">{latestEmail.from}</div>
                    <div className="thread-subject-bw">{latestEmail.subject}</div>
                    {latestEmail.keywords && latestEmail.keywords.length > 0 && (
                      <div className="keywords-container-bw">
                        {latestEmail.keywords.map(kw => <span key={kw} className="keyword-tag-bw">{kw}</span>)}
                      </div>
                    )}
                    <div className="thread-date-bw">{new Date(latestEmail.date).toLocaleDateString()}</div>
                  </div>
                );
              })}
            </div>
          </div>
          <div className="main-content-bw">
            <button className="toggle-sidebar-btn-bw" onClick={toggleSidebar}>{isSidebarVisible ? '<' : '>'}</button>
            <div className="email-detail-bw" ref={emailDetailRef}>
              {selectedEmail ? (
                <>
                  <div className="email-header-bw">
                    <h3>{selectedEmail.subject}</h3>
                    <div className="email-actions-bw">
                        <button onClick={() => handleReply(selectedEmail)}>Reply</button>
                        <button onClick={() => handleLincolnReply(selectedEmail)}>Reply with AI</button>
                        <button onClick={() => handleDeleteEmail(selectedEmail.id)}>Delete</button>
                    </div>
                  </div>
                  {threads[selectedEmail.threadId].map(email => (
                    <div key={email.id} className="email-message-bw">
                      <div className="email-message-header-bw">
                        <strong>From:</strong> {email.from} <br />
                        <strong>To:</strong> {email.to} <br />
                        <strong>Date:</strong> {new Date(email.date).toLocaleString()}
                      </div>
                      <div className="email-body-bw">
                        <pre dangerouslySetInnerHTML={{ __html: linkify(email.body) }} />
                      </div>
                    </div>
                  ))}
                </>
              ) : (
                <div className="no-email-selected-bw">Select an email to read.</div>
              )}
            </div>
          </div>
          {showCompose && (
            <div className="dialog-overlay-bw">
              <div className="compose-dialog-bw">
                <h3>{newEmail.message_id ? 'Reply' : 'New Email'}</h3>
                <input type="text" name="to" value={newEmail.to} onChange={handleInputChange} placeholder="To" />
                <input type="text" name="cc" value={newEmail.cc} onChange={handleInputChange} placeholder="Cc" />
                <input type="text" name="bcc" value={newEmail.bcc} onChange={handleInputChange} placeholder="Bcc" />
                <input type="text" name="subject" value={newEmail.subject} onChange={handleInputChange} placeholder="Subject" />
                <textarea name="body" value={newEmail.body} onChange={handleInputChange} placeholder="Your message..."></textarea>
                <div className="compose-actions-bw">
                  <button onClick={() => setShowCompose(false)}>Cancel</button>
                  <button onClick={handleSendEmail}>Send</button>
                </div>
              </div>
            </div>
          )}
          {showLincolnPrompt && (
            <div className="dialog-overlay-bw">
              <div className="compose-dialog-bw">
                <h3>AI Reply Assistant</h3>
                <textarea value={lincolnPrompt} onChange={handleLincolnPromptChange} placeholder="Give AI instructions (e.g., 'keep it formal')..."></textarea>
                <div className="compose-actions-bw">
                  <button onClick={() => setShowLincolnPrompt(false)}>Cancel</button>
                  <button onClick={submitLincolnPrompt}>Generate & Open Editor</button>
                </div>
              </div>
            </div>
          )}
          {error && !isAuthenticated && <div className="error-message-bw">{error}</div>}
        </>
      )}  
    </div>
  );
}

export default EmailPage;