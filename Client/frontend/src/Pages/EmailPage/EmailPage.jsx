import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import './EmailPage.css';

// Utility function to get categories for threads
function getCategories(subject) {
  const lowerSubject = subject?.toLowerCase() || '';
  const categories = [];
  if (lowerSubject.includes('privacy')) categories.push('Privacy');
  if (lowerSubject.includes('healthcare')) categories.push('Healthcare');
  if (lowerSubject.includes('campaign')) categories.push('Marketing');
  if (lowerSubject.includes('product')) categories.push('Product Development');
  if (lowerSubject.includes('support')) categories.push('Customer Support');
  return categories.length ? categories : ['General'];
}

// Simple parser to handle newsletter-style content
function parseEmailBody(body) {
  if (!body) return { sections: [] };

  const sections = [];
  const lines = body.split('\n');
  let currentSection = { type: 'text', content: [] };

  lines.forEach(line => {
    line = line.trim();
    if (line.startsWith('--------------------')) {
      if (currentSection.content.length > 0) {
        sections.push(currentSection);
        currentSection = { type: 'text', content: [] };
      }
    } else if (line.startsWith('##### ')) {
      if (currentSection.content.length > 0) {
        sections.push(currentSection);
      }
      currentSection = { type: 'header', content: line.replace('##### ', '') };
    } else if (line.startsWith('View image: ')) {
      const urlMatch = line.match(/View image: \(([^)]+)\)/);
      const captionMatch = lines[lines.indexOf(line) + 1]?.match(/Caption: (.*)/);
      if (urlMatch && captionMatch) {
        sections.push({
          type: 'image',
          url: urlMatch[1],
          caption: captionMatch[1],
          followLink: lines[lines.indexOf(line) + 2]?.match(/Follow image link: \(([^)]+)\)/)?.[1]
        });
      }
    } else if (line.startsWith('* ')) {
      currentSection.type = 'list';
      currentSection.content.push(line.replace('* ', '').replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>'));
    } else if (line) {
      currentSection.content.push(line.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
        .replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank">$1</a>'));
    }
  });

  if (currentSection.content.length > 0 || currentSection.type === 'header') {
    sections.push(currentSection);
  }

  return { sections };
}

function EmailPage() {
  const [emails, setEmails] = useState([]);
  const [threads, setThreads] = useState({});
  const [expandedThreadId, setExpandedThreadId] = useState(null);
  const [error, setError] = useState(null);
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [showCompose, setShowCompose] = useState(false);
  const [showLincolnPrompt, setShowLincolnPrompt] = useState(false);
  const [lincolnPrompt, setLincolnPrompt] = useState('');
  const [newEmail, setNewEmail] = useState({
    to: '',
    subject: '',
    body: '',
    cc: '',
    bcc: '',
    message_id: '',
    thread_id: '',
    original_body: ''
  });
  const [selectedEmail, setSelectedEmail] = useState(null);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [isSidebarVisible, setIsSidebarVisible] = useState(true);
  const emailDetailRef = useRef(null);

  useEffect(() => {
    checkAuth();
  }, []);

  const checkAuth = () => {
    console.log('Checking authentication...');
    axios.get('http://localhost:5000/check-auth', { withCredentials: true })
      .then(response => {
        console.log('Check auth response:', response.data);
        setIsAuthenticated(response.data.isAuthenticated);
        if (response.data.isAuthenticated) {
          fetchEmails();
        } else {
          setError(response.data.error || 'Not authenticated');
        }
      })
      .catch(err => {
        console.error('Check auth error:', err);
        setError('Authentication check failed: ' + (err.response?.data?.error || err.message));
      });
  };

  const handleLogin = () => {
    axios.get('http://localhost:5000/login', { withCredentials: true })
      .then(response => {
        console.log('Auth URL:', response.data.auth_url);
        window.location.href = response.data.auth_url;
      })
      .catch(err => {
        console.error('Login error:', err);
        setError('Failed to initiate login: ' + (err.response?.data?.error || err.message));
      });
  };

  const fetchEmails = () => {
    console.log('Fetching emails from Gmail and updating database...');
    setIsRefreshing(true);
    axios.get('http://localhost:5000/api/emails', { withCredentials: true })
      .then(response => {
        console.log('Fetch emails response:', response.data);
        if (response.data && Array.isArray(response.data.emails)) {
          const groupedThreads = response.data.emails.reduce((acc, email) => {
            const threadId = email.threadId;
            if (!acc[threadId]) {
              acc[threadId] = [];
            }
            acc[threadId].push(email);
            return acc;
          }, {});
          Object.keys(groupedThreads).forEach(threadId => {
            groupedThreads[threadId].sort((a, b) => new Date(b.date) - new Date(a.date));
          });
          console.log('Setting threads state:', groupedThreads);
          setThreads(groupedThreads);
          setEmails(response.data.emails);
          setError(null);
        } else {
          console.error('Invalid response format:', response.data);
          setError('No emails found or invalid response format');
        }
      })
      .catch(err => {
        console.error('Fetch emails error:', err);
        setError('Failed to fetch emails: ' + (err.response?.data?.error || err.message));
      })
      .finally(() => {
        setIsRefreshing(false);
      });
  };

  const handleSendEmail = () => {
    const endpoint = newEmail.message_id ? '/api/emails/reply' : '/api/emails';
    console.log('Sending email to:', endpoint, newEmail);
    axios.post(`http://localhost:5000${endpoint}`, newEmail, { withCredentials: true })
      .then(response => {
        console.log('Email sent/replied:', response.data);
        setNewEmail({ to: '', subject: '', body: '', cc: '', bcc: '', message_id: '', thread_id: '', original_body: '' });
        setShowCompose(false);
        fetchEmails();
      })
      .catch(err => {
        console.error('Send/reply email error:', err);
        setError('Failed to send/reply email: ' + (err.response?.data?.error || err.message));
      });
  };

  const handleReply = (email) => {
    console.log('Preparing manual reply for email:', email);
    setNewEmail({
      to: email.from || '',
      subject: email.subject.startsWith('Re:') ? email.subject : `Re: ${email.subject}`,
      body: '',
      cc: email.cc && Array.isArray(email.cc) ? email.cc.join(', ') : '',
      bcc: email.bcc && Array.isArray(email.bcc) ? email.bcc.join(', ') : '',
      message_id: email.id,
      thread_id: email.threadId,
      original_body: email.body
    });
    setShowCompose(true);
  };

  const handleLincolnReply = (email) => {
    console.log('Opening Lincoln prompt for email:', email);
    setNewEmail({
      to: email.from || '',
      subject: email.subject.startsWith('Re:') ? email.subject : `Re: ${email.subject}`,
      body: '',
      cc: email.cc && Array.isArray(email.cc) ? email.cc.join(', ') : '',
      bcc: email.bcc && Array.isArray(email.bcc) ? email.bcc.join(', ') : '',
      message_id: email.id,
      thread_id: email.threadId,
      original_body: email.body
    });
    setShowLincolnPrompt(true);
  };

  const submitLincolnPrompt = () => {
    console.log('Submitting Lincoln preview with prompt:', lincolnPrompt);
    axios.post('http://localhost:5000/api/emails/lincoln/preview', {
      thread_id: newEmail.thread_id,
      to: newEmail.to,
      body: lincolnPrompt
    }, { withCredentials: true })
      .then(response => {
        console.log('Lincoln preview response:', response.data);
        setNewEmail(prev => ({
          ...prev,
          body: response.data.body || ''
        }));
        setShowLincolnPrompt(false);
        setLincolnPrompt('');
        setShowCompose(true);
      })
      .catch(err => {
        console.error('Lincoln preview error:', err);
        setError('Failed to generate Lincoln preview: ' + (err.response?.data?.error || err.message));
        setShowLincolnPrompt(false);
        setLincolnPrompt('');
      });
  };

  const handleDeleteEmail = (email_id) => {
    console.log('Deleting email:', email_id);
    axios.delete(`http://localhost:5000/api/emails/${email_id}`, { withCredentials: true })
      .then(response => {
        console.log('Email deleted:', response.data);
        fetchEmails();
        if (selectedEmail && selectedEmail.id === email_id) {
          setSelectedEmail(null);
          const threadId = Object.keys(threads).find(threadId => threads[threadId].some(email => email.id === email_id));
          if (threadId && threads[threadId].length === 1) {
            setExpandedThreadId(null);
          }
        }
      })
      .catch(err => {
        console.error('Delete email error:', err);
        setError('Failed to delete email: ' + (err.response?.data?.error || err.message));
      });
  };

  const handleInputChange = (e) => {
    const { name, value } = e.target;
    setNewEmail(prev => ({ ...prev, [name]: value }));
  };

  const handleLincolnPromptChange = (e) => {
    setLincolnPrompt(e.target.value);
  };

  const handleSelectEmail = (email) => {
    console.log('Selected email:', email);
    setSelectedEmail(email);
    setExpandedThreadId(email.threadId);
    setTimeout(() => {
      const element = document.getElementById(`email-${email.id}`);
      if (element && emailDetailRef.current) {
        element.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
    }, 100);
  };

  const handleSelectThread = (threadId) => {
    console.log('Selected thread:', threadId);
    setExpandedThreadId(threadId);
    setSelectedEmail(threads[threadId]?.[0] || null);
  };

  const handleCloseThread = () => {
    console.log('Closing thread');
    setExpandedThreadId(null);
    setSelectedEmail(null);
  };

  const toggleSidebar = () => {
    setIsSidebarVisible(prev => !prev);
  };

  useEffect(() => {
    if (process.env.NODE_ENV !== 'production') {
      console.log('Emails state updated:', emails);
      console.log('Threads state updated:', threads);
      console.log('Emails count:', emails.length);
      console.log('Threads count:', Object.keys(threads).length);
    }
  }, [emails, threads]);

  useEffect(() => {
    if (process.env.NODE_ENV !== 'production') {
      console.log('Selected email updated:', selectedEmail);
    }
  }, [selectedEmail]);

  return (
    <div className="email-page-2">
      {!isAuthenticated ? (
        <div className="no-email-selected-2">
          <button className="login-btn-2" onClick={handleLogin} aria-label="Log in with Google">Log in with Google</button>
        </div>
      ) : (
        <>
          <div className={`sidebar-2 ${isSidebarVisible ? 'sidebar-visible-2' : 'sidebar-hidden-2'}`}>
            <div className="sidebar-header-2">
              <h1>Inbox</h1>
              <span className="version-tag-2">v1.0</span>
            </div>
            <div className="thread-search-container-2">
              <input
                type="text"
                className="thread-search-bar-2"
                placeholder="Search emails..."
                aria-label="Search emails"
              />
            </div>
            <button className="new-thread-button-2" onClick={() => setShowCompose(true)} aria-label="Compose new email">Compose</button>
            <div className="inbox-label-2">
              <span>Inbox</span>
              <span className="count-2">{Object.keys(threads).length}</span>
            </div>
            <div className="threads-section-2">
              {Object.keys(threads).length === 0 ? (
                <div className="sidebar-no-threads-2">No emails to display</div>
              ) : (
                Object.keys(threads).map(threadId => {
                  const threadEmails = threads[threadId];
                  const latestEmail = threadEmails[0];
                  return (
                    <div key={threadId} className="thread-card-2">
                      <div className="thread-categories-2">
                        {getCategories(latestEmail.subject).map((cat, index) => (
                          <span key={index} className="category-tag-2">{cat}</span>
                        ))}
                      </div>
                      <div
                        className={`thread-link-2 ${expandedThreadId === threadId ? 'active' : ''}`}
                        onClick={() => handleSelectThread(threadId)}
                        role="button"
                        tabIndex={0}
                        onKeyPress={(e) => e.key === 'Enter' && handleSelectThread(threadId)}
                        aria-label={`Thread: ${latestEmail.subject || 'No Subject'} from ${latestEmail.from || 'Unknown Sender'}`}
                      >
                        <div className="thread-content-2">
                          <div className="thread-title-2">{latestEmail.subject || 'No Subject'}</div>
                          <div className="thread-header-2">
                            <div className="thread-sender-2">{latestEmail.from || 'Unknown Sender'}</div>
                            <span className="thread-timestamp-2">{new Date(latestEmail.date).toLocaleString()}</span>
                          </div>
                          <div className="thread-count-2">({threadEmails.length} messages)</div>
                        </div>
                      </div>
                      {expandedThreadId === threadId && (
                        <div className="thread-emails-2">
                          {threadEmails.map(email => (
                            <div
                              key={email.id}
                              className={`thread-link-2 thread-email-2 ${selectedEmail && selectedEmail.id === email.id ? 'active' : ''}`}
                              onClick={() => handleSelectEmail(email)}
                              role="button"
                              tabIndex={0}
                              onKeyPress={(e) => e.key === 'Enter' && handleSelectEmail(email)}
                              aria-label={`Email: ${email.subject || 'No Subject'} from ${email.from || 'Unknown Sender'}`}
                            >
                              <div className="thread-content-2">
                                <div className="thread-sender-2">{email.from || 'Unknown Sender'}</div>
                                <div className="thread-title-2">{email.subject || 'No Subject'}</div>
                                <div className="thread-timestamp-2">{new Date(email.date).toLocaleString()}</div>
                              </div>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  );
                })
              )}
            </div>
          </div>
          <div className="nav-icons-container-2">
            <div className="nav-icons-2">
              <div className="icon-item-2" title="Toggle Sidebar">
                <button
                  className="icon-2 toggle-icon-2"
                  onClick={toggleSidebar}
                  aria-label={isSidebarVisible ? 'Hide sidebar' : 'Show sidebar'}
                  style={{ backgroundImage: `url(/toggle-icon.png)` }}
                ></button>
              </div>
              <div className="icon-item-2" title="Refresh">
                <button
                  className={`icon-2 refresh-icon-2 ${isRefreshing ? 'refreshing' : ''}`}
                  onClick={fetchEmails}
                  disabled={isRefreshing}
                  aria-label="Refresh emails"
                  style={{ backgroundImage: 'url(/refresh-icon.png)' }}
                ></button>
              </div>
              <div className="icon-item-2" title="Delete">
                <button
                  className="icon-2"
                  onClick={() => selectedEmail && handleDeleteEmail(selectedEmail.id)}
                  disabled={!selectedEmail}
                  aria-label="Delete selected email"
                  style={{ backgroundImage: 'url(/delete-icon.png)' }}
                ></button>
              </div>
            </div>
          </div>
          <div className="main-content-2">
            <div className="email-detail-2" ref={emailDetailRef}>
              {expandedThreadId && threads[expandedThreadId] ? (
                <>
                  <div className="email-header-2">
                    <h2>{threads[expandedThreadId][0].subject || 'No Subject'}</h2>
                    <button className="close-btn-2" onClick={handleCloseThread} aria-label="Close thread">×</button>
                  </div>
                  <div className="thread-messages-2">
                    {threads[expandedThreadId]
                      .slice()
                      .sort((a, b) => new Date(a.date) - new Date(b.date))
                      .map(email => (
                        <div
                          key={email.id}
                          id={`email-${email.id}`}
                          className={`thread-message-2 ${selectedEmail && selectedEmail.id === email.id ? 'active' : ''}`}
                        >
                          <div className="sender-info-2">
                            <div className="avatar-2">{email.from?.[0]?.toUpperCase() || '?'}</div>
                            <div className="sender-details-2">
                              <div className="sender-name-2">{email.from || 'Unknown Sender'}</div>
                              <div className="sender-email-2">To: {email.to || 'Unknown Recipient'}</div>
                              <div className="email-date-2">{new Date(email.date).toLocaleString()}</div>
                            </div>
                          </div>
                          <div className="email-body-2">
                            {parseEmailBody(email.body).sections.map((section, index) => {
                              if (section.type === 'header') {
                                return <h3 key={index} className="email-section-header-2">{section.content}</h3>;
                              } else if (section.type === 'image') {
                                return (
                                  <div key={index} className="email-image-container-2">
                                    <img src={section.url} alt={section.caption} className="email-image-2" />
                                    <p className="email-image-caption-2">{section.caption}</p>
                                    {section.followLink && (
                                      <a href={section.followLink} target="_blank" rel="noopener noreferrer" className="email-image-link-2">
                                        Follow link
                                      </a>
                                    )}
                                  </div>
                                );
                              } else if (section.type === 'list') {
                                return (
                                  <ul key={index} className="email-list-2">
                                    {section.content.map((item, i) => (
                                      <li key={i} dangerouslySetInnerHTML={{ __html: item }} />
                                    ))}
                                  </ul>
                                );
                              } else {
                                return (
                                  <p key={index} className="email-text-2" dangerouslySetInnerHTML={{ __html: section.content.join('<br />') }} />
                                );
                              }
                            })}
                          </div>
                        </div>
                      ))}
                  </div>
                  <div className="reply-container-2">
                    <button className="reply-btn-2" onClick={() => handleReply(threads[expandedThreadId][0])} aria-label="Reply to email">Reply</button>
                    <button className="reply-lincoln-btn-2" onClick={() => handleLincolnReply(threads[expandedThreadId][0])} aria-label="Reply with Lincoln">
                      Reply with Lincoln
                    </button>
                  </div>
                </>
              ) : (
                <div className="no-email-selected-2">No email selected</div>
              )}
            </div>
          </div>
          {showCompose && (
            <div className="dialog-overlay-2">
              <div className="compose-dialog-2">
                <div className="compose-header-2">
                  <h2>{newEmail.message_id ? 'Reply to Email' : 'New Email'}</h2>
                  <button className="close-btn-2" onClick={() => setShowCompose(false)} aria-label="Close compose dialog">×</button>
                </div>
                <div className="compose-body-2">
                  <div className="compose-field-2">
                    <input
                      type="text"
                      name="to"
                      value={newEmail.to}
                      onChange={handleInputChange}
                      placeholder="To"
                      aria-label="Recipient email address"
                    />
                  </div>
                  <div className="compose-field-2">
                    <input
                      type="text"
                      name="cc"
                      value={newEmail.cc}
                      onChange={handleInputChange}
                      placeholder="CC (comma-separated)"
                      aria-label="CC email addresses"
                    />
                  </div>
                  <div className="compose-field-2">
                    <input
                      type="text"
                      name="bcc"
                      value={newEmail.bcc}
                      onChange={handleInputChange}
                      placeholder="BCC (comma-separated)"
                      aria-label="BCC email addresses"
                    />
                  </div>
                  <div className="compose-field-2">
                    <input
                      type="text"
                      name="subject"
                      value={newEmail.subject}
                      onChange={handleInputChange}
                      placeholder="Subject"
                      aria-label="Email subject"
                    />
                  </div>
                  <div className="compose-field-2">
                    <textarea
                      name="body"
                      value={newEmail.body}
                      onChange={handleInputChange}
                      placeholder="Body"
                      rows="5"
                      aria-label="Email body"
                    />
                  </div>
                </div>
                <div className="compose-actions-2">
                  <button className="cancel-btn-2" onClick={() => setShowCompose(false)} aria-label="Cancel email composition">Cancel</button>
                  <button className="send-btn-2" onClick={handleSendEmail} aria-label={newEmail.message_id ? 'Send reply' : 'Send email'}>
                    {newEmail.message_id ? 'Send Reply' : 'Send'}
                  </button>
                </div>
              </div>
            </div>
          )}
          {showLincolnPrompt && (
            <div className="dialog-overlay-2">
              <div className="lincoln-prompt-dialog-2">
                <div className="compose-header-2">
                  <h2>Lincoln Reply Prompt</h2>
                  <button className="close-btn-2" onClick={() => setShowLincolnPrompt(false)} aria-label="Close Lincoln prompt dialog">×</button>
                </div>
                <div className="compose-body-2">
                  <div className="compose-field-2">
                    <textarea
                      value={lincolnPrompt}
                      onChange={handleLincolnPromptChange}
                      placeholder="Enter additional instructions for Lincoln (optional)"
                      rows="3"
                      aria-label="Instructions for Lincoln reply"
                    />
                  </div>
                </div>
                <div className="compose-actions-2">
                  <button className="cancel-btn-2" onClick={() => setShowLincolnPrompt(false)} aria-label="Cancel Lincoln prompt">Cancel</button>
                  <button className="send-btn-2" onClick={submitLincolnPrompt} aria-label="Generate reply with Lincoln">Generate Reply</button>
                </div>
              </div>
            </div>
          )}
          {error && <div className="error-message-2">{error}</div>}
          {isRefreshing && <div className="refresh-notification-2">Refreshing emails...</div>}
        </>
      )}
    </div>
  );
}

export default EmailPage;