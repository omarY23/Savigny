import React, { useState, useRef, useEffect, Component } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import '../ContractHistoryPage/ContractHistoryPage.css';
import './ContractPage.css';
import ContentIcon from "../../assets/content.png";
import Down from "../../assets/down.png";
import Send from "../../assets/send.png";
import Attach from "../../assets/attach.png";
import Up from "../../assets/up1.png";
import Up1 from "../../assets/up.png";
import Open from "../../assets/open.png";
import Doc from "../../assets/docs.png";
import  config  from './../../../config';
import { height } from '@mui/system';
import logo from './../../assets/LOGO_BG_REMOVE.png';

// Error Boundary Component (no changes)
class ErrorBoundary extends Component {
  state = { hasError: false, error: null };

  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }

  componentDidCatch(error, errorInfo) {
    console.error('Error caught by ErrorBoundary:', error, errorInfo);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div style={{ padding: '20px', color: 'red' }}>
          <h3>Something went wrong.</h3>
          <p>{this.state.error?.toString()}</p>
          <button onClick={() => this.setState({ hasError: false, error: null })}>
            Try Again
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

// MODIFIED: Updated ProcessingOverlay to be a full-screen loader
const ProcessingOverlay = ({ loading, steps }) => {
  if (!loading) return null;

  const containerStyle = {
    position: 'fixed',
    top: 0,
    left: 0,
    width: '100vw',
    height: '100vh',
    background: '#ffffff', // Solid white background
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    justifyContent: 'center',
    zIndex: 1000,
  };

  const contentStyle = {
    textAlign: 'center',
    width: '100%',
    maxWidth: '500px',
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
        <img src={logo} style={{height: '40%' , width: '40%'}} alt="" />
        <p style={{ fontSize: '1rem', color: '#666', marginTop: '0.5rem' }}>
          Processing.....
        </p>
        <div style={stepsContainerStyle}>
          {(steps.length > 0 ? steps : [{ text: 'Initializing...', status: 'running' }]).map((step, index) => (
            <div key={index} style={getStepStyle(step.status)}>
              <span>{step.text}</span>
              <div style={{ marginLeft: '20px' }}>
                {step.status === 'running' && <div className="spinner-contract"></div>}
                {step.status === 'completed' && <span style={{ color: '#10b981', fontSize: '20px' }}>✓</span>}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};


const ContractPage = () => {
  const [docType, setDocType] = useState('');
  const [initialDetails, setInitialDetails] = useState('');
  const [referenceFile, setReferenceFile] = useState(null);
  const [drafts, setDrafts] = useState([]);
  const [details, setDetails] = useState({});
  const [companyName, setCompanyName] = useState('');
  const [contractThreadId, setContractThreadId] = useState(null);
  const [editIndex, setEditIndex] = useState(null);
  const [editChanges, setEditChanges] = useState('');
  const [globalChanges, setGlobalChanges] = useState('');
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [sectionTitles, setSectionTitles] = useState([]);
  const [contractThreads, setContractThreads] = useState([]);
  const sectionRefs = useRef({});
  const draftsContainerRef = useRef(null);
  const textareaRef = useRef(null);
  const promptBoxRef = useRef(null);
  const [isScrolledToBottom, setIsScrolledToBottom] = useState(false);
  const navigate = useNavigate();
  const { id: routeThreadId } = useParams();

  // State for async handling
  const [taskId, setTaskId] = useState(null);
  const [progressSteps, setProgressSteps] = useState([]);

  // Fetch contract threads
  useEffect(() => {
    const fetchContractThreads = async () => {
      try {
        const response = await fetch(`${config.backendUrl}/get_contract_threads`);
        const data = await response.json();
        if (response.ok) {
          setContractThreads(data.threads || []);
        } else {
          setError(`Error fetching contract threads: ${data.error}`);
        }
      } catch (err) {
        setError(`Network error: ${err.message}`);
      }
    };
    fetchContractThreads();
  }, []);

  // Effect to fetch history if ID is in URL
  useEffect(() => {
    if (routeThreadId) {
      fetchContractHistory(routeThreadId);
    }
  }, [routeThreadId]);

  // Update section titles when drafts change
  useEffect(() => {
    if (drafts.length > 0) {
      const latestDraft = drafts[drafts.length - 1];
      if (latestDraft && latestDraft.sections) {
        const titles = latestDraft.sections.map((sec) => sec.section);
        setSectionTitles(titles);
      }
    }
  }, [drafts]);

  // Scroll handling
  useEffect(() => {
    const checkRefAndAttachScroll = () => {
      const container = draftsContainerRef.current;
      if (!container) {
        setTimeout(checkRefAndAttachScroll, 100);
        return;
      }

      const handleScroll = () => {
        const { scrollTop, scrollHeight, clientHeight } = container;
        const isAtBottom = scrollTop + clientHeight >= scrollHeight - 1;
        setIsScrolledToBottom(isAtBottom);
      };

      container.addEventListener('scroll', handleScroll);
      handleScroll();
      return () => container.removeEventListener('scroll', handleScroll);
    };
    checkRefAndAttachScroll();
  }, []);

  // Textarea adjustment
  useEffect(() => {
    if (textareaRef.current) {
      adjustRows(textareaRef.current);
    }
  }, [initialDetails]);

  // Polling effect for task status
  useEffect(() => {
    if (!taskId) return;

    const pollTaskStatus = async () => {
      try {
        const response = await fetch(`${config.backendUrl}/contracts/task_status/${taskId}`);
        const data = await response.json();

        if (data.state === 'PROGRESS' && data.details?.status) {
          const newStepText = data.details.status;
          setProgressSteps(prevSteps => {
            if (prevSteps.length > 0 && prevSteps[prevSteps.length - 1].text === newStepText) {
              return prevSteps;
            }
            const updatedSteps = prevSteps.map(step =>
              ({ ...step, status: 'completed' })
            );
            return [...updatedSteps, { text: newStepText, status: 'running' }];
          });
        } else if (data.state === 'SUCCESS') {
          clearInterval(intervalId);
          setProgressSteps(prevSteps => prevSteps.map(step => ({ ...step, status: 'completed' })));
          
          setTimeout(() => {
            setLoading(false);
            setTaskId(null);
            const result = data.result;
            if (result.status === 'SUCCESS') {
              fetchContractHistory(result.contract_thread_id || contractThreadId);
              if (result.contract_thread_id) {
                navigate(`/contract/${result.contract_thread_id}`);
              }
            } else {
              setError(result.message || 'Task completed but with an error.');
            }
          }, 1000);
          
        } else if (data.state === 'FAILURE') {
          clearInterval(intervalId);
          setLoading(false);
          setTaskId(null);
          setError(`Task failed: ${data.details || 'Unknown error'}`);
        }
      } catch (err) {
        clearInterval(intervalId);
        setLoading(false);
        setTaskId(null);
        setError(`Network error while polling: ${err.message}`);
      }
    };

    const intervalId = setInterval(pollTaskStatus, 3000);
    return () => clearInterval(intervalId);
  }, [taskId, contractThreadId, navigate]);

  const handleGenerate = async (e) => {
    e.preventDefault();
    setLoading(true);
    setProgressSteps([{ text: 'Uploading reference document...', status: 'running' }]);
    setDrafts([]);
    setMessage('');
    setError('');
    setContractThreadId(null);
    setSectionTitles([]);

    const formData = new FormData();
    formData.append('doc_type', docType);
    formData.append('initial_details', initialDetails);
    if (referenceFile) {
      formData.append('reference_contract', referenceFile);
    }

    try {
      const response = await fetch(`${config.backendUrl}/lincoln_contract`, {
        method: 'POST',
        body: formData,
      });

      const data = await response.json();
      if (response.status === 202) {
        setProgressSteps([
            { text: 'Uploading reference document...', status: 'completed' },
            { text: 'Analyzing document...', status: 'running' }
        ]);
        setTaskId(data.task_id);
      } else {
        setError(`Error: ${data.error || 'Failed to start generation task.'}`);
        setLoading(false);
      }
    } catch (err) {
      setError(`Network error: ${err.message}`);
      setLoading(false);
    }
  };
  
  const handleFileChange = (e) => {
    const file = e.target.files[0];
    if (file && file.type === 'application/pdf') {
      setReferenceFile(file);
      setError('');
    } else {
      setError('Please upload a valid PDF file.');
      setReferenceFile(null);
    }
  };

  const fetchContractHistory = async (threadId) => {
    setLoading(true);
    setError('');
    try {
      const response = await fetch(`${config.backendUrl}/get_contract_history/${threadId}`);
      if (!response.ok) {
        throw new Error(`HTTP error! Status: ${response.status}`);
      }
      const data = await response.json();
      setDrafts(data.drafts || []);
      setDetails(data.details || {});
      setDocType(data.doc_type || 'Unknown Document Type');
      setCompanyName(data.company_name || '');
      setContractThreadId(data.contract_thread_id);
      setInitialDetails(data.prompt || '');
    } catch (error) {
      console.error('Error fetching contract history:', error.message);
      setError('Failed to fetch contract history. Ensure the server is running and try again.');
      setDrafts([]);
      setSectionTitles([]);
    } finally {
      setLoading(false);
    }
  };

  const handleEditSection = async (draftIndex, sectionIndex) => {
    setLoading(true);
    setError('');
    setProgressSteps([{ text: 'Applying section edits...', status: 'running' }]);

    const draft = drafts[draftIndex];
    const sections = draft?.sections;

    const payload = {
      index: sectionIndex,
      sections,
      details,
      doc_type: docType,
      company_name: companyName,
      contract_thread_id: contractThreadId,
      changes: editChanges || 'none',
    };

    try {
      const response = await fetch(`${config.backendUrl}/lincoln_contract/edit_section`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const data = await response.json();
      if (response.status === 202) {
        setTaskId(data.task_id);
        setEditIndex(null);
        setEditChanges('');
      } else {
        setError(`Error: ${data.error}`);
        setLoading(false);
      }
    } catch (err) {
      setError(`Network error: ${err.message}`);
      setLoading(false);
    }
  };

  const handleEditWhole = async () => {
    setLoading(true);
    setError('');
    setProgressSteps([{ text: 'Applying global contract edits...', status: 'running' }]);

    const latestDraft = drafts[drafts.length - 1];
    const sectionsToEdit = latestDraft?.sections;

    try {
      const response = await fetch(`${config.backendUrl}/lincoln_contract/edit_whole`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          sections: sectionsToEdit,
          details,
          doc_type: docType,
          company_name: companyName,
          contractThreadId: contractThreadId,
          global_changes: globalChanges || 'none',
        }),
      });

      const data = await response.json();
      if (response.status === 202) {
        setTaskId(data.task_id);
        setGlobalChanges('');
      } else {
        setError(`Error: ${data.error}`);
        setLoading(false);
      }
    } catch (err) {
      setError(`Network error: ${err.message}`);
      setLoading(false);
    }
  };

  const adjustRows = (textarea) => {
    textarea.rows = 2;
    const lineHeight = parseInt(window.getComputedStyle(textarea).lineHeight, 10) || 20;
    const minRows = 2;
    const maxRows = 10;
    const contentHeight = textarea.scrollHeight;
    const currentRows = Math.floor(contentHeight / lineHeight);

    if (currentRows > minRows && currentRows <= maxRows) {
      textarea.rows = currentRows;
    } else if (currentRows > maxRows) {
      textarea.rows = maxRows;
    }
  };

  const scrollToSection = (sectionTitle, index) => {
    const latestDraftIndex = drafts.length - 1;
    const key = `${latestDraftIndex}-${sectionTitle}`;
    const sectionRef = sectionRefs.current[key];
    if (sectionRef) {
      sectionRef.scrollIntoView({ behavior: 'smooth', block: 'start' });
      const container = draftsContainerRef.current;
      if (container) {
        const sectionTop = sectionRef.getBoundingClientRect().top;
        const containerTop = container.getBoundingClientRect().top;
        const offset = sectionTop - containerTop + container.scrollTop;
        container.scrollTo({
          top: offset,
          behavior: 'smooth',
        });
      }
      console.log(`Scrolled to section: ${sectionTitle}`);
    } else {
      console.warn(`Section ref not found for: ${sectionTitle}`);
    }
    setEditIndex(`${latestDraftIndex}-${index}`);
  };

  const scrollToBottom = () => {
    if (draftsContainerRef.current) {
      draftsContainerRef.current.scrollTo({
        top: draftsContainerRef.current.scrollHeight,
        behavior: 'smooth',
      });
    }
  };

  const truncatePrompt = (text) => {
    if (!text) return '';
    const words = text.split(' ');
    return words.length > 20 ? words.slice(0, 20).join(' ') + '...' : text;
  };

  return (
    <ErrorBoundary>
      <div className="app-container" style={{ display: 'flex', flexDirection: 'column' }}>
        <div className='workspace-header-contract'>
          <p className='workspace-text'>omar's workspace</p>
        </div>
        <div style={{ display: 'flex' }}>
          {/* Previous Contracts Sidebar */}
          <div className="section-list" style={{ flex: '1.5', top: '20px', alignSelf: 'flex-start' }}>
            <h3>Previous Contracts</h3>
            <ul style={{ listStyle: 'none', padding: '0 0 0 20px' }}>
              {contractThreads.length > 0 ? (
                contractThreads.map((thread) => (
                  <li key={thread.id} style={{ margin: '10px 0', padding: '5px', display: 'flex', alignItems: 'center', gap: '10px' }}>
                    <img src={ContentIcon} width="26" height="26" className="content-icon" alt="Content Icon" />
                    <button
                      onClick={() => navigate(`/contract/${thread.id}`)}
                      style={{
                        background: 'none',
                        border: 'none',
                        color: '#000000',
                        cursor: 'pointer',
                        padding: '0',
                        textAlign: 'left',
                        fontSize: '18px',
                        flex: '1',
                        overflowWrap: 'break-word',
                      }}
                    >
                      {truncatePrompt(thread.prompt || `Contract ${thread.id}`)} (Created: {new Date(thread.created_at).toLocaleString()})
                    </button>
                  </li>
                ))
              ) : (
                <li>No previous contracts available</li>
              )}
            </ul>
          </div>

          {/* Main Content */}
          <div style={{ flex: '6', overflowY: 'auto' }}>
            {drafts.length === 0 && !loading && (
              <div style={{ maxWidth: '700px', marginTop: '2rem', marginLeft: '22rem', padding: '10px', display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
                <p className='draft-heading'>
                  <span className='draft'>Draft. </span> <span className='edit'>Edit. </span> <span className='proceed'>Proceed. </span>
                </p>

                <div style={{ marginTop: '1.5rem', marginLeft: '10rem', display: 'flex', flexDirection: 'row', alignItems: 'center' }}>
                  <div style={{ position: 'relative', width: '40px', height: '40px', marginLeft: '-12rem' }}>
                    <input
                      id="file-input"
                      type="file"
                      accept="application/pdf"
                      onChange={handleFileChange}
                      required
                      style={{ opacity: 0, position: 'absolute', width: '100%', height: '100%', top: 0, left: 0, zIndex: 1 }}
                    />
                    <label htmlFor="file-input" className="attach-button">
                      <img src={Attach} alt="Attach file" style={{ width: '18px', height: '18px' }} />
                    </label>
                  </div>
                  <p className='attach-ref'>
                    Attach a reference document
                  </p>
                </div>

                <form onSubmit={handleGenerate}>
                  <div className='initial-prompt-box'>
                    <textarea
                      className='custom-textarea'
                      value={initialDetails}
                      onChange={(e) => {
                        setInitialDetails(e.target.value);
                        adjustRows(e.target);
                      }}
                      rows="2"
                      ref={textareaRef}
                      placeholder="Enter Document Details, e.g. Parties involved, Effective Dates, Jurisdiction, etc."
                      required
                      style={{
                        width: '100%',
                        padding: '8px',
                        border: 'none',
                        outline: 'none',
                        borderRadius: '4px',
                        boxSizing: 'border-box',
                        resize: 'none'
                      }}
                    />
                    <div style={{ display: 'flex', flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}>
                      <div style={{ padding: '5px', backgroundColor: '#fff' }}>
                        <select
                          className='custom-select'
                          value={docType}
                          onChange={(e) => setDocType(e.target.value)}
                          required
                          style={{
                            width: '90%',
                            marginLeft: '-1rem',
                            height: '35px',
                            padding: '6px',
                            borderRadius: '20px',
                            backgroundColor: '#f6f8fa',
                            outline: 'none !important'
                          }}
                        >
                          <option value="" disabled>Document Type</option>
                          <option value="Service Agreement">Service Agreement</option>
                          <option value="Non-Disclosure Agreement">Non-Disclosure Agreement</option>
                          <option value="Employment Contract">Employment Contract</option>
                          <option value="Lease Agreement">Lease Agreement</option>
                        </select>
                      </div>
                      <button
                        className='send-prompt'
                        type="submit"
                        disabled={loading || !referenceFile}
                        style={{
                          color: 'white',
                          border: 'none',
                          cursor: loading || !referenceFile ? 'not-allowed' : 'pointer',
                          opacity: loading || !referenceFile ? 0.7 : 1,
                        }}
                      >
                        <img src={Up} width="18" height="18" />
                      </button>
                    </div>
                  </div>
                </form>
                <div style={{ display: 'flex', flexDirection: 'row', alignItems: 'center', marginTop: '3rem', marginLeft: '6rem' }}>
                  <div className='filler1' style={{ marginRight: '4rem' }}>
                    <div style={{ display: 'flex', flexDirection: 'column' }}>
                      <div style={{ display: 'flex', flexDirection: 'row', justifyContent: 'space-between' }}>
                        <h2 className='filler-heading'>Draft a Non-disclosure Agreement</h2>
                        <button className="open-tab">
                          <img src={Open} width="23" height="23" className="opentab-icon" alt="scroll Icon" />
                        </button>
                      </div>
                      <div style={{ display: 'flex', flexDirection: 'row' }}>
                        <p className='filler-text' style={{ lineHeight: '1.65' }}>
                        Draft a simple NDA between a freelance graphic designer and a startup client to protect confidential project details, intellectual property, and sensitive business information during collaboration.
                        </p>
                      </div>
                      <button className="doc-tab">
                        <img src={Doc} width="30" height="30" className="doc-icon" alt="scroll Icon" />
                      </button>
                    </div>
                  </div>
                  <div className='filler2' style={{ marginRight: '4rem' }}>
                    <div style={{ display: 'flex', flexDirection: 'column' }}>
                      <div style={{ display: 'flex', flexDirection: 'row', justifyContent: 'space-between' }}>
                        <h2 className='filler-heading'>Draft a Service Agreement</h2>
                        <button className="open-tab">
                          <img src={Open} width="23" height="23" className="opentab-icon" alt="scroll Icon" />
                        </button>
                      </div>
                      <div style={{ display: 'flex', flexDirection: 'row' }}>
                        <p className='filler-text' style={{ lineHeight: '1.65' }}>
                        Draft a simple service agreement between a marketing consultant and a small business outlining services provided, payment schedule, duration, termination clauses, and confidentiality obligations.
                        </p>
                      </div>
                      <button className="doc-tab">
                        <img src={Doc} width="30" height="30" className="doc-icon" alt="scroll Icon" />
                      </button>
                    </div>
                  </div>
                  <div className='filler3' style={{ marginRight: '4rem' }}>
                    <div style={{ display: 'flex', flexDirection: 'column' }}>
                      <div style={{ display: 'flex', flexDirection: 'row', justifyContent: 'space-between' }}>
                        <h2 className='filler-heading'>Draft a Partnership Agreement</h2>
                        <button className="open-tab">
                          <img src={Open} width="23" height="23" className="opentab-icon" alt="scroll Icon" />
                        </button>
                      </div>
                      <div style={{ display: 'flex', flexDirection: 'row' }}>
                        <p className='filler-text' style={{ lineHeight: '1.65' }}>
                        Draft a  partnership agreement between two entrepreneurs outlining capital contributions, profit sharing, decision-making authority, dispute resolution methods, and roles and responsibilities of each partner.
                        </p>
                      </div>
                      <button className="doc-tab">
                        <img src={Doc} width="30" height="30" className="doc-icon" alt="scroll Icon" />
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {drafts.length > 0 && (
              <div style={{ marginLeft: '-8rem', padding: '10px' }}>
                <div
                  className={`drafts-container ${isScrolledToBottom ? 'scrolled-to-bottom' : ''}`}
                  ref={draftsContainerRef}
                >
                  <div className="section-prompt-box">
                    <p style={{ margin: 0, whiteSpace: 'pre-wrap', padding: '30px' }}>{initialDetails}</p>
                  </div>
                  {drafts.map((draft, draftIndex) => (
                    <div key={draftIndex} className="draft-wrapper">
                      <div className={`message ${draft.isEdited ? 'user' : 'bot'}`}>
                        <div className="message-header">
                          <h4>
                            {draft.isEdited ? 'Edited Contract' : 'Initial Contract'} (Created: {new Date(draft.created_at).toLocaleString()})
                          </h4>
                        </div>
                        <div className="message-body">
                          {draft.sections.map((sec, sectionIndex) => (
                            <div
                              key={sectionIndex}
                              ref={(el) => (sectionRefs.current[`${draftIndex}-${sec.section}`] = el)}
                              className="section"
                            >
                              <h6>{sec.section}</h6>
                              <p style={{ whiteSpace: 'pre-wrap', lineHeight: '2' }}>{sec.content}</p>
                            </div>
                          ))}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
                <button
                  onClick={scrollToBottom}
                  className="scroll-to-bottom-button"
                >
                  <img src={Down} width="26" height="26" className="scroll-icon" alt="scroll Icon" />
                </button>

                <div className="edit-whole-section">
                  <div className="prompt-box-c1" ref={promptBoxRef}>
                    <textarea
                      id="global-changes-input"
                      ref={textareaRef}
                      value={globalChanges || ''}
                      onChange={(e) => setGlobalChanges(e.target.value)}
                      placeholder="Enter global changes (e.g., 'Increase all payment terms by 10%')"
                      className="global-changes-input"
                      disabled={loading}
                      rows={1}
                    />
                    <button
                      onClick={handleEditWhole}
                      disabled={loading || drafts.length === 0}
                      className="send-button1"
                    >
                      <img src={Up1} width="22" height="22" className="send-icon" alt="send Icon" />
                    </button>
                  </div>
                </div>
              </div>
            )}

            {message && <p style={{ marginTop: '20px', color: '#28A745', textAlign: 'center' }}>{message}</p>}
            {error && <p className="error">{error}</p>}
          </div>

          {/* Table of Contents */}
          {sectionTitles.length > 0 && !loading && (
            <div className="section-list" style={{ flex: '1.5', top: '20px', alignSelf: 'flex-start' }}>
              <h3>Table of Contents</h3>
              <ul style={{ listStyle: 'none', padding: '0 0 0 20px' }}>
                {sectionTitles.map((title, index) => (
                  <li key={index} style={{ margin: '10px 0', padding: '5px', display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: '10px' }}>
                    <div style={{ display: 'flex', alignItems: 'flex-start', gap: '10px', width: '100%' }}>
                      <img src={ContentIcon} width="26" height="26" className="content-icon" alt="Content Icon" />
                      <button
                        onClick={() => scrollToSection(title, index)}
                        style={{
                          background: 'none',
                          border: 'none',
                          color: '#000000',
                          cursor: 'pointer',
                          padding: '0',
                          textAlign: 'left',
                          fontSize: '20px',
                          flex: '1',
                          marginLeft: '0.5rem',
                          overflowWrap: 'break-word',
                        }}
                      >
                        {title}
                      </button>
                    </div>
                    {editIndex === `${drafts.length - 1}-${index}` && (
                      <div className="edit-section-modal">
                        <textarea
                          value={editChanges}
                          onChange={(e) => setEditChanges(e.target.value)}
                          rows="3"
                          placeholder="Enter changes for this section (e.g., 'Add a clause for late payment penalties')"
                          className="edit-textarea"
                        />
                        <div className="edit-buttons">
                          <button
                            onClick={() => setEditIndex(null)}
                            className="cancel-button"
                          >
                            Cancel
                          </button>
                          <button
                            onClick={() => {
                              const [draftIdx, sectionIdx] = editIndex.split('-').map(Number);
                              handleEditSection(draftIdx, sectionIdx);
                            }}
                            disabled={loading}
                            className="save-button"
                          >
                            <img src={Up} width="16" height="16" className="send-icon" alt="send Icon" />
                          </button>
                        </div>
                      </div>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>

        {/* Processing Overlay now receives steps */}
        <ProcessingOverlay
          loading={loading}
          steps={progressSteps}
        />
      </div>
    </ErrorBoundary>
  );
};

// CSS animations
const styles = `
  @keyframes fadeIn {
    from { opacity: 0; }
    to { opacity: 1; }
  }
  @keyframes float {
    0% { transform: translateY(0); }
    50% { transform: translateY(-10px); }
    100% { translateY(0); }
  }
  .spinner-contract {
    border: 3px solid rgba(0, 0, 0, 0.1);
    width: 20px;
    height: 20px;
    border-radius: 50%;
    border-left-color: #007bff;
    animation: spin-contract 1s ease infinite;
  }
  @keyframes spin-contract {
    0% { transform: rotate(0deg); }
    100% { transform: rotate(360deg); }
  }
`;

const styleSheet = document.createElement('style');
styleSheet.textContent = styles;
document.head.appendChild(styleSheet);

export default ContractPage;