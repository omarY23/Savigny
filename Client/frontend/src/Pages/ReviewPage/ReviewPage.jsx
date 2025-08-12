import React, { useState, useEffect } from 'react';
import config from './../../../config.js';
import './ReviewPage.css';
import Doc from '../../assets/docs.png';
import Upload from "../../assets/upload.png";
import LincolnIcon from "../../assets/lincoln_logo/2.png";


// Helper function to create authenticated headers
const getAuthHeaders = (isFormData = false) => {
  const token = localStorage.getItem('token');
  const headers = {
    'Authorization': `Bearer ${token}`
  };
  if (!isFormData) {
    headers['Content-Type'] = 'application/json';
  }
  return headers;
};

const ReviewPage = () => {
  const [file, setFile] = useState(null);
  const [pastReviews, setPastReviews] = useState([]);
  const [errorMessage, setErrorMessage] = useState(null);
  const [loading, setLoading] = useState(false);
  const [polling, setPolling] = useState(false);
  const [processingSteps, setProcessingSteps] = useState([
    { name: 'Uploading Document', status: 'pending' },
    { name: 'Analyzing Content', status: 'pending' },
    { name: 'Generating Report', status: 'pending' },
  ]);

  useEffect(() => {
    fetchPastReviews();
  }, []);

  const fetchPastReviews = async () => {
    try {
      const response = await fetch(`${config.backendUrl}/get_latest_review_threads`, {
        headers: getAuthHeaders()
      });
      if (!response.ok) {
        throw new Error(`Failed to fetch past reviews: ${response.status}`);
      }
      const data = await response.json();
      const reviews = (data.review_threads || []).map(thread => ({
        review_thread_id: thread.id,
        title: `Review ${thread.id} (${thread.doc_type || 'Document'})`,
        created_at: thread.created_at,
        doc_type: thread.doc_type
      }));
      setPastReviews(reviews);
    } catch (error) {
      console.error('Error fetching past reviews:', error);
      setErrorMessage('Failed to fetch past reviews: ' + error.message);
    }
  };

  const handleFileChange = (e) => {
    setFile(e.target.files[0]);
    setErrorMessage(null);
  };

  const handleUpload = async () => {
    if (!file) {
      setErrorMessage('Please select a file to upload.');
      return;
    }
    const formData = new FormData();
    formData.append('file', file);
    setLoading(true);
    setPolling(true); // Start showing polling UI immediately
    setProcessingSteps([
        { name: 'Uploading Document', status: 'running' },
        { name: 'Analyzing Content', status: 'pending' },
        { name: 'Generating Report', status: 'pending' },
    ]);
    setErrorMessage(null);

    try {
      const response = await fetch(`${config.backendUrl}/start_review`, {
        method: 'POST',
        headers: getAuthHeaders(true), // Pass true for FormData
        body: formData,
      });
      if (!response.ok) {
        const errorText = await response.text();
        throw new Error(`Server responded with ${response.status}: ${errorText}`);
      }
      const result = await response.json();
      if (result.task_id) {
        setLoading(false); // Upload is done, now polling
        pollTaskStatus(result.task_id);
      } else {
        throw new Error('Backend did not return a task ID.');
      }
    } catch (error) {
      console.error('Error during upload:', error);
      setErrorMessage('Failed to start review: ' + error.message);
      setLoading(false);
      setPolling(false);
    }
  };

  const pollTaskStatus = (taskId) => {
    const interval = setInterval(async () => {
      try {
        const response = await fetch(`${config.backendUrl}/review_status/${taskId}`, {
            headers: getAuthHeaders()
        });
        if (!response.ok) {
          clearInterval(interval);
          setErrorMessage('Error checking review status.');
          setPolling(false);
          return;
        }
        const data = await response.json();
        if (data.state === 'PROGRESS') {
          const currentStep = data.info?.status; // Assuming your task sends progress this way
          if (currentStep === 'Analyzing Content') {
            setProcessingSteps([
              { name: 'Uploading Document', status: 'completed' },
              { name: 'Analyzing Content', status: 'running' },
              { name: 'Generating Report', status: 'pending' },
            ]);
          } else if (currentStep === 'Generating Report') {
            setProcessingSteps([
              { name: 'Uploading Document', status: 'completed' },
              { name: 'Analyzing Content', status: 'completed' },
              { name: 'Generating Report', status: 'running' },
            ]);
          }
        } else if (data.state === 'SUCCESS') {
          clearInterval(interval);
          setProcessingSteps(steps => steps.map(step => ({ ...step, status: 'completed' })));
          const reviewId = data.result.review_thread_id;
          setTimeout(() => {
            window.location.href = `/review/history/${reviewId}`;
          }, 1000);
        } else if (data.state === 'FAILURE') {
          clearInterval(interval);
          setErrorMessage('The review process failed. Please try again.');
          setPolling(false);
        }
      } catch (error) {
        clearInterval(interval);
        setErrorMessage('Failed to poll task status: ' + error.message);
        setPolling(false);
      }
    }, 5000);
  };

  const handlePastReviewClick = (reviewId) => {
    window.location.href = `/review/history/${reviewId}`;
  };

  const activeStepIndex = processingSteps.findIndex(step => step.status === 'running');
  const stepsToDisplay = activeStepIndex === -1
    ? processingSteps
    : processingSteps.slice(0, activeStepIndex + 1);

  return (
    <>
      {polling ? (
        <div className="polling-container">
          <div className="polling-content">
            <h2 className="polling-heading">Analyzing Your Document</h2>
            <p className="polling-text">
              This may take a few minutes. Please don't close this page.
            </p>
            <div className="processing-steps">
              {stepsToDisplay.map((step, index) => (
                <div key={index} className={`step ${step.status === 'completed' ? 'completed-step' : ''}`}>
                  <span className="step-name">{step.name}</span>
                  <div className="status">
                    {step.status === 'running' && <div className="spinner"></div>}
                    {step.status === 'completed' && <div className="checkmark">✓</div>}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
          ) : (
          
        <div className='review-main'>
          <div className='app-container-review'>
                <div className='sidebar-review'>
                   <div className='workspace-header-review'>
                   <p className='workspace-text'>omar's workspace</p>
                  </div>
                  <div className="past-reviews-container">
                <h3 className="past-reviews-title">Past Reviews</h3>
                {pastReviews.length > 0 ? (
                  pastReviews.map((review) => (
                    <div
                      key={review.review_thread_id}
                      className="past-review-item"
                      onClick={() => handlePastReviewClick(review.review_thread_id)}
                    >
                      {review.title.match(/\(([^)]+)\)/)?.[1] || review.title}
                    </div>
                  ))
                ) : (
                  <p>No past reviews found.</p>
                )}
              </div>
                </div>

            
            <div className='upload-container-wrapper'>
              <div className="pre-upload-container">
                <div className="pre-upload-content">
                  {errorMessage && (
                    <div className="error-container border border-red text-red padding-x-1rem padding-y-0-75rem rounded margin-bottom-1rem">
                      {errorMessage}
                    </div>
                  )}
                  <div className='lincoln-tag-review'>
                      <img src={LincolnIcon} width='75px' height='75px' style={{marginBottom: '2rem'}}/>
                  </div>
                  <p className="review-heading">
                    <span className="draft">Review. </span> <span className="edit">Analyze. </span> <span className="proceed">Resolve. </span>
                  </p>
                  
                  <div className='upload-box-container'>
                    <div className='upload-box'>
                      <div style={{width: '75px', height: '75px'}}>
                        <input
                          id="file-input"
                          type="file"
                          accept="application/pdf"
                          onChange={handleFileChange}
                          required
                          style={{ opacity: 0, position: 'absolute', width: '25%', height: '25%' }}
                        />
                        <label htmlFor="file-input" className="attach-button1">
                          <img src={Upload} alt="Attach file" style={{ width: '75px', height: '75px' }} />
                        </label>
                      </div>
                      <div className='review-t1'>
                        <p>{file ? file.name : "Drop your legal document here"}</p>
                      </div>
                      <div className='review-t2'>
                        <p>or click to browse your files</p>
                      </div>
                      <div className='review-t3'>
                        <p>Supports: PDF, DOC, DOCX</p>
                      </div>
                    </div>
                    <button
                      onClick={handleUpload}
                      disabled={loading}
                      className={`review-button text-white padding-x-1rem padding-y-0-5rem rounded ${loading ? 'button-opacity-50 button-cursor-not-allowed' : ''}`}
                    >
                      {loading ? 'Uploading...' : 'Review Document'}
                    </button>
                  </div>
                </div>
                
              </div>

            </div>

          </div>
        </div>
      )}
    </>
  );
};

export default ReviewPage;