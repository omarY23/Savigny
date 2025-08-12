import React, { useState, useEffect, useRef } from 'react';
import { useParams } from 'react-router-dom';
import * as pdfjsLib from 'pdfjs-dist';
import config from './../../../config';
import './ReviewHistoryPage.css';
import Warning from '../../assets/exclamation.png';
import { pdfjs } from 'react-pdf';
import pdfWorker from 'pdfjs-dist/build/pdf.worker?worker';
import { GlobalWorkerOptions } from 'pdfjs-dist';

GlobalWorkerOptions.workerPort = new pdfWorker();

pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  'pdfjs-dist/build/pdf.worker.min.js',
  import.meta.url
).toString();

// Helper function to create authenticated headers
const getAuthHeaders = () => {
  const token = localStorage.getItem('token');
  return {
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${token}`
  };
};

const ReviewHistoryPage = ({overflowText}) => {
  const { id } = useParams();
  const [threadData, setThreadData] = useState(null);
  const [errorMessage, setErrorMessage] = useState(null);
  const [selectedSection, setSelectedSection] = useState(null);
  const [selectedIssueType, setSelectedIssueType] = useState(null);
  const pdfViewerRef = useRef(null);
  const pdfDocRef = useRef(null);
  const pageRefs = useRef([]);

  useEffect(() => {
    if (id) {
      fetchThreadData(id);
      fetchPdf(id);
    }
  }, [id]);

  useEffect(() => {
    const handleResize = () => {
      if (pdfDocRef.current && pdfViewerRef.current) {
        renderAllPages();
      }
    };

    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  const fetchThreadData = async (threadId) => {
    try {
      const response = await fetch(`${config.backendUrl}/get_review_history/${threadId}`, {
        headers: getAuthHeaders()
      });
      if (!response.ok) {
        const errorText = await response.text();
        throw new Error(`Failed to fetch thread history: ${response.status} - ${errorText}`);
      }
      const data = await response.json();
      setThreadData(data);
      setErrorMessage(null);
    } catch (error) {
      console.error('Error fetching thread history:', error);
      setErrorMessage('Error fetching thread history: ' + error.message);
    }
  };

  const fetchPdf = async (threadId) => {
    try {
      const token = localStorage.getItem('token');
      const response = await fetch(`${config.backendUrl}/get_pdf/${threadId}`, {
        headers: { 'Authorization': `Bearer ${token}` }
      });
      if (!response.ok) {
        throw new Error(`Failed to fetch PDF: ${response.status}`);
      }
      const arrayBuffer = await response.arrayBuffer();
      const pdf = await pdfjsLib.getDocument({ data: arrayBuffer }).promise;
      pdfDocRef.current = pdf;

      if (pdfViewerRef.current) {
        renderAllPages();
      }
    } catch (error) {
      console.error('Error fetching PDF:', error);
      setErrorMessage('Error fetching PDF: ' + error.message);
    }
  };

  const renderAllPages = async () => {
    if (!pdfDocRef.current || !pdfViewerRef.current) return;

    const pdf = pdfDocRef.current;
    pdfViewerRef.current.innerHTML = '';
    const styles = window.getComputedStyle(pdfViewerRef.current);
    const paddingLeft = parseFloat(styles.paddingLeft) || 0;
    const paddingRight = parseFloat(styles.paddingRight) || 0;
    const containerWidth = pdfViewerRef.current.offsetWidth - paddingLeft - paddingRight;

    for (let pageNum = 1; pageNum <= pdf.numPages; pageNum++) {
      const page = await pdf.getPage(pageNum);
      const viewport = page.getViewport({ scale: containerWidth / page.getViewport({ scale: 1 }).width });
      const canvas = document.createElement('canvas');
      const context = canvas.getContext('2d');
      canvas.height = viewport.height;
      canvas.width = viewport.width;
      canvas.className = 'pdf-page-canvas';
      
      const pageContainer = document.createElement('div');
      pageContainer.className = 'pdf-page mb-4';
      pageContainer.appendChild(canvas);
      pdfViewerRef.current.appendChild(pageContainer);

      await page.render({ canvasContext: context, viewport: viewport }).promise;
    }
  };

  const handleApplyAction = async (issueId, action, customText = null) => {
    if (action === 'modify' && (!customText || customText.trim() === '')) {
      setErrorMessage('Custom text is required for modify action.');
      return;
    }
    try {
      const payload = { review_issue_id: issueId, action, custom_text: customText };
      const response = await fetch(`${config.backendUrl}/lincoln_review/apply_action`, {
        method: 'POST',
        headers: getAuthHeaders(),
        body: JSON.stringify(payload),
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(`Failed to apply action: ${response.status} - ${result.error || 'Unknown error'}`);
      }
      if (result.status === 'success') {
        await Promise.all([fetchThreadData(id), fetchPdf(id)]);
        setErrorMessage(null);
        alert('Action applied successfully');
      } else {
        setErrorMessage('Failed to apply action: ' + (result.error || 'Unknown error'));
      }
    } catch (error) {
      console.error('Error applying action:', error);
      setErrorMessage('Failed to apply action: ' + error.message);
    }
  };

  const handleRevertAction = async (issueId) => {
    try {
      const payload = { review_issue_id: issueId };
      const response = await fetch(`${config.backendUrl}/lincoln_review/revert_action`, {
        method: 'POST',
        headers: getAuthHeaders(),
        body: JSON.stringify(payload),
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(`Failed to revert action: ${response.status} - ${result.error || 'Unknown error'}`);
      }
      if (result.status === 'success') {
        await Promise.all([fetchThreadData(id), fetchPdf(id)]);
        setErrorMessage(null);
        alert('Action reverted successfully');
      } else {
        setErrorMessage('Failed to revert action: ' + (result.error || 'Unknown error'));
      }
    } catch (error) {
      console.error('Error reverting action:', error);
      setErrorMessage('Failed to revert action: ' + error.message);
    }
  };

  const handleIssueTypeClick = (type) => {
    setSelectedIssueType(type === selectedIssueType ? null : type);
  };

  const issueTypes = threadData
    ? [...new Set(threadData.sections.flatMap(section => section.vulnerabilities.map(vuln => vuln.type)))]
    : [];

  return (
    <div className="main-review">
      <div className="main-review-container">

          <div className="review-sidebar overflow-y-auto">
            <div className="overflow-text">
              <p className='workspace-text'>omar's workspace</p>
            </div>
            
            <div className='border-bottom'>
              <h3 className="padding-1rem">Concepts</h3>
            </div>
            <div className="sidebar-item">
              <div className="sub-items">
                {issueTypes.map((type, index) => (
                  <div
                    key={index}
                    className={`issue-type-row ${selectedIssueType === type ? 'selected-issue-type' : ''}`}
                    onClick={() => handleIssueTypeClick(type)}
                  >
                    <img src={Warning} alt="Warning Icon" width="16" height="16" className="warning-icon" />
                    <span className={`issue-type-text ${type.length > 28 ? 'truncate-with-fade' : ''}`}>{type}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className="flex-13 min-w-300 document-preview">
            {id ? (
              <div className="pdf-container">
                <div ref={pdfViewerRef} className="pdf-viewer">
                  <div className="text-gray-500">Loading PDF...</div>
                </div>
              </div>
            ) : (
              <div className="text-gray-500">Select a thread to view the document.</div>
            )}
          </div>

          <div className="main-content flex-4 min-w-200 padding-1rem overflow-y-auto overflow-x-auto flex-shrink-0">
            {errorMessage && (
              <div className="error-container border border-red text-red padding-x-1rem padding-y-0-75rem rounded margin-bottom-1rem">
                {errorMessage}
              </div>
            )}
            {!threadData ? (
              <div className="text-gray-500">Loading thread details...</div>
            ) : (
              <div>
                {threadData.sections.map((section) => {
                  const sectionIssues = selectedIssueType
                    ? section.vulnerabilities.filter(vuln => vuln.type === selectedIssueType)
                    : section.vulnerabilities;
                  
                  if (sectionIssues.length === 0) return null;

                  return (
                    <div key={section.section_id} className="section-card padding-1rem overflow-y-auto">
                      <div>
                        {sectionIssues.map((issue) => (
                          <div key={issue.id} className="issue-card margin-top-0-5rem padding-1-5rem rounded">
                            <div className="flex flex-col">
                              <div className="flex-1">
                                <p className="text-gray-700 margin-top-0-25rem text-left">
                                  <strong className="font-bold">Description:</strong> {issue.description}
                                </p>
                                <p className="text-gray-700 margin-top-0-25rem text-left">
                                  <strong className="font-bold">Suggested Action:</strong> {issue.suggested_action}
                                </p>
                                <p className="text-gray-700 margin-top-0-25rem text-left">
                                  <strong className="font-bold">Suggested Text:</strong> {issue.suggested_text}
                                </p>
                              </div>
                              {issue.status === 'open' && (
                                <div className="margin-top-0-5rem flex flex-row justify-between items-center">
                                  <div className="flex flex-row space-x-2">
                                    <button
                                      onClick={() => handleApplyAction(issue.id, 'review')}
                                      className="button-mark-review"
                                    >
                                      Mark as Reviewed
                                    </button>
                                  </div>
                                  <button
                                    onClick={() => handleApplyAction(issue.id, 'delete')}
                                    className="text-gray-600 inter-bold2 hover:underline button-action"
                                  >
                                    Remove
                                  </button>
                                </div>
                              )}
                              {issue.status === 'resolved' && (
                                <div className="margin-top-0-5rem">
                                  <button
                                    onClick={() => handleRevertAction(issue.id)}
                                    className="text-gray-600 inter-bold2 hover:underline button-action"
                                  >
                                    Revert
                                  </button>
                                </div>
                              )}
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
      </div>


    </div>
  );
};

export default ReviewHistoryPage;