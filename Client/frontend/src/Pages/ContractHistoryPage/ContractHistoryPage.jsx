import React, { useState, useEffect } from 'react';
import { useParams } from 'react-router-dom';
import './ContractHistoryPage.css';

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

  useEffect(() => {
    fetchContractHistory(id);
  }, [id]);

  const fetchContractHistory = async (threadId) => {
    setLoading(true);
    try {
      const response = await fetch(`http://127.0.0.1:5000/get_contract_history/${threadId}`);
      if (!response.ok) {
        throw new Error(`HTTP error! Status: ${response.status}`);
      }
      const data = await response.json();
      setDrafts(data.drafts || []);
      setDetails(data.details || {});
      setDocType(data.doc_type || '');
      setCompanyName(data.company_name || '');
      setContractThreadId(data.contract_thread_id);
    } catch (error) {
      console.error('Error fetching contract history:', error.message);
      setError("Failed to fetch contract history. Ensure the server is running and try again.");
      setDrafts([]);
    } finally {
      setLoading(false);
    }
  };

  const handleEditSection = async (draftIndex, sectionIndex) => {
    setLoading(true);
    setError('');
    const draft = drafts[draftIndex];
    const sections = draft.sections;
    try {
      const response = await fetch('http://127.0.0.1:5000/lincoln_contract/edit_section', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          index: sectionIndex,
          sections,
          details,
          doc_type: docType,
          company_name: companyName,
          contract_thread_id: contractThreadId,
          changes: editChanges || 'none',
        }),
      });
      const data = await response.json();
      if (response.ok) {
        // Re-fetch the history to get the updated drafts
        await fetchContractHistory(contractThreadId);
        setMessage(data.message);
        setEditIndex(null);
        setEditChanges('');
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
    const sectionsToEdit = latestDraft.sections;
    try {
      const response = await fetch('http://127.0.0.1:5000/lincoln_contract/edit_whole', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          sections: sectionsToEdit,
          details,
          doc_type: docType,
          company_name: companyName,
          contract_thread_id: contractThreadId,
          global_changes: globalChanges || 'none',
        }),
      });
      const data = await response.json();
      if (response.ok) {
        // Re-fetch the history to get the updated drafts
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

  return (
    <div className="contract-history-container">
      <div className="contract-header">
        <h2>Contract History</h2>
        <span className="contract-id">Thread ID: {id}</span>
      </div>

      <div className="contract-content">
        {loading ? (
          <p>Loading contract history...</p>
        ) : drafts.length > 0 ? (
          <div className="chat-container">
            {drafts.map((draft, draftIndex) => (
              <div
                key={draft.draft_id || draftIndex}
                className={`message ${draft.isEdited ? 'user' : 'bot'}`}
              >
                <div className="message-header">
                  <h4>
                    {draft.isEdited ? `Edited Contract ${draftIndex}` : 'Initial Contract'}
                  </h4>
                  <p>Created: {new Date(draft.created_at).toLocaleString()}</p>
                </div>
                <div className="message-body">
                  {draft.sections.length > 0 ? (
                    draft.sections.map((sec, sectionIndex) => (
                      <div key={sectionIndex} className="section">
                        <h6>{sec.section}</h6>
                        <p style={{ whiteSpace: 'pre-wrap' }}>{sec.content}</p>
                        <button
                          onClick={() => setEditIndex(`${draftIndex}-${sectionIndex}`)}
                          className="edit-button"
                        >
                          Edit Section
                        </button>
                        {editIndex === `${draftIndex}-${sectionIndex}` && (
                          <div className="edit-section">
                            <textarea
                              value={editChanges}
                              onChange={(e) => setEditChanges(e.target.value)}
                              rows="3"
                              placeholder="Enter changes for this section (e.g., 'Add a clause for late payment penalties')"
                              className="edit-textarea"
                            />
                            <button
                              onClick={() => handleEditSection(draftIndex, sectionIndex)}
                              disabled={loading}
                              className="save-button"
                            >
                              {loading ? 'Saving...' : 'Save Changes'}
                            </button>
                            <button
                              onClick={() => setEditIndex(null)}
                              className="cancel-button"
                            >
                              Cancel
                            </button>
                          </div>
                        )}
                      </div>
                    ))
                  ) : (
                    <p>No sections available for this draft.</p>
                  )}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p>No drafts available for this contract thread.</p>
        )}

        <div className="edit-whole-section">
          <h4>Edit Entire Contract</h4>
          <textarea
            value={globalChanges}
            onChange={(e) => setGlobalChanges(e.target.value)}
            rows="3"
            placeholder="Enter global changes (e.g., 'Increase all terms by 10%')"
            className="global-changes-textarea"
          />
          <button
            onClick={handleEditWhole}
            disabled={loading || drafts.length === 0}
            className="apply-button"
          >
            {loading ? 'Applying...' : 'Apply Global Changes'}
          </button>
        </div>
      </div>

      {message && <p className="message">{message}</p>}
      {error && (
        <div className="error">
          {error}
        </div>
      )}
    </div>
  );
}

export default ContractHistoryPage;