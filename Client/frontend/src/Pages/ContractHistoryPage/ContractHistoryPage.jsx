import React, { useState, useEffect, useRef, Component } from 'react';
import { useParams } from 'react-router-dom';
import config from './../../../config'; // Import the config file
import './ContractHistoryPage.css';
import ContentIcon from "../../assets/content.png";
import Down from "../../assets/down.png";
import Up from "../../assets/up.png";

// Error Boundary Component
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

// Processing Overlay Component
const ProcessingOverlay = ({ loading, steps }) => {
  const [currentStep, setCurrentStep] = useState(0);

  useEffect(() => {
    let interval;
    if (loading) {
      interval = setInterval(() => {
        setCurrentStep((prev) => (prev + 1) % steps.length);
      }, 2000); // Change step every 2 seconds
    } else {
      setCurrentStep(0);
    }
    return () => clearInterval(interval);
  }, [loading, steps]);

  if (!loading) return null;

  return (
    <div
      style={{
        position: 'fixed',
        top: 0,
        left: 0,
        right: 0,
        bottom: 0,
        background: 'rgba(0, 0, 0, 0.5)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        zIndex: 1000,
        animation: 'fadeIn 0.5s ease-in',
      }}
    >
      <div
        style={{
          background: '#fff',
          padding: '20px',
          borderRadius: '10px',
          textAlign: 'center',
          boxShadow: '0 4px 8px rgba(0, 0, 0, 0.2)',
          animation: 'float 2s infinite ease-in-out',
        }}
      >
        <h3>{steps[currentStep]}</h3>
      </div>
    </div>
  );
};

function ContractHistoryPage() {
  const { id } = useParams();
  const [drafts, setDrafts] = useState([]);
  const [details, setDetails] = useState({});
  const [docType, setDocType] = useState('');
  const [companyName, setCompanyName] = useState('');
  const [contractThreadId, setContractThreadId] = useState(null);
  const [editIndex, setEditIndex] = useState(null);
  const [editChanges, setEditChanges] = useState('');
  const [globalChanges, setGlobalChanges] = useState('');
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [sectionTitles, setSectionTitles] = useState([]);
  const [selectedSection, setSelectedSection] = useState(null);
  const [initialDetails, setInitialDetails] = useState('');
  const sectionRefs = useRef({});
  const draftsContainerRef = useRef(null);
  const textareaRef = useRef(null);
  const promptBoxRef = useRef(null);
  const [isScrolledToBottom, setIsScrolledToBottom] = useState(false);

  useEffect(() => {
    fetchContractHistory(id);
  }, [id]);

  useEffect(() => {
    if (drafts.length > 0) {
      const latestDraft = drafts[drafts.length - 1];
      const titles = latestDraft.sections.map((sec) => sec.section);
      setSectionTitles(titles);
      console.log('Section titles set for ToC:', titles);
    }
  }, [drafts]);

  // Dynamically adjust textarea and prompt box height
  useEffect(() => {
    const textarea = textareaRef.current;
    const promptBox = promptBoxRef.current;
    if (textarea && promptBox) {
      textarea.style.height = 'auto';
      promptBox.style.height = 'auto';
      textarea.style.height = `${textarea.scrollHeight}px`;
      const padding = 16;
      let promptBoxHeight = textarea.scrollHeight + padding;
      const textareaMaxHeight = 120;
      if (textarea.scrollHeight > textareaMaxHeight) {
        textarea.style.height = `${textareaMaxHeight}px`;
        textarea.style.overflowY = 'auto';
      } else {
        textarea.style.overflowY = 'hidden';
      }
      const promptBoxMaxHeight = 200;
      if (promptBoxHeight > promptBoxMaxHeight) {
        promptBoxHeight = promptBoxMaxHeight;
      }
      promptBox.style.height = `${promptBoxHeight}px`;
    }
  }, [globalChanges]);

  // Handle scroll detection for drafts container
  useEffect(() => {
    console.log('useEffect for scroll detection triggered');
    const checkRefAndAttachScroll = () => {
      const container = draftsContainerRef.current;
      if (!container) {
        console.log('draftsContainerRef is null, retrying in 100ms...');
        setTimeout(checkRefAndAttachScroll, 100);
        return;
      }
      console.log('draftsContainerRef attached to:', container);

      const handleScroll = () => {
        console.log('Scroll event triggered');
        const { scrollTop, scrollHeight, clientHeight } = container;
        console.log('Scroll values:', { scrollTop, clientHeight, scrollHeight });
        const isAtBottom = scrollTop + clientHeight >= scrollHeight - 1;
        console.log('Is at bottom:', isAtBottom);
        setIsScrolledToBottom(isAtBottom);
      };

      container.addEventListener('scroll', handleScroll);
      handleScroll();
      return () => container.removeEventListener('scroll', handleScroll);
    };
    checkRefAndAttachScroll();
  }, []);

  const fetchContractHistory = async (threadId) => {
    setLoading(true);
    try {
      const response = await fetch(`${config.backendUrl}/get_contract_history/${threadId}`);
      if (!response.ok) {
        throw new Error(`HTTP error! Status: ${response.status}`);
      }
      const data = await response.json();
      console.log('Contract history response:', data);
      // Validate details.parties before setting state
      const validatedDetails = {
        ...data.details,
        parties: data.details?.parties?.length > 0 ? data.details.parties : ['Unknown'],
      };
      setDrafts(data.drafts || []);
      setDetails(validatedDetails);
      const fetchedDocType = data.doc_type || 'Unknown Document Type';
      setDocType(fetchedDocType);
      setCompanyName(data.company_name || '');
      setContractThreadId(data.contract_thread_id);
      setInitialDetails(data.prompt || '');
      console.log('Initial details set to:', data.prompt || '');
      if (!data.doc_type) {
        console.warn('doc_type is missing in contract history response. Using fallback:', fetchedDocType);
      }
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
    const draft = drafts[draftIndex];
    if (!draft || !draft.sections) {
      setError('Invalid draft or sections not found.');
      setLoading(false);
      return;
    }
    const sections = draft.sections;

    const requiredFields = {
      index: sectionIndex,
      sections,
      details,
      doc_type: docType || 'Unknown Document Type',
      company_name: companyName,
      contract_thread_id: contractThreadId,
      changes: editChanges || 'none',
    };

    const missingFields = Object.keys(requiredFields).filter(
      (key) => requiredFields[key] === null || requiredFields[key] === undefined || (typeof requiredFields[key] === 'string' && requiredFields[key].trim() === '')
    );

    if (missingFields.length > 0) {
      setError(`Missing required fields: ${missingFields.join(', ')}`);
      setLoading(false);
      return;
    }

    console.log('Sending edit section request with body:', requiredFields);

    try {
      const response = await fetch(`${config.backendUrl}/lincoln_contract/edit_section`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(requiredFields),
      });
      const data = await response.json();
      if (response.ok) {
        await fetchContractHistory(contractThreadId);
        setMessage(data.message);
        setEditIndex(null);
        setEditChanges('');
        setSelectedSection(null);
      } else {
        setError(`Error: ${data.error}`);
      }
    } catch (err) {
      setError(`Network error: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  const handleEditWhole = async () => {
    setLoading(true);
    setError('');
    const latestDraft = drafts[drafts.length - 1];
    if (!latestDraft || !latestDraft.sections) {
      setError('Latest draft or sections not found.');
      setLoading(false);
      return;
    }
    const sectionsToEdit = latestDraft.sections;
    try {
      const response = await fetch(`${config.backendUrl}/lincoln_contract/edit_whole`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          sections: sectionsToEdit,
          details,
          doc_type: docType || 'Unknown Document Type',
          company_name: companyName,
          contract_thread_id: contractThreadId,
          global_changes: globalChanges || 'none',
        }),
      });
      const data = await response.json();
      if (response.ok) {
        await fetchContractHistory(contractThreadId);
        setMessage(data.message);
        setGlobalChanges('');
      } else {
        setError(`Error: ${data.error}`);
      }
    } catch (err) {
      setError(`Network error: ${err.message}`);
    } finally {
      setLoading(false);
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
      console.log(`Scrolled to section: ${sectionTitle} in draft ${latestDraftIndex}`);
    } else {
      console.warn(`Section ref not found for: ${sectionTitle}`);
    }
    setSelectedSection(sectionTitle);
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

  const getSectionTitle = (editIdx) => {
    if (!editIdx || typeof editIdx !== 'string') return 'Unknown Section';
    const [, sectionIdx] = editIdx.split('-').map(Number);
    if (
      drafts.length === 0 ||
      !drafts[drafts.length - 1] ||
      !drafts[drafts.length - 1].sections ||
      !drafts[drafts.length - 1].sections[sectionIdx]
    ) {
      return 'Unknown Section';
    }
    return drafts[drafts.length - 1].sections[sectionIdx].section;
  };

  return (
    <ErrorBoundary>
      <div className="app-container" style={{ display: 'flex' }}>
        <div className="workspace-header-contract">
          <p className="workspace-text">omar's workspace</p>
        </div>
        {/* Main Content */}
        <div style={{ flex: '6', marginLeft: '-14rem' }}>
          {loading ? (
            <p>Loading contract history...</p>
          ) : drafts.length > 0 ? (
            <div
              className={`drafts-container ${isScrolledToBottom ? 'scrolled-to-bottom' : ''}`}
              ref={draftsContainerRef}
            >
              <div className="section-prompt-box">
                <p style={{ margin: 0, fontFamily: 'Inter', fontSize: '15px', whiteSpace: 'pre-wrap', padding: '30px' }}>
                  {initialDetails}
                </p>
              </div>
              {drafts.map((draft, draftIndex) => (
                <div key={draft.draft_id || draftIndex} className="draft-wrapper">
                  <div style={{ display: 'flex', flexDirection: 'row', justifyContent: 'space-between', margin: '1rem' }}>
                    <h4>{draft.isEdited ? `Edited Contract ${draftIndex}` : 'Initial Contract'}</h4>
                    <p>Created: {new Date(draft.created_at).toLocaleString()}</p>
                  </div>
                  <div className={`message ${draft.isEdited ? 'user' : 'bot'}`}>
                    <div className="message-body">
                      {draft.sections && draft.sections.length > 0 ? (
                        draft.sections.map((sec, sectionIndex) => (
                          <div
                            key={sectionIndex}
                            className="section"
                            ref={(el) => (sectionRefs.current[`${draftIndex}-${sec.section}`] = el)}
                          >
                            <h6>{sec.section}</h6>
                            <p style={{ whiteSpace: 'pre-wrap', lineHeight: '2' }}>{sec.content}</p>
                          </div>
                        ))
                      ) : (
                        <p>No sections available for this draft.</p>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p>No drafts available for this contract thread.</p>
          )}
          <button onClick={scrollToBottom} className="scroll-to-bottom-button">
            <img src={Down} width="26" height="26" className="scroll-icon" alt="scroll Icon" />
          </button>

          <div className="edit-whole-section">
            <div className="prompt-box" ref={promptBoxRef}>
              <textarea
                id="global-changes-input"
                ref={textareaRef}
                value={globalChanges || ''}
                onChange={(e) => setGlobalChanges(e.target.value)}
                placeholder="Enter global changes (e.g., 'Increase all terms by 10%')"
                className="global-changes-input"
                disabled={loading}
                rows={1}
              />
              <button
                onClick={handleEditWhole}
                disabled={loading || drafts.length === 0 || !globalChanges.trim()}
                className="send-button1"
              >
                {loading ? (
                  <span className="loading-text">Applying...</span>
                ) : (
                  <img src={Up} width="18" height="18" className="send-icon" alt="send Icon" />
                )}
              </button>
            </div>
          </div>

          {message && <p style={{ marginTop: '20px', color: '#28A745', textAlign: 'center' }}>{message}</p>}
          {error && <p className="error">{error}</p>}
        </div>

        {/* Content Library */}
        <div className="section-list" style={{ flex: '1.5', top: '20px', alignSelf: 'flex-start' }}>
          <h3>Content Library</h3>
          <ul style={{ listStyle: 'none', padding: '0 0 0 20px' }}>
            {sectionTitles.length > 0 ? (
              sectionTitles.map((title, index) => (
                <li key={index} style={{ margin: '10px 0', padding: '2px', display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: '10px' }}>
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
                        fontSize: '17px',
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
                        <button onClick={() => setEditIndex(null)} className="cancel-button">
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
                          {loading ? (
                            <span className="loading-text">Applying...</span>
                          ) : (
                            <img src={Up} width="16" height="16" className="send-icon" alt="send Icon" />
                          )}
                        </button>
                      </div>
                    </div>
                  )}
                </li>
              ))
            ) : (
              <li>No sections available</li>
            )}
          </ul>
        </div>

        {/* Processing Overlay */}
        <ProcessingOverlay loading={loading} steps={['Fetching History...', 'Processing Sections...', 'Finalizing Draft...']} />
      </div>
    </ErrorBoundary>
  );
}

// CSS animations for ProcessingOverlay
const styles = `
  @keyframes fadeIn {
    from { opacity: 0; }
    to { opacity: 1; }
  }
  @keyframes float {
    0% { transform: translateY(0); }
    50% { transform: translateY(-10px); }
    100% { transform: translateY(0); }
  }
`;

const styleSheet = document.createElement('style');
styleSheet.textContent = styles;
document.head.appendChild(styleSheet);

export default ContractHistoryPage;