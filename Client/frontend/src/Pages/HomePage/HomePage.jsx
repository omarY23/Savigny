import React, { useState, useEffect } from 'react';
import config from './../../../config'; // Import the config file
import './HomePage.css';
import Open from "../../assets/open.png";
import PdfIcon from "../../assets/pdf_icon.png";
import LincolnIcon from "../../assets/lincoln.png";

function HomePage() {
  const [reviewThreads, setReviewThreads] = useState([]);
  const [fetchError, setFetchError] = useState(null);
  const [isSummaryCardOpen, setIsSummaryCardOpen] = useState(false);
  const [isTimelineCardOpen, setIsTimelineCardOpen] = useState(false);
  const [isGrammarCardOpen, setIsGrammarCardOpen] = useState(false);
  const [selectedSummaryFile, setSelectedSummaryFile] = useState(null);
  const [selectedTimelineFile, setSelectedTimelineFile] = useState(null);
  const [selectedGrammarFile, setSelectedGrammarFile] = useState(null);
  const [summary, setSummary] = useState('');
  const [timeline, setTimeline] = useState([]);
  const [grammarIssues, setGrammarIssues] = useState([]);
  const [summaryError, setSummaryError] = useState(null);
  const [timelineError, setTimelineError] = useState(null);
  const [grammarError, setGrammarError] = useState(null);
  const [isSummarizing, setIsSummarizing] = useState(false);
  const [isExtracting, setIsExtracting] = useState(false);
  const [isCheckingGrammar, setIsCheckingGrammar] = useState(false);

  useEffect(() => {
    console.log('useEffect triggered for fetching review threads');
    
    const fetchReviewThreads = async () => {
      try {
        const url = `${config.backendUrl}/get_latest_review_threads`;
        console.log(`Attempting to fetch from: ${url}`);
        const response = await fetch(`${config.backendUrl}/get_latest_review_threads`, {
          method: 'GET',
          headers: {
            'Content-Type': 'application/json',
          },
          credentials: 'include' // 👈 ADD THIS
        });
        
        
        console.log('Fetch response status:', response.status, response.statusText);
        
        if (!response.ok) {
          throw new Error(`HTTP error! Status: ${response.status} ${response.statusText}`);
        }
        
        const data = await response.json();
        console.log('Fetched review threads:', data);
        
        if (data.review_threads) {
          data.review_threads.forEach(thread => {
            console.log(`Thread ID: ${thread.id}, Has PDF: ${thread.has_pdf}, PDF Length: ${thread.pdf_length}`);
          });
          setReviewThreads(data.review_threads);
          setFetchError(null);
        } else {
          throw new Error(data.error || 'No review threads returned');
        }
      } catch (error) {
        console.error('Error fetching review threads:', error.message);
        setFetchError(error.message);
      }
    };

    fetchReviewThreads();
  }, []);

  const handlePdfClick = (threadId, hasPdf) => {
    const canView = hasPdf !== false;
    if (!canView) {
      alert('No PDF available for this thread.');
      return;
    }
    console.log(`Opening PDF for thread ID: ${threadId} in a new tab`);
    window.open(`${config.backendUrl}/view_review_thread_pdf/${threadId}`, '_blank');
  };

  const formatFileSize = (bytes) => {
    return (bytes / (1024 * 1024)).toFixed(2) + ' MB';
  };

  const handleSummaryCardClick = () => {
    setIsSummaryCardOpen(true);
    setIsTimelineCardOpen(false);
    setIsGrammarCardOpen(false);
  };

  const handleTimelineCardClick = () => {
    setIsTimelineCardOpen(true);
    setIsSummaryCardOpen(false);
    setIsGrammarCardOpen(false);
  };

  const handleGrammarCardClick = () => {
    setIsGrammarCardOpen(true);
    setIsSummaryCardOpen(false);
    setIsTimelineCardOpen(false);
  };

  const handleCloseSummaryCard = () => {
    setIsSummaryCardOpen(false);
    setSelectedSummaryFile(null);
    setSummary('');
    setSummaryError(null);
    setIsSummarizing(false);
  };

  const handleCloseTimelineCard = () => {
    setIsTimelineCardOpen(false);
    setSelectedTimelineFile(null);
    setTimeline([]);
    setTimelineError(null);
    setIsExtracting(false);
  };

  const handleCloseGrammarCard = () => {
    setIsGrammarCardOpen(false);
    setSelectedGrammarFile(null);
    setGrammarIssues([]);
    setGrammarError(null);
    setIsCheckingGrammar(false);
  };

  const handleSummaryFileChange = (event) => {
    const file = event.target.files[0];
    if (file && file.type === 'application/pdf') {
      setSelectedSummaryFile(file);
      setSummaryError(null);
    } else {
      setSummaryError('Please select a valid PDF file.');
      setSelectedSummaryFile(null);
    }
  };

  const handleTimelineFileChange = (event) => {
    const file = event.target.files[0];
    if (file && file.type === 'application/pdf') {
      setSelectedTimelineFile(file);
      setTimelineError(null);
    } else {
      setTimelineError('Please select a valid PDF file.');
      setSelectedTimelineFile(null);
    }
  };

  const handleGrammarFileChange = (event) => {
    const file = event.target.files[0];
    if (file && file.type === 'application/pdf') {
      setSelectedGrammarFile(file);
      setGrammarError(null);
    } else {
      setGrammarError('Please select a valid PDF file.');
      setSelectedGrammarFile(null);
    }
  };

  const handleSummarize = async () => {
    if (!selectedSummaryFile) {
      setSummaryError('Please upload a PDF file to summarize.');
      return;
    }

    setIsSummarizing(true);
    setSummaryError(null);
    setSummary('');

    const formData = new FormData();
    formData.append('file', selectedSummaryFile);

    try {
      const response = await fetch(`${config.backendUrl}/summarize_document`, {
        method: 'POST',
        body: formData,
        credentials: 'include' // 👈 add this here too
      });
      

      if (!response.ok) {
        throw new Error(`HTTP error! Status: ${response.status}`);
      }

      const data = await response.json();
      if (data.error) {
        throw new Error(data.error);
      }

      setSummary(data.summary);
      setSummaryError(null);
    } catch (error) {
      console.error('Error summarizing document:', error.message);
      setSummaryError('Failed to summarize document: ' + error.message);
      setSummary('');
    } finally {
      setIsSummarizing(false);
    }
  };

  const handleExtractTimeline = async () => {
    if (!selectedTimelineFile) {
      setTimelineError('Please upload a PDF file to extract timeline.');
      return;
    }

    setIsExtracting(true);
    setTimelineError(null);
    setTimeline([]);

    const formData = new FormData();
    formData.append('file', selectedTimelineFile);

    try {
      const response = await fetch(`${config.backendUrl}/extract_timeline`, {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) {
        throw new Error(`HTTP error! Status: ${response.status}`);
      }

      const data = await response.json();
      if (data.error) {
        throw new Error(data.error);
      }

      setTimeline(data.timeline || []);
      setTimelineError(null);
    } catch (error) {
      console.error('Error extracting timeline:', error.message);
      setTimelineError('Failed to extract timeline: ' + error.message);
      setTimeline([]);
    } finally {
      setIsExtracting(false);
    }
  };

  const handleCheckGrammar = async () => {
    if (!selectedGrammarFile) {
      setGrammarError('Please upload a PDF file to check grammar.');
      return;
    }

    setIsCheckingGrammar(true);
    setGrammarError(null);
    setGrammarIssues([]);

    const formData = new FormData();
    formData.append('file', selectedGrammarFile);

    try {
      const response = await fetch(`${config.backendUrl}/check_grammar`, {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) {
        throw new Error(`HTTP error! Status: ${response.status}`);
      }

      const data = await response.json();
      console.log('Grammar issues data:', data.grammar_issues);
      if (data.error) {
        throw new Error(data.error);
      }

      setGrammarIssues(data.grammar_issues || []);
      setGrammarError(null);
    } catch (error) {
      console.error('Error checking grammar:', error.message);
      setGrammarError('Failed to check grammar: ' + error.message);
      setGrammarIssues([]);
    } finally {
      setIsCheckingGrammar(false);
    }
  };

  return (
    <div>
      <div className='home-page-main'>
        <div className='home-page'>
          <div className='workspace-header-home'>
            <p>omar's workspace</p>
          </div>
          <div className='lincoln-tag'>
            <p className='lincoln-heading'>
              Ask <span className="green-text">Lincoln.</span> Navigate the Law.
            </p>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
            <div style={{ display: 'flex', flexDirection: 'row', alignItems: 'center', marginTop: '2.01rem', marginLeft: '2rem' }}>
              <div className='filler1-h' style={{ marginRight: '2.68rem' }} onClick={handleSummaryCardClick}>
                <div style={{ display: 'flex', flexDirection: 'column' }}>
                  <div style={{ display: 'flex', flexDirection: 'row', justifyContent: 'space-between', marginRight: '0.5rem'}}>
                    <h2 className='filler-heading-h'>Summarize Legal Documents</h2>
                    <button className="open-tab">
                      <img src={Open} width="18" height="18" className="opentab-icon" alt="scroll Icon" />
                    </button>
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'row' }}>
                    <p className='filler-text-h'>Generate clear and concise summary of your document, highlighting key points, obligations, and clauses for better understanding and decision-making.</p>
                  </div>
                </div>
              </div>
              <div className='filler2-h' style={{ marginRight: '2.68rem' }} onClick={handleTimelineCardClick}>
                <div style={{ display: 'flex', flexDirection: 'column' }}>
                  <div style={{ display: 'flex', flexDirection: 'row', justifyContent: 'space-between', marginRight: '0.5rem' }}>
                    <h2 className='filler-heading-h'>Extract Timelines and Events</h2>
                    <button className="open-tab">
                      <img src={Open} width="18" height="18" className="opentab-icon" alt="scroll Icon" />
                    </button>
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'row' }}>
                    <p className='filler-text-h'>Identify and organize important dates, milestones, and events from documents, helping users track obligations, deadlines, and key developments.</p>
                  </div>
                </div>
              </div>
              <div className='filler3-h' style={{ marginRight: '2.68rem' }} onClick={handleGrammarCardClick}>
                <div style={{ display: 'flex', flexDirection: 'column' }}>
                  <div style={{ display: 'flex', flexDirection: 'row', justifyContent: 'space-between', marginRight: '0.5rem' }}>
                    <h2 className='filler-heading-h'>Grammar Check for Precision</h2>
                    <button className="open-tab">
                      <img src={Open} width="18" height="18" className="opentab-icon" alt="scroll Icon" />
                    </button>
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'row' }}>
                    <p className='filler-text-h'>Ensure legal documents are free from grammatical errors and inconsistencies, enhancing professionalism, and overall document quality.</p>
                  </div>
                </div>
              </div>
            </div>
            <div style={{ display: 'flex', flexDirection: 'row', alignItems: 'center', marginTop: '2.01rem', marginLeft: '2rem' }}>
              <div className='filler1-h' style={{ marginRight: '2.68rem' }} >
                <div style={{ display: 'flex', flexDirection: 'column' }}>
                  <div style={{ display: 'flex', flexDirection: 'row', justifyContent: 'space-between', marginRight: '0.5rem' }}>
                    <h2 className='filler-heading-h'>Draft Legal Documents</h2>
                    <button className="open-tab">
                      <img src={Open} width="18" height="18" className="opentab-icon" alt="scroll Icon" />
                    </button>
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'row' }}>
                    <p className='filler-text-h'>Create tailored agreements & contracts that accurately define responsibilities, protect interests, and support smooth business relationships.</p>
                  </div>
                </div>
              </div>
              <div className='filler2-h' style={{ marginRight: '2.68rem' }}>
                <div style={{ display: 'flex', flexDirection: 'column' }}>
                  <div style={{ display: 'flex', flexDirection: 'row', justifyContent: 'space-between', marginRight: '0.5rem' }}>
                    <h2 className='filler-heading-h'>Review and Compliance Check</h2>
                    <button className="open-tab">
                      <img src={Open} width="18" height="18" className="opentab-icon" alt="scroll Icon" />
                    </button>
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'row' }}>
                    <p className='filler-text-h'>Analyze legal documents to ensure they meet regulatory requirements, highlight inconsistencies, and flag potential compliance risks before finalization.</p>
                  </div>
                </div>
              </div>
              <div className='filler3-h' style={{ marginRight: '2.68rem' }}>
                <div style={{ display: 'flex', flexDirection: 'column' }}>
                  <div style={{ display: 'flex', flexDirection: 'row', justifyContent: 'space-between', marginRight: '0.5rem' }}>
                    <h2 className='filler-heading-h'>Draft a Partnership Agreement</h2>
                    <button className="open-tab">
                      <img src={Open} width="18" height="18" className="opentab-icon" alt="scroll Icon" />
                    </button>
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'row' }}>
                    <p className='filler-text-h'>Draft a partnership agreement between two entrepreneurs outlining capital contributions, profit sharing, decision-making authority, dispute resolution methods, and roles and responsibilities of each partner.</p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
        <div className='wrapper-doc'>
          <div className='documents-display'>
            <div className='label-doc'>
              <p>Recent Documents</p>
            </div>
            {fetchError && (
              <p className="text-red-500">Error fetching documents: {fetchError}</p>
            )}
            <div className="flex flex-col mt-3 pr-4">
              {reviewThreads.length > 0 ? (
                reviewThreads.map(thread => (
                  <div key={thread.id} className="doc-section">
                    <img
                      src={PdfIcon}
                      width="33.5"
                      height="33.5"
                      alt="PDF Icon"
                      className={`cursor-pointer ${!thread.has_pdf ? 'opacity-50' : ''}`}
                      onClick={() => handlePdfClick(thread.id, thread.has_pdf)}
                    />
                    <div className='flex flex-row margin-left justify-between mt-1-2 pr-4 mr-1'>
                      <p className="doc-name">{thread.doc_type.replace(/"/g, "").slice(0, 17).toUpperCase()}</p>
                      <p className="doc-size">{formatFileSize(thread.pdf_length)}</p>
                    </div>
                  </div>
                ))
              ) : (
                <p className="text-gray-500">No review threads found in database.</p>
              )}
            </div>
          </div>
        </div>
      </div>

      {isSummaryCardOpen && (
        <>
          <div className="cardview-overlay" onClick={handleCloseSummaryCard} />
          <div className="cardview-content">
            <div className="cardview-header">
              <h2 className="cardview-title">Summarize Your Document</h2>
              <button onClick={handleCloseSummaryCard} className="cardview-close-btn">✕</button>
            </div>
            <div className="cardview-body">
              <label className="cardview-label">Upload PDF Document</label>
              <input
                type="file"
                accept="application/pdf"
                onChange={handleSummaryFileChange}
                className="cardview-file-input"
                disabled={isSummarizing}
              />
              <button
                onClick={handleSummarize}
                className="cardview-summarize-btn"
                disabled={isSummarizing}
              >
                {isSummarizing ? 'Summarizing...' : 'Summarize'}
              </button>
              {summaryError && (
                <p className="cardview-error">{summaryError}</p>
              )}
              <div className="cardview-summary">
                <h3 className="cardview-summary-title">Summary</h3>
                {summary ? (
                  <p className="cardview-summary-text">{summary}</p>
                ) : (
                  <p className="cardview-placeholder">
                    {isSummarizing ? 'Generating summary...' : 'Upload a PDF and click Summarize to see the summary here.'}
                  </p>
                )}
              </div>
            </div>
          </div>
        </>
      )}

      {isTimelineCardOpen && (
        <>
          <div className="cardview-overlay" onClick={handleCloseTimelineCard} />
          <div className="cardview-content">
            <div className="cardview-header">
              <h2 className="cardview-title">Extract Timelines and Events</h2>
              <button onClick={handleCloseTimelineCard} className="cardview-close-btn">✕</button>
            </div>
            <div className="cardview-body">
              <label className="cardview-label">Upload PDF Document</label>
              <input
                type="file"
                accept="application/pdf"
                onChange={handleTimelineFileChange}
                className="cardview-file-input"
                disabled={isExtracting}
              />
              <button
                onClick={handleExtractTimeline}
                className="cardview-summarize-btn"
                disabled={isExtracting}
              >
                {isExtracting ? 'Extracting...' : 'Extract Timeline'}
              </button>
              {timelineError && (
                <p className="cardview-error">{timelineError}</p>
              )}
              <div className="cardview-summary">
                <h3 className="cardview-summary-title">Timeline</h3>
                {timeline.length > 0 ? (
                  <table className="cardview-timeline-table">
                    <thead>
                      <tr>
                        <th>Date</th>
                        <th>Event</th>
                      </tr>
                    </thead>
                    <tbody>
                      {timeline.map((item, index) => (
                        <tr key={index}>
                          <td>{item.date || 'N/A'}</td>
                          <td>{item.event || 'N/A'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                ) : (
                  <p className="cardview-placeholder">
                    {isExtracting ? 'Extracting timeline...' : 'Upload a PDF and click Extract Timeline to see the timeline here.'}
                  </p>
                )}
              </div>
            </div>
          </div>
        </>
      )}

      {isGrammarCardOpen && (
        <>
          <div className="cardview-overlay" onClick={handleCloseGrammarCard} />
          <div className="cardview-content">
            <div className="cardview-header">
              <h2 className="cardview-title">Grammar Check for Precision</h2>
              <button onClick={handleCloseGrammarCard} className="cardview-close-btn">✕</button>
            </div>
            <div className="cardview-body">
              <label className="cardview-label">Upload PDF Document</label>
              <input
                type="file"
                accept="application/pdf"
                onChange={handleGrammarFileChange}
                className="cardview-file-input"
                disabled={isCheckingGrammar}
              />
              <button
                onClick={handleCheckGrammar}
                className="cardview-summarize-btn"
                disabled={isCheckingGrammar}
              >
                {isCheckingGrammar ? 'Checking Grammar...' : 'Check Grammar'}
              </button>
              {grammarError && (
                <p className="cardview-error">{grammarError}</p>
              )}
              <div className="cardview-summary">
                <h3 className="cardview-summary-title">Grammar Issues</h3>
                {grammarIssues.length > 0 ? (
                  <table className="cardview-grammar-table">
                    <thead>
                      <tr>
                        <th>Page</th>
                        <th>Line</th>
                        <th>Issue</th>
                        <th>Suggestion</th>
                      </tr>
                    </thead>
                    <tbody>
                      {grammarIssues.map((item, index) => (
                        <tr key={index}>
                          <td>{item.page || 'N/A'}</td>
                          <td>{item.line || 'N/A'}</td>
                          <td>{item.issue || 'N/A'}</td>
                          <td>{item.suggestion || 'N/A'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                ) : (
                  <p className="cardview-placeholder">
                    {isCheckingGrammar ? 'Checking grammar...' : 'Upload a PDF and click Check Grammar to see issues here.'}
                  </p>
                )}
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

export default HomePage;