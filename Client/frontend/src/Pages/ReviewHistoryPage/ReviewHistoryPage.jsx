import React, { useState, useEffect, useRef } from 'react';
import { useParams } from 'react-router-dom';
import * as pdfjsLib from 'pdfjs-dist';
import config from './../../../config'; // Import the config file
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
      console.log(`Fetching review history for thread ${threadId}`);
      const response = await fetch(`${config.backendUrl}/get_review_history/${threadId}`);
      if (!response.ok) {
        const errorText = await response.text();
        throw new Error(`Failed to fetch thread history: ${response.status} - ${errorText}`);
      }
      const data = await response.json();
      console.log('Fetched thread history:', data);
      setThreadData(data);
      setErrorMessage(null);
    } catch (error) {
      console.error('Error fetching thread history:', error);
      setErrorMessage('Error fetching thread history: ' + error.message);
    }
  };

  const fetchPdf = async (threadId) => {
    try {
      console.log(`Fetching PDF for thread ${threadId}`);
      const response = await fetch(`${config.backendUrl}/get_pdf/${threadId}`);
      if (!response.ok) {
        throw new Error(`Failed to fetch PDF: ${response.status}`);
      }
      const arrayBuffer = await response.arrayBuffer();
      console.log(`PDF data size: ${arrayBuffer.byteLength} bytes`);

      const pdf = await pdfjsLib.getDocument({ data: arrayBuffer }).promise;
      pdfDocRef.current = pdf;
      console.log(`PDF loaded with ${pdf.numPages} pages`);

      if (pdfViewerRef.current) {
        renderAllPages();
      } else {
        console.warn('PDF viewer not mounted yet, waiting for DOM update');
      }
    } catch (error) {
      console.error('Error fetching PDF:', error);
      setErrorMessage('Error fetching PDF: ' + error.message);
    }
  };

  const renderAllPages = async () => {
    if (!pdfDocRef.current || !pdfViewerRef.current) {
      console.warn('Cannot render PDF: pdfDoc or pdfViewerRef is missing');
      return;
    }

    const pdf = pdfDocRef.current;
    const numPages = pdf.numPages;
    pageRefs.current = [];

    pdfViewerRef.current.innerHTML = '';
    console.log(`Rendering ${numPages} pages`);

    const styles = window.getComputedStyle(pdfViewerRef.current);
    const paddingLeft = parseFloat(styles.paddingLeft) || 0;
    const paddingRight = parseFloat(styles.paddingRight) || 0;
    const borderLeft = parseFloat(styles.borderLeftWidth) || 0;
    const borderRight = parseFloat(styles.borderRightWidth) || 0;
    const containerWidth = pdfViewerRef.current.offsetWidth - paddingLeft - paddingRight - borderLeft - borderRight;
    console.log(`PDF viewer container inner width: ${containerWidth}px`);

    for (let pageNum = 1; pageNum <= numPages; pageNum++) {
      try {
        console.log(`Rendering page ${pageNum}`);
        const page = await pdf.getPage(pageNum);
        const defaultViewport = page.getViewport({ scale: 1.0 });

        let scale = containerWidth / defaultViewport.width;
        const minScale = 1.2;
        scale = Math.max(scale, minScale);
        const viewport = page.getViewport({ scale: scale });

        const canvas = document.createElement('canvas');
        const context = canvas.getContext('2d');
        canvas.height = viewport.height;
        canvas.width = viewport.width;
        canvas.dataset.pageNumber = pageNum;
        canvas.className = 'pdf-page-canvas';
        console.log(`Page ${pageNum} dimensions: ${canvas.width}x${canvas.height} (scale: ${scale})`);

        const pageRef = React.createRef();
        pageRefs.current[pageNum - 1] = pageRef;
        const pageContainer = document.createElement('div');
        pageContainer.className = 'pdf-page mb-4';
        pageContainer.appendChild(canvas);
        pdfViewerRef.current.appendChild(pageContainer);

        const renderContext = {
          canvasContext: context,
          viewport: viewport,
        };
        await page.render(renderContext).promise;
        console.log(`Page ${pageNum} rendered successfully`);
      } catch (error) {
        console.error(`Error rendering page ${pageNum}:`, error);
      }
    }

    console.log(`Total rendered pages: ${pdfViewerRef.current.children.length}`);
  };

  const handleApplyAction = async (issueId, action, customText = null) => {
    console.log('Applying action for issueId:', issueId);
    if (action === 'modify' && (!customText || customText.trim() === '')) {
      setErrorMessage('Custom text is required for modify action.');
      return;
    }

    try {
      const payload = { review_issue_id: issueId, action, custom_text: customText };
      console.log('Request payload:', payload);
      const response = await fetch(`${config.backendUrl}/lincoln_review/apply_action`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const result = await response.json();
      console.log('Apply action response:', result);
      if (!response.ok) {
        throw new Error(`Failed to apply action: ${response.status} - ${result.error || 'Unknown error'}`);
      }
      if (result.status === 'success') {
        await Promise.all([
          fetchThreadData(id),
          fetchPdf(id)
        ]);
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
    console.log('Reverting action for issueId:', issueId);
    try {
      const payload = { review_issue_id: issueId };
      console.log('Revert payload:', payload);
      const response = await fetch(`${config.backendUrl}/lincoln_review/revert_action`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(`Failed to revert action: ${response.status} - ${result.error || 'Unknown error'}`);
      }
      if (result.status === 'success') {
        await Promise.all([
          fetchThreadData(id),
          fetchPdf(id)
        ]);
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

  const handleSectionClick = (section) => {
    console.log('Section clicked:', section);
    setSelectedSection(section);
    if (section.page_number) {
      const pageIndex = section.page_number - 1;
      const pageElement = pdfViewerRef.current.children[pageIndex];
      if (pageElement) {
        pageElement.scrollIntoView({ behavior: 'smooth', block: 'start' });
      } else {
        console.warn(`Page element for page ${section.page_number} not found`);
      }
    }
  };

  const handleIssueTypeClick = (type) => {
    setSelectedIssueType(type === selectedIssueType ? null : type);
  };

  const issueTypes = threadData
    ? [...new Set(threadData.sections.flatMap(section => section.vulnerabilities.map(vuln => vuln.type)))]
    : [];

  return (
    <div className="flex h-screen">
      {/* Sidebar */}
      <div className="review-sidebar overflow-y-auto">
          <div className="overflow-text">
            <p className='workspace-text mt-1'>omar's workspace</p>
          </div>
        <div className='border-bottom'>
          <h3 className="text-size padding-1rem margin-top-1-5rem inter-bold text-gray-700 text-left">Concepts</h3>
        </div>
        <div className="sidebar-item">
          <div className="flex items-center cursor-pointer text-blue-on-hover margin-bottom-0-5rem">
          </div>
          <div className="sub-items">
            {issueTypes.length > 0 && issueTypes.map((type, index) => (
              <div
                key={index}
                className={`issue-type-row ${selectedIssueType === type ? 'selected-issue-type' : ''}`}
                onClick={() => handleIssueTypeClick(type)}
              >
                <img
                  src={Warning}
                  alt="Warning Icon"
                  width="22"
                  height="22"
                  className="warning-icon"
                />
                <span className={`issue-type-text ${type.length > 28 ? 'truncate-with-fade' : ''}`}>
                  {type}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* PDF Viewer */}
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

      {/* Main Content */}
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
              return (
                <div key={section.section_id} className="section-card padding-1rem overflow-y-auto">
                  <div>
                    {sectionIssues.map((issue) => (
                      <div key={issue.id} className="issue-card margin-top-0-5rem padding-1-5rem rounded">
                        <div className="flex flex-col">
                          <div className="flex-1">
                            <p className="text-gray-700 margin-top-0-25rem text-left inter-regular text-size">
                              <strong className="font-bold">Description:</strong> {issue.description}
                            </p>
                            <p className="text-gray-700 margin-top-0-25rem text-left inter-regular text-size">
                              <strong className="font-bold">Suggested Action:</strong> {issue.suggested_action}
                            </p>
                            <p className="text-gray-700 margin-top-0-25rem text-left inter-regular text-size">
                              <strong className="font-bold">Suggested Text:</strong> {issue.suggested_text}
                            </p>
                          </div>
                          {issue.status === 'open' && (
                            <div className="margin-top-0-5rem flex flex-row justify-between items-center">
                              <div className="flex flex-row space-x-2">
                                <button
                                  onClick={() => handleApplyAction(issue.id, 'review')}
                                  className="text-green-600 inter-bold2 hover:button-green button-review"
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
  );
};

export default ReviewHistoryPage;