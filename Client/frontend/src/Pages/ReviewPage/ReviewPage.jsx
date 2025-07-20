import React, { useState, useEffect, useRef } from 'react';
import config from './../../../config.js';
import './ReviewPage.css';
import Warning from '../../assets/exclamation.png';
import Doc from '../../assets/docs.png';
import Upload from "../../assets/upload.png";

const ReviewPage = () => {
  const [file, setFile] = useState(null);
  const [threadId, setThreadId] = useState(null);
  const [pastReviews, setPastReviews] = useState([]);
  const [errorMessage, setErrorMessage] = useState(null);
  
  // States for loading and polling
  const [loading, setLoading] = useState(false); // For the initial upload button
  const [polling, setPolling] = useState(false); // To show the main buffering screen

  // Fetch past reviews on component mount
  useEffect(() => {
    fetchPastReviews();
  }, []);

  const fetchPastReviews = async () => {
    try {
      console.log('Fetching past reviews');
      const response = await fetch(`${config.backendUrl}/get_latest_review_threads`);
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

  // --- MODIFIED UPLOAD HANDLER ---
  const handleUpload = async () => {
    if (!file) {
      setErrorMessage('Please select a file to upload.');
      return;
    }

    const formData = new FormData();
    formData.append('file', file);

    setLoading(true); // Disables the button
    setErrorMessage(null);

    try {
      const response = await fetch(`${config.backendUrl}/start_review`, {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) {
        const errorText = await response.text();
        throw new Error(`Server responded with ${response.status}: ${errorText}`);
      }

      const result = await response.json();
      console.log('Upload initiated:', result);

      if (result.task_id) {
        setLoading(false); // Turn off button loading
        setPolling(true); // <<-- THIS ACTIVATES THE BUFFERING SCREEN
        pollTaskStatus(result.task_id); // Start checking for results
      } else {
        throw new Error('Backend did not return a task ID.');
      }
    } catch (error) {
      console.error('Error during upload:', error);
      setErrorMessage('Failed to start review: ' + error.message);
      setLoading(false);
    }
  };

  // --- NEW POLLING FUNCTION ---
  const pollTaskStatus = (taskId) => {
    const interval = setInterval(async () => {
      try {
        const response = await fetch(`${config.backendUrl}/review_status/${taskId}`);
        if (!response.ok) {
          clearInterval(interval);
          setErrorMessage('Error checking review status.');
          setPolling(false);
          return;
        }

        const data = await response.json();
        console.log('Polling status:', data);

        if (data.state === 'SUCCESS') {
          clearInterval(interval);
          const reviewId = data.result.review_thread_id;
          // THE FIX IS HERE:
          window.location.href = `/review/history/${reviewId}`;
        } else if (data.state === 'FAILURE') {
          clearInterval(interval);
          setErrorMessage('The review process failed. Please try again.');
          setPolling(false);
        }
        // If state is 'PENDING' or 'PROGRESS', the interval continues
      } catch (error) {
        clearInterval(interval);
        setErrorMessage('Failed to poll task status: ' + error.message);
        setPolling(false);
      }
    }, 5000); // Check every 5 seconds
  };

  const handlePastReviewClick = (reviewId) => {
    window.location.href = `/review/${reviewId}`;
  };

  return (
    <>
      {/* --- THIS IS STEP 4: The new Buffering/Polling UI --- */}
      {polling ? (
        <div className="polling-container">
          <div className="polling-content">
            <div className="spinner"></div>
            <h2 className="polling-heading">Analyzing Your Document</h2>
            <p className="polling-text">
              This may take a few minutes. Please don't close this page.
            </p>
          </div>
        </div>
      ) : (
        // --- This is your original UI ---
        <div>
          <div className='workspace-header-contract'>
            <p className='workspace-text mt-1'>omar's workspace</p>
          </div>
          <div className="pre-upload-container">
            <div className="pre-upload-content">
              {errorMessage && (
                <div className="error-container border border-red text-red padding-x-1rem padding-y-0-75rem rounded margin-bottom-1rem">
                  {errorMessage}
                </div>
              )}
              <p className="review-heading">
                <span className="draft">Review. </span> <span className="edit">Analyze. </span> <span className="proceed">Resolve. </span>
              </p>
              <div>
                <p className='review-filler-text'>Upload your legal document and get an instant professional analysis. Our AI-powered system reviews contracts, agreements, and legal documents for potential issues and opportunities</p>
              </div>
              <div>
                <div className='upload-box'>
                  <div style={{width: '75px', height: '75px', marginTop: '2rem'}}>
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
            <div className="past-reviews-container">
              <h3 className="past-reviews-title">Past Reviews</h3>
              {pastReviews.length > 0 ? (
                pastReviews.map((review) => (
                  <div
                    key={review.review_thread_id}
                    className="past-review-item"
                    onClick={() => handlePastReviewClick(review.review_thread_id)}
                  >
                    <img src={Doc} alt="doc" className="past-review-icon" />
                    <span>{review.title}</span>
                  </div>
                ))
              ) : (
                <p>No past reviews found.</p>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
};

export default ReviewPage;