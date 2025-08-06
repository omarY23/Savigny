import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import './EmailPage.css';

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
  const emailDetailRef = useRef(null);

  useEffect(() => {
    checkAuth();
  }, []);

  const checkAuth = () => {
    axios.get('http://localhost:5000/check-auth', { withCredentials: true })
      .then(response => {
        setIsAuthenticated(response.data.isAuthenticated);
        if (response.data.isAuthenticated) {
          fetchEmails();
        }
      })
      .catch(() => setError('Authentication check failed.'));
  };

  const handleLogin = () => {
    axios.get('http://localhost:5000/login', { withCredentials: true })
      .then(response => {
        window.location.href = response.data.auth_url;
      })
      .catch(() => setError('Failed to initiate login.'));
  };

  const fetchEmails = () => {
    setIsRefreshing(true);
    axios.get('http://localhost:5000/api/emails', { withCredentials: true })
      .then(response => {
        const groupedThreads = (response.data.emails || []).reduce((acc, email) => {
          acc[email.threadId] = acc[email.threadId] || [];
          acc[email.threadId].push(email);
          return acc;
        }, {});
        Object.values(groupedThreads).forEach(thread => thread.sort((a, b) => new Date(b.date) - new Date(a.date)));
        setThreads(groupedThreads);
        setError(null);
      })
      .catch(() => setError('Failed to fetch emails.'))
      .finally(() => setIsRefreshing(false));
  };

    const handleSendEmail = () => {
        const endpoint = newEmail.message_id ? '/api/emails/reply' : '/api/emails';
        axios.post(`http://localhost:5000${endpoint}`, newEmail, { withCredentials: true })
            .then(response => {
                const sentEmail = response.data;
                setThreads(prevThreads => {
                    const newThreads = { ...prevThreads };
                    const threadId = sentEmail.threadId;
                    if (!newThreads[threadId]) {
                        newThreads[threadId] = [];
                    }
                    newThreads[threadId].push(sentEmail);
                    newThreads[threadId].sort((a, b) => new Date(b.date) - new Date(a.date));
                    return newThreads;
                });
                setShowCompose(false);
                setNewEmail({ to: '', subject: '', body: '', cc: '', bcc: '', message_id: '', thread_id: '' });
            })
            .catch(() => setError('Failed to send email.'));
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

  const submitLincolnPrompt = () => {
    axios.post('http://localhost:5000/api/emails/lincoln/preview', {
      thread_id: newEmail.thread_id,
      to: newEmail.to,
      body: lincolnPrompt
    }, { withCredentials: true })
      .then(response => {
        setNewEmail(prev => ({ ...prev, body: response.data.body }));
        setShowLincolnPrompt(false);
        setLincolnPrompt('');
        setShowCompose(true);
      })
      .catch(() => setError('Failed to generate Lincoln preview.'));
  };

    const handleDeleteEmail = (emailId) => {
        axios.delete(`http://localhost:5000/api/emails/${emailId}`, { withCredentials: true })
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
      {!isAuthenticated ? (
        <div className="login-container-bw">
          <button className="login-btn-bw" onClick={handleLogin}>Log in with Google</button>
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
                    {/* ### --- NEW: Display Keywords --- ### */}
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
                {/* ### --- NEW: CC and BCC Fields --- ### */}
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
          {error && <div className="error-message-bw">{error}</div>}
        </>
      )}
    </div>
  );
}

export default EmailPage;