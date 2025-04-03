// src/Pages/ContractHistoryPage/ContractHistoryPage.jsx
import React, { useState, useEffect } from 'react';
import { useParams } from 'react-router-dom';
import './ContractHistoryPage.css'; // Create this CSS file for styling

function ContractHistoryPage() {
  const { id } = useParams(); // Get the contract thread ID from the URL
  const [sections, setSections] = useState([]);
  const [fullContract, setFullContract] = useState('');
  const [details, setDetails] = useState({});
  const [docType, setDocType] = useState('');
  const [companyName, setCompanyName] = useState('');
  const [editIndex, setEditIndex] = useState(null);
  const [editChanges, setEditChanges] = useState('');
  const [globalChanges, setGlobalChanges] = useState('');
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  // Fetch contract history when the component mounts or the ID changes
  useEffect(() => {
    fetchContractHistory(id);
  }, [id]);

  const fetchContractHistory = async (threadId) => {
    try {
      const response = await fetch(`http://127.0.0.1:5000/get_contract_history/${threadId}`);
      if (!response.ok) {
        throw new Error(`HTTP error! Status: ${response.status}`);
      }
      const data = await response.json();
      setSections(data.sections);
      setFullContract(data.full_contract);
      setDetails(data.details);
      setDocType(data.doc_type);
      setCompanyName(data.company_name);
    } catch (error) {
      console.error('Error fetching contract history:', error.message);
      alert("Failed to fetch contract history. Ensure the server is running and try again.");
    }
  };

  const handleEditSection = async (index) => {
    setLoading(true);
    setError('');
    try {
      const response = await fetch('http://127.0.0.1:5000/lincoln_contract/edit_section', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          index,
          sections,
          details,
          doc_type: docType,
          company_name: companyName,
          contract_thread_id: id,
          changes: editChanges || 'none',
        }),
      });
      const data = await response.json();
      if (response.ok) {
        setSections(data.sections);
        setMessage(data.message);
        setEditIndex(null);
        setEditChanges('');
        fetchContractHistory(id); // Refresh to get updated full contract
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
    try {
      const response = await fetch('http://127.0.0.1:5000/lincoln_contract/edit_whole', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          sections,
          details,
          doc_type: docType,
          company_name: companyName,
          contract_thread_id: id,
          global_changes: globalChanges || 'none',
        }),
      });
      const data = await response.json();
      if (response.ok) {
        setSections(data.sections);
        setMessage(data.message);
        setGlobalChanges('');
        fetchContractHistory(id); // Refresh to get updated full contract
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
        {sections.map((sec, index) => (
          <div key={index} className="section">
            <h4>{sec.section}</h4>
            <p>{sec.content}</p>
            <button
              onClick={() => setEditIndex(index)}
              className="edit-button"
            >
              Edit Section
            </button>
            {editIndex === index && (
              <div className="edit-section">
                <textarea
                  value={editChanges}
                  onChange={(e) => setEditChanges(e.target.value)}
                  placeholder="Enter changes for this section"
                  rows="3"
                />
                <button
                  onClick={() => handleEditSection(index)}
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
        ))}

        <div className="edit-whole">
          <h4>Edit Entire Contract</h4>
          <textarea
            value={globalChanges}
            onChange={(e) => setGlobalChanges(e.target.value)}
            placeholder="Enter global changes (e.g., 'Increase all terms by 10%')"
            rows="3"
          />
          <button
            onClick={handleEditWhole}
            disabled={loading}
            className="apply-button"
          >
            {loading ? 'Applying...' : 'Apply Global Changes'}
          </button>
        </div>

        {fullContract && (
          <div className="full-contract">
            <h4>Full Contract</h4>
            <pre>{fullContract}</pre>
          </div>
        )}
      </div>

      {message && <p className="message">{message}</p>}
      {error && <p className="error">{error}</p>}
    </div>
  );
}

export default ContractHistoryPage;